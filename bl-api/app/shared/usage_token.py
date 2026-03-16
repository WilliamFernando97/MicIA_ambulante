import httpx
import json
import re
from typing import Dict, Any, Optional

async def log_token_usage(service_url: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Registra el consumo de tokens en el servicio especificado.

    Parameters:
    - service_url (str): URL del servicio de conteo de tokens.
    - data (Dict[str, Any]): Datos a enviar en el cuerpo de la solicitud, que contiene el campo 'messages'.

    Returns:
    - Optional[Dict[str, Any]]: La respuesta del servicio si el status es 200, de lo contrario None.
    """
    url = f"{service_url}/countTokens"

    # Convertir el campo 'messages' en un string con formato JSON
    messages = data.get("messages", [])
    formatted_messages = json.dumps(messages, ensure_ascii=False)

    # Aplicar el formato de reemplazo al JSON string
    formatted_messages = (
        formatted_messages
        .replace('"', '\\"')         # Escapar comillas dobles
        .replace('\n', '\\n')        # Reemplazar saltos de línea por \n
        .replace('\t', '\\t')        # Reemplazar tabs por \t si es necesario
    )
    formatted_messages = re.sub(r',', ',\n', formatted_messages)   # Agregar salto de línea después de cada coma
    formatted_messages = re.sub(r'{', '{\n', formatted_messages)   # Abrir objeto en una nueva línea
    formatted_messages = re.sub(r'}', '\n}', formatted_messages)   # Cerrar objeto en una nueva línea

    # Crear el nuevo cuerpo de la solicitud
    payload = {
        "client_id": data.get("client_id"),
        "user_id": data.get("user_id"),
        "app_id": data.get("app_id"),
        "question": formatted_messages,
        "answer": data.get("answer", ""),
        "model_identifier": data.get("model_identifier", "")
    }

    # Realizar la solicitud POST al servicio
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload)
            response.raise_for_status()  # Asegura que se levante una excepción si el status no es 200
            
            if response.status_code == 200:
                return response.json()  # Retorna el objeto de respuesta si la solicitud fue exitosa
            
        except httpx.HTTPStatusError as e:
            print(f"Error al hacer la solicitud POST a {url}: {e}")
        except httpx.RequestError as e:
            print(f"Error de conexión al servicio {url}: {e}")
        
    return None  # Retorna None si hubo un error


async def get_usage_limit(service_url: str, client_uuid: str) -> Optional[Dict[str, Any]]:
    """
    Obtiene el límite de uso y el consumo actual para el cliente especificado.

    Parameters:
    - service_url (str): URL del servicio de conteo de tokens.
    - client_uuid (str): UUID del cliente para consultar el límite de uso.

    Returns:
    - Optional[Dict[str, Any]]: La respuesta del servicio con los límites de uso si el status es 200, de lo contrario None.
    """
    url = f"{service_url}/usage-limit-by-client/{client_uuid}"
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url)
            response.raise_for_status()  # Asegura que se levante una excepción si el status no es 200
            
            if response.status_code == 200:
                return response.json()  # Retorna el objeto de respuesta si la solicitud fue exitosa
            
        except httpx.HTTPStatusError as e:
            print(f"Error al hacer la solicitud GET a {url}: {e}")
        except httpx.RequestError as e:
            print(f"Error de conexión al servicio {url}: {e}")
        
    return None  # Retorna None si hubo un error