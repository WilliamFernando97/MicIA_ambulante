from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class OpenAIMessage(BaseModel):
    role: str  # Valores posibles: "system", "user", "assistant"
    content: str

class OpenAITool(BaseModel):
    type: str
    function: Dict[str, Any]  # Puedes especificar más la estructura de "function" si es necesario

class OpenAIPayload(BaseModel):
    messages: List[OpenAIMessage]
    temperature: float
    max_tokens: int
    stream: bool
    top_p: Optional[float] = None  # Opcional
    seed: Optional[int] = None     # Opcional
    nvext: Optional[Dict[str, Any]] = None  # Configuraciones adicionales, por ejemplo top_k
    tools: Optional[List[OpenAITool]] = None
