from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class ClaudeMessage(BaseModel):
    role: str
    content: str

class ClaudeTool(BaseModel):
    type: str
    function: Dict[str, Any]  # Puedes definir una estructura más precisa si lo requieres

class ClaudePayload(BaseModel):
    messages: List[ClaudeMessage]
    temperature: float
    max_tokens: int
    stream: bool
    stop_sequences: Optional[List[str]] = None  # Opcional: secuencias que indican el fin de la respuesta
    model: Optional[str] = "claude-v1"  # Modelo por defecto
    top_p: Optional[float] = None  # Opcional, para controlar la diversidad de la respuesta
    tools: Optional[List[ClaudeTool]] = None  # Lista de herramientas, cada una del tipo ClaudeTool
