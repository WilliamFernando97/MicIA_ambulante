import httpx
import json
import logging
from app.utils.config import settings
from app.shared.usage_token import get_usage_limit, log_token_usage
from typing import AsyncGenerator, Union, Dict, Any
from .models import LLama_Payload
from app.services.auth_service.models import AuthorizedUser
from datetime import datetime

logger = logging.getLogger(__name__)

class LLamaService:
    def __init__(self, authorized_client: AuthorizedUser, llama_id: str = "LLama", custom_model: str="Llama"):
        """
        Inicializa el servicio LLama con el objeto AuthorizedUser, que contiene
        la información de autenticación y los recursos del cliente.
        
        :param authorized_client: Objeto AuthorizedUser con client_info y user_info.
        """
        self.authorized_client = authorized_client
        self.llama_id = llama_id
        self.custom_model = custom_model

    async def llama_completion_with_client_service(
        self, payload: LLama_Payload, invoice_required: bool
    ) -> Union[AsyncGenerator[str, None], Dict[str, Any]]:
        # Obtener la información del cliente a partir del AuthorizedUser almacenado
        client_info = self.authorized_client.client_info
        user_info = self.authorized_client.user_info

        # Verificar que exista el recurso LLama en la configuración del cliente
        llama_resource = next(
            (res for res in client_info.get("appResources", []) if res["name"] == self.llama_id),
            None
        )
        billing_resource = next(
            (res for res in client_info.get("appResources", []) if res["name"] == "Billing"),
            None
        )
        
        if payload.stream:
            return self._stream_completion(
                llama_resource, billing_resource, payload,
                client_info.get("userUUID", ""),
                client_info.get("_id", ""),
                user_info.get("userId", ""),
                invoice_required
            )
        else:
            return await self._regular_completion(
                llama_resource, billing_resource, payload,
                client_info.get("userUUID", ""),
                client_info.get("_id", ""),
                user_info.get("userId", ""),
                invoice_required
            )

    async def _regular_completion(
        self,
        llama_resource: Dict[str, Any],
        billing_resource: Dict[str, Any],
        payload: LLama_Payload,
        client_uuid: str,
        client_id: str,
        user_id: str,
        invoice_required: bool
    ) -> Dict[str, Any]:
        if not billing_resource:
            return {"error": "Billing resource not found in appResources."}

        # Verificar el límite de uso si se requiere facturación
        if invoice_required:
            usage_limit = await get_usage_limit(billing_resource["host"], client_uuid)
            if not usage_limit:
                return {"error": "Failed to retrieve usage limits."}

        if not llama_resource:
            return {"error": "LLaMA resource not found in appResources."}

        llama_url = f"{llama_resource['host']}"
        payload_dict = payload.dict(exclude_none=True)  # Convertir el payload a diccionario
        payload_dict["model"] = llama_resource["serverName"]

        async with httpx.AsyncClient(timeout=httpx.Timeout(300.0)) as client:
            logger.info("------------- LLama Task -------------")
            start_time = datetime.utcnow()
            
            response = await client.post(llama_url, json=payload_dict)
            response.raise_for_status()
            response_json = response.json()

            # Convertir cada mensaje a diccionario para la facturación
            messages_as_dict = [message.dict() for message in payload.messages]

            if invoice_required:
                log_response = await log_token_usage(
                    billing_resource["host"],
                    {
                        "client_id": client_id,
                        "user_id": user_id,
                        "app_id": "LLama Service",
                        "messages": messages_as_dict,
                        "answer": response_json["choices"][0]["message"]["content"],
                        "model_identifier":  self.custom_model
                    }
                )
                if log_response and "usage" in log_response:
                    response_json["usage"] = log_response["usage"]

            end_time = datetime.utcnow()
            logger.info(f"Elapsed Time: {end_time - start_time}")
            logger.info(f"Response Status Code: {response.status_code}")
            logger.info("------------------------------------------")
            return response_json

    async def _stream_completion(
        self,
        llama_resource: Dict[str, Any],
        billing_resource: Dict[str, Any],
        payload: LLama_Payload,
        client_uuid: str,
        client_id: str,
        user_id: str,
        invoice_required: bool
    ) -> AsyncGenerator[str, None]:
        if not billing_resource:
            yield json.dumps({"error": "Billing resource not found in appResources."})
            return

        if invoice_required:
            usage_limit = await get_usage_limit(billing_resource["host"], client_uuid)
            if not usage_limit:
                yield json.dumps({"error": "Failed to retrieve usage limits."})
                return

        if not llama_resource:
            yield json.dumps({"error": "LLaMA resource not found in appResources."})
            return

        llama_url = f"{llama_resource['host']}"
        payload_dict = payload.dict(exclude_none=True)
        payload_dict["model"] = llama_resource["serverName"]

        async with httpx.AsyncClient(timeout=httpx.Timeout(600.0)) as client:
            async with client.stream("POST", llama_url, json=payload_dict) as response_stream:
                if response_stream.status_code != 200:
                    yield json.dumps({"error": "Failed to initiate stream"})
                    return

                # Estructura para acumular los fragmentos de respuesta
                full_response = {
                    "id": None,
                    "object": "chat.completion",
                    "created": None,
                    "model": None,
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": ""
                            },
                            "logprobs": None,
                            "finish_reason": "stop",
                            "stop_reason": None
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 0,
                        "total_tokens": 0,
                        "completion_tokens": 0
                    }
                }

                incomplete_chunk = ""

                async for chunk in response_stream.aiter_text():
                    yield chunk

                    chunk = chunk[6:].strip() if chunk.startswith("data: ") else chunk.strip()
                    chunk = f"{incomplete_chunk}{chunk}"
                    incomplete_chunk = ""

                    chunk_parts = [part.strip() for part in chunk.split("data: ") if part.strip()]

                    for part in chunk_parts:
                        if part.startswith('{"id":') and part.endswith('}]}'):
                            try:
                                chunk_data = json.loads(part)
                                delta_content = chunk_data["choices"][0].get("delta", {}).get("content", "")
                                full_response["choices"][0]["message"]["content"] += delta_content or ""
                            except json.JSONDecodeError:
                                incomplete_chunk = part
                        else:
                            incomplete_chunk = part

                if invoice_required:
                    await log_token_usage(
                        billing_resource["host"],
                        {
                            "client_id": client_id,
                            "user_id": user_id,
                            "app_id": "LLama Service",
                            "messages": [msg.dict() for msg in payload.messages],
                            "answer": full_response["choices"][0]["message"]["content"],
                            "model_identifier": self.custom_model
                        }
                    )
