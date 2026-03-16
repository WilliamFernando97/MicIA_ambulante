import logging
from typing import Dict, Any
from app.shared.client_service import ClientService
from fastapi import HTTPException
from app.shared.usage_token import get_usage_limit, log_token_usage
from app.services.text_to_speech.services.riva_service import riva_service

# Configuración avanzada de logging
logger = logging.getLogger(__name__)

class TextToSpeechService:
    @staticmethod
    async def synthesize_text_with_client_service(client_uuid: str, user_id: str, text_to_synthesize: str, invoice_required: bool):
        try:
            # Get client information
            client_info = await ClientService.get_client_info(client_uuid)
            
            # Validate presence of Riva resource in client resources
            riva_resource = next(
                (res for res in client_info.get("appResources", []) if res["name"] == "Riva"), None
            )
            
            if not riva_resource:
                raise HTTPException(status_code=404, detail="Riva resource not found in appResources.")
            
            # Validate presence of Billing resource and check usage limits
            billing_resource = next(
                (res for res in client_info.get("appResources", []) if res["name"] == "Billing"), None
            )
            
            if not billing_resource:
                raise HTTPException(status_code=404, detail="Billing resource not found in appResources.")
            
            # Check usage limit only if invoice_required is True
            if invoice_required:
                usage_limit = await get_usage_limit(billing_resource["host"], client_uuid)
                if not usage_limit:
                    return {"error": "Failed to retrieve usage limits."}
            
            audio_response = riva_service(riva_resource['host'], text_to_synthesize)
        except Exception as e:
            logger.error(f"Failed to synthesize text. Error: {e}")
            raise HTTPException(status_code=500, detail="Failed to synthesize text.")