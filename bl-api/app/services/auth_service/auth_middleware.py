import logging
import app.shared.security as Security
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPBasic, HTTPAuthorizationCredentials, HTTPBasicCredentials
from typing import Optional, Dict
from app.utils.config import settings
from app.shared.db.nosql.mongo.mongodb_service import MongoDBManager
from app.shared.client_service import ClientService
from app.services.auth_service.auth_sevice import manage_session
from app.services.auth_service.models import Credentials, RefreshToken, AuthorizedUser

logger = logging.getLogger(__name__)

class MultipleAuthSchemes:
    def __init__(self):
        self.bearer_scheme = HTTPBearer()
        self.basic_scheme = HTTPBasic()

    async def __call__(
        self,
        #payload: Optional[Dict] = None,
        request: Request,
        bearer_auth: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
        basic_auth: Optional[HTTPBasicCredentials] = Depends(HTTPBasic(auto_error=False))
    ) -> AuthorizedUser:
        try:
            logger.info(f"[MultipleAuthSchemes] Iniciando autenticación para: {request.url.path}")
            logger.info(f"[MultipleAuthSchemes] Bearer auth presente: {bearer_auth is not None}")
            logger.info(f"[MultipleAuthSchemes] Basic auth presente: {basic_auth is not None}")
            
            if not bearer_auth and not basic_auth:
                logger.error(f"[MultipleAuthSchemes] No se proporcionó autenticación")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Se requiere autenticación válida",
                    headers={"WWW-Authenticate": "Bearer, Basic"},
				)
			
            # Intentar con ambos nombres: client_id o cliente_id
            client_id = request.query_params.get("client_id") or request.query_params.get("cliente_id")
            logger.info(f"[MultipleAuthSchemes] client_id desde query params: {client_id}")

			# 2) Si no vino en la URL, revisar el body (solo si no es GET)
            if not client_id and request.method != "GET":
                content_type = (request.headers.get("content-type") or "").lower()
                if "multipart/form-data" in content_type:
                    form_data = await request.form()
                    payload = dict(form_data)  # form_data -> dict
                    if "client_id" not in payload:
                        raise HTTPException(
                            status_code=400,
                            detail="No se encontró 'client_id' en form-data (ni en query)"
                        )
                    client_id = payload["client_id"]
                    # Si además tienes un archivo 'audio_file':
                    audio_file = form_data.get("audio_file")
                    if audio_file:
                        authorized_user.__dict__["audio_file"] = audio_file
                elif "application/json" in content_type:
                    # Solo intentar leer JSON si el content-type lo indica
                    try:
                        body_json = await request.json()
                        if "client_id" not in body_json:
                            raise HTTPException(
                                status_code=400,
                                detail="No se encontró 'client_id' en JSON (ni en query)"
                            )
                        client_id = body_json["client_id"]
                    except Exception as e:
                        logger.warning(f"[MultipleAuthSchemes] Error al parsear JSON: {e}")
                        pass  # Si falla, client_id quedará None
            
            # Validar que se obtuvo client_id
            if not client_id:
                raise HTTPException(
                    status_code=400,
                    detail="Se requiere 'client_id' o 'cliente_id' en query params o body"
                )

            authorized_user = AuthorizedUser(
				auth_required = False,
				auth_method = "",
				authorized = False,
				new_token = "",
				client_info = None,
				user_info = None
			)
            
            logger.info(f"[MultipleAuthSchemes] Obteniendo client_info para: {client_id}")
            client_info = await ClientService.get_client_info(client_id)

            if not client_info:
                logger.error(f"[MultipleAuthSchemes] Cliente no encontrado: {client_id}")
                raise HTTPException(status_code=404, detail="Client not found")
            
            logger.info(f"[MultipleAuthSchemes] Client info obtenido: {client_info.get('name', 'N/A')}")
            authorized_user.client_info = client_info
            
            logger.info(f"[MultipleAuthSchemes] Creando MongoDBManager...")
            mongo_service = MongoDBManager(authorized_user)
            logger.info(f"[MultipleAuthSchemes] MongoDBManager creado exitosamente")
            
            if client_info["useAuth"]:
                authorized_user.auth_required = True
                if bearer_auth:
                    authorized_user.auth_method = "Bearer"
                    authorized_user = await self.bearer_authorize(bearer_auth, authorized_user, mongo_service)
                if basic_auth:
                    authorized_user.auth_method = "Basic"
                    authorized_user = await self.basic_authorize(basic_auth, authorized_user, mongo_service)
            else:
                user_info = mongo_service.find_one("users")
                authorized_user.user_info = user_info
                
                if authorized_user.auth_required and not authorized_user.authorized:
                    raise HTTPException(status_code=401, detail="Unauthorized")
            logger.info(f"[MultipleAuthSchemes] Autenticación completada exitosamente")
            return authorized_user
        except HTTPException as e:
            logger.error(f"[MultipleAuthSchemes] HTTPException: {e.status_code} - {e.detail}")
            raise e
        except Exception as e:
            logger.error(f"[MultipleAuthSchemes] Error inesperado: {str(e)}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Error: {e}")

    async def bearer_authorize(self, authorization: HTTPAuthorizationCredentials, authorized_user: AuthorizedUser, mongo_service: MongoDBManager) -> AuthorizedUser:
        jwt_payload = Security.verify_jwt(authorization.credentials, settings.jwt_key)
        if not jwt_payload:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        # Getting the user info
        user_info = mongo_service.find_documents("users", {"username": jwt_payload["username"]})
        if not user_info or user_info[0] is None:
            raise HTTPException(status_code=404, detail="User not found")
        user_info = user_info[0]
        authorized_user.user_info = user_info
        
        if jwt_payload["userUUID"] != authorized_user.client_info["userUUID"]:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        hashed_password = Security.generate_hashed_password(authorization.credentials)
        user_credentials = Credentials(client_id=jwt_payload["userUUID"], username=user_info["username"], password=hashed_password)
        
        authorized_user.new_token = manage_session(mongo_service, user_info, user_credentials)
        authorized_user.authorized = True
        return authorized_user
    
    async def basic_authorize(self, authorization: HTTPBasicCredentials, authorized_user: AuthorizedUser, mongo_service: MongoDBManager) -> AuthorizedUser:
        # Getting the user info
        user_info = mongo_service.find_documents("users", {"username": authorization.username})
        if not user_info or user_info[0] is None:
            raise HTTPException(status_code=404, detail="User not found")
        user_info = user_info[0]
        authorized_user.user_info = user_info
        
        if not Security.verify_hashed_password(authorization.password, user_info["password"]):
            raise HTTPException(status_code=401, detail="Invalid password")
        authorized_user.authorized = True
        return authorized_user