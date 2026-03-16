from fastapi import APIRouter
from app.services.text_to_speech.models.synthesize_request_model import SynthesizeRequest
from app.services.text_to_speech.synthesis_service import TextToSpeechService

router = APIRouter(tags=["Text to Speech"])

@router.post("/synthesize")
async def transcribe_audio_endpoint(
    client_uuid: str,
    user_id: str,
    payload: SynthesizeRequest
):
    invoice_required = True
    return await TextToSpeechService.synthesize_text_with_client_service(client_uuid, user_id, payload.text_to_synthesize, invoice_required)