import httpx
import logging
import json
from app.utils.config import settings
from retry import retry
from fastapi import HTTPException

# Configuración avanzada de logging
logger = logging.getLogger(__name__)

class ClientService:
    @staticmethod
    @retry(tries=5, delay=2)
    async def get_client_info(user_uuid: str) -> dict:
        """Obtiene información detallada del cliente usando su userUUID."""
        url = f"{settings.general_api_host}/api/clients/{user_uuid}"
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            
            if response.status_code == 200:
                return response.json()  # Retorna la respuesta en formato JSON
            else:
                errorMessage = f"Error al obtener información del cliente: {response.json().get('message', response.text)}"
                logger.info(errorMessage)
                raise HTTPException(status_code=response.status_code, detail=errorMessage)