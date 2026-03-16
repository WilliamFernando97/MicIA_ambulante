import logging
from app.services.auth_service.models import AuthorizedUser
from fastapi import HTTPException
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

headers = {
    "Content-Type": "application/json"
}

class EmbeddingsService:
    def __init__(self, url: str, model_name: str):
        self.url = url
        self.model_name = model_name
    
    def embed_text(self, text: list[str]):
        logger.info("------------- Embedding Task -------------")
        start_time = datetime.utcnow()
        response = requests.post(
            url=self.url,
            json={"model_name": self.model_name, "texts": text},
            headers=headers
        )
        result = response.json()
        end_time = datetime.utcnow()
        
        logger.info(f"Elapsed Time: {end_time - start_time}")
        logger.info(f"Response Status Code: {response.status_code}")
        logger.info("------------------------------------------")
        return result