from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from app.services.speech_to_text_service.transcription_service import SpeechToTextService
from app.services.auth_service.auth_middleware import MultipleAuthSchemes
from app.services.auth_service.models import AuthorizedUser

router = APIRouter(tags=["Speech to Text"])

@router.post("/transcribe")
async def transcribe_audio_endpoint(
    client_id: str,
    audio_file: UploadFile = File(...),
    auth_data: AuthorizedUser = Depends(MultipleAuthSchemes())
):
    invoice_required = True
    # Instanciar el servicio usando el AuthorizedUser recibido en auth_data
    stt_service = SpeechToTextService(auth_data)
    return await stt_service.transcribe_audio_with_client_service(audio_file, invoice_required)
