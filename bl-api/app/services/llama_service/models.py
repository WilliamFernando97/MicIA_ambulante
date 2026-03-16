from pydantic import BaseModel
from typing import List, Optional, Dict, Any, Union

class Message(BaseModel):
    role: str
    content: str

class Tool(BaseModel):
    type: str
    function: Dict[str, Any]  # Puedes usar un modelo más específico si conoces la estructura exacta

class LLama_Payload(BaseModel):
    messages: List[Message]
    temperature: float
    max_tokens: int
    stream: bool
    top_p: Optional[float] = None  # Opcional, no es obligatorio incluirlo en el objeto
    seed: Optional[int] = None     # Opcional, no es obligatorio incluirlo en el objeto
    nvext: Optional[Dict[str, Any]] = None  # Opcional, puede incluir configuraciones como top_k
    tools: Optional[List[Tool]] = None      # Lista de herramientas, cada una de tipo Tool