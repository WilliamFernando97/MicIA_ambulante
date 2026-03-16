"""
Clase base para llamadas a Harmony con function calling
"""
import os
import json
import time
import requests
import logging
from typing import Dict, Any, Optional, Callable
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

class BaseHarmonyCaller(ABC):
    """
    Clase base para todos los prompts de Harmony con function calling
    """
    
    def __init__(self):
        self.base_url = os.getenv(
            "NIM_BASE_URL", 
            "https://llmcore-workspace-core-gpt-oss-120b.ai-dev.i.telconet.net"
        ).rstrip("/")
        self.model = os.getenv("NIM_MODEL", "openai/gpt-oss-120b")
        self.auth = os.getenv("NIM_AUTH")
        self.url = f"{self.base_url}/v1/responses"
        
        self.headers = {"Content-Type": "application/json"}
        if self.auth:
            self.headers["Authorization"] = self.auth
    
    @abstractmethod
    def get_tool_name(self) -> str:
        """Nombre del tool para este prompt"""
        pass
    
    @abstractmethod
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        Debe incluir TODOS los bloques del prompt excepto [TRANSCRIPT].
        
        IMPORTANTE: NO incluir [TRANSCRIPT] aquí, se agrega automáticamente.
        """
        pass
    
    @abstractmethod
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para el output"""
        pass
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Resultado fallback si el LLM falla completamente (OPCIONAL).
        
        Por defecto retorna None (sin fallback).
        Subclases pueden implementar lógica determinista.
        
        Args:
            transcript: Texto de la conversación
            **kwargs: Argumentos adicionales
            
        Returns:
            dict o None: Resultado fallback o None si no hay
        """
        return None
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """
        Validaciones post-LLM (OPCIONAL).
        
        Por defecto no hace nada (pass).
        Subclases pueden implementar validaciones de lógica de negocio
        que JSON Schema no puede validar.
        
        Args:
            result: Resultado del LLM
            **kwargs: Argumentos adicionales
            
        Raises:
            AssertionError: Si validación falla
        """
        pass
    
    def build_instructions(self, **kwargs) -> str:
        """
        Construye las instrucciones SIN el transcript.
        
        Patrón según TEST PROMPTS.txt:
        1. Header común (You are gpt-oss-120b...)
        2. Template del prompt (objetivos, reglas, schema, etc.)
        3. Placeholder para [TRANSCRIPT] (se pasa en 'input')
        4. Recordatorio final de usar function calling
        
        IMPORTANTE: El transcript NO va aquí, va en el campo 'input' del payload.
        """
        # Header común para todos los prompts
        header = """You are gpt-oss-120b using Harmony. Language: es-ES.
Devuelve resultados SOLO mediante function calling (no texto libre). En conflictos: System > Developer > User.
No muestres cadenas de pensamiento.
"""
        
        # Obtener template específico del prompt
        template = self.get_instructions_template(**kwargs)
        
        # Construir instrucciones completas SIN transcript
        full_instructions = f"""{header}

{template}

