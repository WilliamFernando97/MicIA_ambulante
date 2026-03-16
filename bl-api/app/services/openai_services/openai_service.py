import httpx
import json
import logging
from typing import Dict, Any
from fastapi import HTTPException
from openai import OpenAI

from app.utils.config import settings
from app.shared.usage_token import get_usage_limit, log_token_usage
from app.services.auth_service.models import AuthorizedUser
from .models import OpenAIPayload, OpenAIMessage, OpenAITool

logger = logging.getLogger(__name__)

class OpenAIService:
	def __init__(self, authorized_client: AuthorizedUser):
		self.authorized_client = authorized_client
		client_info = self.authorized_client.client_info

		# Verificar que el recurso OpenAI esté disponible.
		openai_resource = next(
			(res for res in client_info.get("appResources", []) if res["name"] == "OpenAI"),
			None
		)
		if not openai_resource:
			raise HTTPException(status_code=403, detail="Client does not have access to OpenAI")
		
		billing_resource = next(
			(res for res in client_info.get("appResources", []) if res["name"] == "Billing"),
			None
		)
		if not billing_resource:
			raise HTTPException(status_code=403, detail="Client does not have access to Billing")
		
		self.openai_resource = openai_resource
		self.billing_resource = billing_resource
		self.api_key = self.openai_resource["apiKey"]
		
		# Configurar la API key para el SDK de OpenAI.
		self.client = OpenAI(api_key=self.api_key)
	
	def _convert_message(self, message: OpenAIMessage) -> Dict[str, str]:
		"""
		Convierte un OpenAIMessage en el formato requerido por el SDK de OpenAI.
		"""
		return {"role": message.role.lower(), "content": message.content}
	
	def openai_completion_with_client_service(
		self, payload: OpenAIPayload, invoice_required: bool
	) -> Dict[str, Any]:
		client_info = self.authorized_client.client_info
		user_info = self.authorized_client.user_info

		if payload.stream:
			raise HTTPException(status_code=501, detail="Streaming is not supported for OpenAI")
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
		payload: OpenAIPayload,
		invoice_required: bool,
		client_uuid: str,
		client_id: str,
		user_id: str
	) -> Dict[str, Any]:
		# Verificar límites de uso si se requiere facturación.
		if invoice_required:
			usage_limit = get_usage_limit(self.billing_resource["host"], client_uuid)
			if not usage_limit:
				return {"error": "Failed to retrieve usage limits."}
		
		payload_dict = payload.dict(exclude_none=True)  # Convertir el payload a diccionario
		payload_dict["model"] = self.openai_resource["serverName"]
		
		response = self.client.chat.completions.create(**payload_dict)
		
		if invoice_required:
			messages_as_dict = [msg.dict() for msg in payload.messages]
			log_response = log_token_usage(
				self.billing_resource["host"],
				{
					"client_id": client_id,
					"user_id": user_id,
					"app_id": "OpenAI Service",
					"messages": messages_as_dict,
					"answer": response.choices[0].message.tool_calls[0].function.name,
					"model_identifier": self.openai_resource["serverName"]
				}
			)
			if log_response and "usage" in log_response:
				response["usage"] = log_response["usage"]

		return response
