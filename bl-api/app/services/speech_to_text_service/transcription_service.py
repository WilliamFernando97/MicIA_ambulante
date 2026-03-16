import httpx
import requests
from fastapi import UploadFile, HTTPException
from app.shared.client_service import ClientService
from app.shared.usage_token import get_usage_limit, log_token_usage
from typing import Dict, Any
from app.services.auth_service.models import AuthorizedUser

class SpeechToTextService:
    def __init__(self, authorized_client: AuthorizedUser):
        """
        Inicializa el servicio SpeechToText con el objeto AuthorizedUser, que contiene
        la información de autenticación y los recursos del cliente.
        
        :param authorized_client: Objeto AuthorizedUser con client_info y user_info.
        """
        self.authorized_client = authorized_client

    async def transcribe_audio_with_client_service(
        self, audio_file: UploadFile, invoice_required: bool
    ) -> Dict[str, Any]:
        # Obtener la información del cliente a partir del AuthorizedUser almacenado
        client_info = self.authorized_client.client_info
        user_info = self.authorized_client.user_info

        # Validar el formato del audio
        if audio_file.content_type not in ["audio/mp3", "audio/wav", "audio/mpeg"]:
            raise HTTPException(status_code=400, detail="Invalid audio format. Only MP3 or WAV files are accepted.")
        
        # Validar la presencia del recurso Whisper X en los recursos del cliente
        whisper_resource = next(
            (res for res in client_info.get("appResources", []) if res["name"] == "Whisper X"), None
        )
        if not whisper_resource:
            raise HTTPException(status_code=404, detail="Whisper X resource not found in appResources.")

        # Validar la presencia del recurso Billing y chequear límites de uso
        billing_resource = next(
            (res for res in client_info.get("appResources", []) if res["name"] == "Billing"), None
        )
        if not billing_resource:
            raise HTTPException(status_code=404, detail="Billing resource not found in appResources.")

        # Verificar límite de uso solo si invoice_required es True
        if invoice_required:
            usage_limit = await get_usage_limit(billing_resource["host"], client_info.get("userUUID", ""))
            if not usage_limit:
                return {"error": "Failed to retrieve usage limits."}

        # Endpoint para la transcripción con Whisper X
        whisper_url = f"{whisper_resource['host']}/transcribe"
        
        response = requests.post(
            whisper_url,
            files={"file": (audio_file.filename, await audio_file.read(), audio_file.content_type)}
        )
        
        if response.status_code != 200:
            print(f"Failed to transcribe audio. Status code: {response.status_code}")
            raise HTTPException(status_code=response.status_code, detail="Failed to transcribe audio.")

        transcription_result = response.json()
        
        if invoice_required:
            await log_token_usage(
                billing_resource["host"],
                {
                    "client_id": client_info["_id"],
                    "user_id": client_info.get("_id", ""),
                    "app_id": "Speech to Text Service",
                    "messages": [{"role": "user", "content": "Audio transcription"}],
                    "answer": transcription_result["transcription"],
                    "model_identifier": "whisperx"
                }
            )

        return transcription_result