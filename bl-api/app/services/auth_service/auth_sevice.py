import logging
import datetime
import os
import app.shared.security as Security
from functools import wraps
from app.utils.config import settings
from fastapi import HTTPException, Request
from app.services.auth_service.models import Credentials, RefreshToken, AuthorizedUser
from retry import retry
from app.shared.client_service import ClientService
from app.shared.db.nosql.mongo.mongodb_service import MongoDBManager

# Configuración avanzada de logging
logger = logging.getLogger(__name__)

# Flag para modo desarrollo local (sin API externa de clientes)
LOCAL_DEV_MODE = os.getenv("LOCAL_DEV_MODE", "true").lower() == "true"


async def login(user_credentials: Credentials):
	"""
	Autenticación de usuarios.
	
	En LOCAL_DEV_MODE:
	- No requiere API externa de clientes
	- Acepta contraseña en texto plano (validada con bcrypt)
	
	En producción:
	- Requiere API externa de clientes
	- Usa el flujo completo con Fernet
	"""
	try:
		if LOCAL_DEV_MODE:
			return await login_local(user_credentials)
		else:
			return await login_production(user_credentials)
	except HTTPException as http_error:
		raise http_error
	except Exception as e:
		errorMessage = f"Error on Login request: {str(e)}"
		logger.error(errorMessage)
		raise HTTPException(status_code=500, detail=errorMessage)


async def login_local(user_credentials: Credentials):
	"""
	Login para desarrollo local - sin dependencias externas.
	Usa MongoDB directo y bcrypt para validación de contraseña.
	"""
	from app.shared.db.nosql.mongo.mongo_client import get_mongo_db
	
	logger.info(f"[LOCAL_DEV] Login attempt for user: {user_credentials.username}")
	
	# Conectar a MongoDB directamente (síncrono)
	db = get_mongo_db()
	users_collection = db["users"]
	
	# Buscar usuario (pymongo es síncrono)
	user_info = users_collection.find_one({"username": user_credentials.username})
	if not user_info:
		raise HTTPException(status_code=404, detail="User not found")
	
	# Validar contraseña con bcrypt (texto plano -> comparar con hash)
	if not Security.verify_hashed_password(user_credentials.password, user_info["password"]):
		raise HTTPException(status_code=401, detail="Invalid password")
	
	# Verificar si el usuario está activo
	if not user_info.get("is_active", True):
		raise HTTPException(status_code=401, detail="User is not active")
	
	# Generar token JWT
	new_token = Security.create_jwt(
		payload={
			"userUUID": user_credentials.client_id,
			"username": user_info["username"],
			"userId": str(user_info["_id"])
		},
		secret=settings.jwt_key,
		expires_in_minutes=2880  # 48 horas
	)
	
	# Preparar respuesta con datos del usuario
	user_data = {
		"id": str(user_info["_id"]),
		"username": user_info["username"],
		"email": user_info.get("email", ""),
		"role": user_info.get("role", "operator"),
		"is_active": user_info.get("is_active", True),
	}
	
	logger.info(f"[LOCAL_DEV] Login successful for user: {user_credentials.username}")
	
	return {
		"access_token": new_token,
		"refresh_token": new_token,  # En dev, usar el mismo token
		"token_type": "bearer",
		"user": user_data
	}


async def login_production(user_credentials: Credentials):
	"""
	Login para producción - con API externa de clientes y Fernet.
	"""
	# Getting the client info from external API
	client_info = await ClientService.get_client_info(user_credentials.client_id)

	if not client_info:
		raise HTTPException(status_code=404, detail="Client not found")
	
	authorized_user = AuthorizedUser(
		auth_required=False,
		auth_method="",
		authorized=False,
		new_token="",
		client_info=client_info,
		user_info=None
	)

	mongo_service = MongoDBManager(authorized_user)

	# Getting the user info
	user_info = mongo_service.find_documents("users", {"username": user_credentials.username})
	if not user_info or user_info[0] is None:
		raise HTTPException(status_code=404, detail="User not found")
	user_info = user_info[0]

	# Decrypting the password (in production, password comes encrypted with Fernet)
	decrypted_password = Security.decrypt_message(settings.fernet_key, user_credentials.password)
	
	# Validating the password
	if not Security.verify_hashed_password(decrypted_password, user_info["password"]):
		raise HTTPException(status_code=401, detail="Invalid password")
	
	new_token = manage_session(mongo_service, user_info, user_credentials)

	return {"token": new_token}

async def refresh_token(payload: RefreshToken, auth_data: AuthorizedUser):
	if auth_data.auth_method != "Bearer":
		raise HTTPException(status_code=401, detail="Unauthorized")
	return {"token": auth_data.new_token}

def manage_session(mongo_sevice: MongoDBManager, user_info: dict, credentials: Credentials) -> str:
	new_token = Security.create_jwt(
		payload={"userUUID": credentials.client_id, "username": user_info["username"]},
		secret=settings.jwt_key,
		expires_in_minutes=2880
	)

	user_sessions = mongo_sevice.find_documents("sessions", {"userId": user_info["_id"]})
	if not user_sessions:
		mongo_sevice.insert_document("sessions", {"userId": user_info["_id"], "sessions": []})
		user_sessions = mongo_sevice.find_documents("sessions", {"userId": user_info["_id"]})
	
	user_sessions = user_sessions[0]
	existing_token = next((session["token"] for session in user_sessions["sessions"] if session["sessionId"] == credentials.password), None)
	if existing_token:
		raise HTTPException(status_code=409, detail="Invalid credentials")
	
	user_sessions["sessions"].append({
		"sessionId": credentials.password,
		"token": new_token,
		"createdAt": datetime.datetime.now()
	})

	if len(user_sessions["sessions"]) > int(settings.jwt_pool_sessions):
		user_sessions["sessions"].sort(key=lambda x: x["createdAt"])
		user_sessions["sessions"].pop(0)
	
	save_session(mongo_sevice, user_sessions)
	return new_token

@retry(tries=5, delay=2)
def save_session(mongo_sevice: MongoDBManager, new_session: dict):
	mongo_sevice.upsert_document("sessions", {"userId": new_session["userId"]},{ "$set": new_session })