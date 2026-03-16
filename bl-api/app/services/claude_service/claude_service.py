import time
import anthropic
import logging
from typing import Union, Dict, Any
from app.services.auth_service.models import AuthorizedUser
from app.shared.usage_token import get_usage_limit, log_token_usage
from fastapi import HTTPException
from .models import ClaudePayload

logger = logging.getLogger(__name__)

class ClaudeService:
    def __init__(self, authorized_client: AuthorizedUser):
        self.authorized_client = authorized_client
        client_info = self.authorized_client.client_info

        # Verificar que exista el recurso Claude en la configuración del cliente
        claude_resource = next(
            (res for res in client_info.get("appResources", []) if res["name"] == "Claude"),
            None
        )
        if not claude_resource:
            raise HTTPException(status_code=403, detail="Client does not have access to Claude")
        
        billing_resource = next(
            (res for res in client_info.get("appResources", []) if res["name"] == "Billing"),
            None
        )
        if not billing_resource:
            raise HTTPException(status_code=403, detail="Client does not have access to Billing")
        
        self.claude_resource = claude_resource
        self.billing_resource = billing_resource
        self.api_key = self.claude_resource["apiKey"]
        self.client = anthropic.Client(api_key=self.api_key)

    def build_messages(self, prompt: str) -> list:
        messages = [
            {"role": "user", "content": "Quién eres?"},
            {"role": "assistant", "content": "Soy una agente de Banco Guayaquil"},
            {"role": "user", "content": prompt}
        ]
        return messages

    def claude_completion_with_client_service(
        self, payload: ClaudePayload, invoice_required: bool
    ) -> Dict[str, Any]:
        """
        Gestiona la consulta a Claude de manera síncrona usando la API de messages.
        Retorna la respuesta completa en un diccionario.
        """
        client_info = self.authorized_client.client_info
        user_info = self.authorized_client.user_info

        if payload.stream:
            raise HTTPException(status_code=501, detail="Streaming is not supported for Claude")
        else:
            return self._regular_completion(
                payload,
                invoice_required,
                client_info.get("userUUID", ""),
                client_info.get("_id", ""),
                user_info.get("userId", "")
            )

    def _regular_completion(
        self,
        payload: ClaudePayload,
        invoice_required: bool,
        client_uuid: str,
        client_id: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Realiza una consulta regular (no en streaming) a Claude usando la API de messages.
        Se verifica el límite de uso (si se requiere facturación) y se registra la utilización.
        """
        if invoice_required:
            usage_limit = get_usage_limit(self.billing_resource["host"], client_uuid)
            if not usage_limit:
                return {"error": "Failed to retrieve usage limits."}

        # Extraer el prompt del último mensaje de payload.messages (o usar cadena vacía si no existe)
        prompt_text = payload.messages[-1].content if payload.messages else ""
        messages_for_api = self.build_messages(prompt_text)
        try:
            response = self.client.messages.create(
                model=self.claude_resource["serverName"],
                messages=messages_for_api,
                max_tokens=int(payload.max_tokens),
                temperature=payload.temperature
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to complete Claude request: {str(e)}")

        if invoice_required:
            messages_as_dict = [msg.dict() for msg in payload.messages]
            log_response = log_token_usage(
                self.billing_resource["host"],
                {
                    "client_id": client_id,
                    "user_id": user_id,
                    "app_id": "Claude Service",
                    "messages": messages_as_dict,
                    "answer": response.content[0].text,
                    "model_identifier": self.claude_resource["serverName"]
                }
            )
            if log_response and "usage" in log_response:
                response["usage"] = log_response["usage"]

        return response
