from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Any, Dict
from .llama_service import LLamaService
from .models import LLama_Payload
from .finetuning_file_generator_service import finetuning_file_generator_service
from app.services.auth_service.auth_middleware import MultipleAuthSchemes
from app.services.auth_service.models import AuthorizedUser

router = APIRouter(tags=["LLaMA"])

class LLamaServiceRequest(BaseModel):
    client_id: str
    request: LLama_Payload

@router.post("/completions")
async def request_llama_completion(
    payload: LLamaServiceRequest,
    auth_data: AuthorizedUser = Depends(MultipleAuthSchemes())
):
    try:
        invoice_required = True
        # Instanciar el servicio LLama pasando el AuthorizedUser en el constructor
        llama_service = LLamaService(auth_data)
        
        if payload.request.stream:
            response_generator = await llama_service.llama_completion_with_client_service(
                payload=payload.request,
                invoice_required=invoice_required
            )
            return StreamingResponse(response_generator, media_type="text/plain")
        else:
            response = await llama_service.llama_completion_with_client_service(
                payload=payload.request,
                invoice_required=invoice_required
            )
            return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in LLaMA request: {str(e)}")

# @router.post("/generate-finetuning-files")
# async def generate_finetuning_jsonl(
#     client_uuid: str,
#     user_id: str,
#     training_percentage: float = Query(
#         ...,  # Required parameter
#         description="Percentage of data to use for training (between 1 and 100)."
#     ),
#     file: UploadFile = File(...),
# ):
#     try:
#         return await finetuning_file_generator_service(client_uuid, user_id, file, training_percentage)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Error in file conversion: {str(e)}")
