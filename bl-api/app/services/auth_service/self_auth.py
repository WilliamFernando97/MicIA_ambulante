from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials
from app.services.auth_service.auth_middleware import MultipleAuthSchemes
from app.services.auth_service.models import AuthorizedUser
from app.utils.config import settings
from app.shared.client_service import ClientService
from app.shared.db.nosql.mongo.mongodb_service import MongoDBManager

class SelfAuthUserService:
    """
    Servicio para obtener un usuario autenticado en el Call Center utilizando autenticación básica.
    """

    @staticmethod
    async def get_auth_user() -> AuthorizedUser:
        """
        Obtiene un usuario autenticado usando las credenciales definidas en el entorno.
        """
        authorizer = MultipleAuthSchemes()
        credentials = HTTPBasicCredentials(
            username=settings.client_username,
            password=settings.client_password
        )
        
        authorized_user = AuthorizedUser(
            auth_required=False,
            auth_method="",
            authorized=False,
            new_token="",
            client_info=None,
            user_info=None
        )
        
        client_info = await ClientService.get_client_info(settings.client_uuid)
        if not client_info:
            raise HTTPException(status_code=404, detail="Client not found")
        
        authorized_user.client_info = client_info
        
        mongo_service = MongoDBManager(authorized_user)
        
        if client_info.get("useAuth", False):
            authorized_user.auth_required = True
            authorized_user.auth_method = "Basic"
            authorized_user = await authorizer.basic_authorize(credentials, authorized_user, mongo_service)
        else:
            user_info = mongo_service.find_one("users")
            authorized_user.user_info = user_info
        
        if authorized_user.auth_required and not authorized_user.authorized:
            raise HTTPException(status_code=401, detail="Unauthorized")
        
        return authorized_user