Responde EXCLUSIVAMENTE llamando al tool con el JSON pedido. Nada de texto libre.
"""
        return full_instructions
    
    def build_payload(
        self, 
        transcript: str, 
        tool_choice: str = "auto",
        temperature: float = 0.0,
        max_output_tokens: int = 1024,
        max_tool_calls: int = 4,
        parallel_tool_calls: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Construye el payload para /v1/responses
        
        Patrón según TEST PROMPTS.txt:
        - input: Solo el transcript con label [TRANSCRIPT]
        - instructions: Prompt completo SIN transcript
        - top_p: 1.0 (NO usar 0.0, causa problemas)
        - max_tool_calls: Número máximo de llamadas al tool
        - parallel_tool_calls: Habilita llamadas paralelas
        - reasoning_effort: "none" para deshabilitar chain-of-thought
        """
        return {
            "model": self.model,
            "input": f"[TRANSCRIPT]\n{transcript}",
            "instructions": self.build_instructions(**kwargs),  # SIN transcript!
            "temperature": temperature,
            "top_p": 1.0,  # Crítico: NO usar 0.0
            "max_output_tokens": max_output_tokens,
            "tool_choice": tool_choice,
            "max_tool_calls": max_tool_calls,
            "parallel_tool_calls": parallel_tool_calls,
            "tools": [{
                "type": "function",
                "name": self.get_tool_name(),
                "description": f"Tool para retornar salida estructurada de: {self.get_tool_name()}",
                "strict": True,
                "parameters": self.get_json_schema()
            }]
        }
    
    def extract_tool_args(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Extrae los arguments del function_call
        """
        tool_name = self.get_tool_name()
        for item in data.get("output", []):
            if item.get("type") == "function_call" and item.get("name") == tool_name:
                args_raw = item.get("arguments")
                return json.loads(args_raw) if isinstance(args_raw, str) else args_raw
        return None
    
    def call(
        self, 
        transcript: str,
        retry_with_required: bool = True,
        use_fallback: bool = True,
        timeout: int = 120,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Llamada principal al LLM con retry y fallback
        
        Args:
            transcript: Texto de la conversación
            retry_with_required: Reintentar con tool_choice="required" si falla
            use_fallback: Usar fallback local si todo falla
            timeout: Timeout en segundos
            **kwargs: Argumentos adicionales para el prompt
            
        Returns:
            Dict con el resultado estructurado
        """
        # Intento 1: tool_choice="auto"
        logger.info(f"🔄 Llamando {self.get_tool_name()} (auto)...")
        t0 = time.time()
        
        try:
            payload = self.build_payload(transcript, tool_choice="auto", **kwargs)
            resp = requests.post(
                self.url, 
                headers=self.headers, 
                json=payload, 
                timeout=timeout
            )
            dt = time.time() - t0
            logger.info(f"✅ HTTP {resp.status_code} · {dt:.2f}s")
            
            if resp.status_code != 200:
                logger.error(f"❌ Error HTTP {resp.status_code}: {resp.text[:500]}")
                raise RuntimeError(f"HTTP {resp.status_code}")
            
            data = resp.json()
            args = self.extract_tool_args(data)
            
            if args:
                logger.info(f"✅ {self.get_tool_name()} completado (auto)")
                self.validate_result(args, **kwargs)
                return args
                
        except Exception as e:
            logger.warning(f"⚠️ Intento 'auto' falló: {str(e)}")
        
        # Intento 2: tool_choice="auto" con parámetros aumentados (Harmony solo acepta "auto")
        if retry_with_required:
            logger.info(f"🔄 Reintentando {self.get_tool_name()} (auto con params aumentados)...")
            t1 = time.time()
            
            try:
                payload = self.build_payload(
                    transcript, 
                    tool_choice="auto",        # Harmony solo acepta "auto"
                    max_output_tokens=1536,    # Aumentar tokens
                    max_tool_calls=6,          # Aumentar llamadas (TEST PROMPTS.txt línea 3115)
                    **kwargs
                )
                resp2 = requests.post(
                    self.url, 
                    headers=self.headers, 
                    json=payload, 
                    timeout=timeout
                )
                dt2 = time.time() - t1
                logger.info(f"✅ HTTP {resp2.status_code} · {dt2:.2f}s")
                
                if resp2.status_code == 200:
                    data2 = resp2.json()
                    args = self.extract_tool_args(data2)
                    
                    if args:
                        logger.info(f"✅ {self.get_tool_name()} completado (required)")
                        self.validate_result(args, **kwargs)
                        return args
                        
            except Exception as e:
                logger.warning(f"⚠️ Intento 'required' falló: {str(e)}")
        
        # Fallback local
        if use_fallback:
            logger.warning(f"⚠️ Usando fallback local para {self.get_tool_name()}")
            fallback = self.get_fallback_result(transcript, **kwargs)
            
            if fallback:
                self.validate_result(fallback, **kwargs)
                return fallback
        
        # Si todo falla
        raise RuntimeError(
            f"No se pudo obtener respuesta de {self.get_tool_name()} "
            f"después de todos los intentos"
        )
    
    def execute(self, transcript: str, **kwargs) -> Dict[str, Any]:
        """
        Método de conveniencia para ejecutar el prompt.
        Alias de call() para mantener compatibilidad con código existente.
        
        Args:
            transcript: Texto de la conversación
            **kwargs: Argumentos adicionales para el prompt
            
        Returns:
            Dict con el resultado estructurado
        """
        return self.call(transcript, **kwargs)