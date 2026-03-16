import logging
import app.services.auth_service.auth_sevice as Auth_Service
from fastapi import APIRouter, HTTPException, Request, Depends
from app.services.auth_service.models import Credentials, RefreshToken, AuthorizedUser
from app.services.auth_service.auth_middleware import MultipleAuthSchemes

# Configuración avanzada de logging
logger = logging.getLogger(__name__)

router = APIRouter(tags=["Login"])


@router.post("/login")
async def login(request: Credentials):
	"""
	Endpoint de autenticación.
	
	En desarrollo local (LOCAL_DEV_MODE=true):
	- Acepta contraseña en texto plano
	- No requiere API externa de clientes
	- Retorna access_token, refresh_token, user
	
	En producción (LOCAL_DEV_MODE=false):
	- Requiere contraseña encriptada con Fernet
	- Requiere API externa de clientes
	"""
	try:
		return await Auth_Service.login(request)
	except HTTPException as http_error:
		raise http_error
	except Exception as e:
		errorMessage = str(e)
		logger.error(errorMessage)
		raise HTTPException(status_code=500, detail=errorMessage)

@router.post(
    "/refresh-token"
)
async def refresh_token(payload: RefreshToken, auth_data: AuthorizedUser = Depends(MultipleAuthSchemes())):
	try:
		return await Auth_Service.refresh_token(payload, auth_data)
	except HTTPException as http_error:
		raise http_error
	except Exception as e:
		errorMessage = str(e)
		logger.error(errorMessage)
		raise HTTPException(status_code=500, detail=errorMessage)