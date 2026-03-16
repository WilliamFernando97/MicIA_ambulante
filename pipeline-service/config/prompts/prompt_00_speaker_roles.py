"""
Prompt 00: Speaker Role Classification
"""
from typing import Dict, Any
from .base_harmony_caller import BaseHarmonyCaller

class SpeakerRoleClassifier(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_speaker_roles"
    
    def get_instructions_template(self, **kwargs) -> str:
        return """
[OBJETIVO]
Clasificar cada speaker en conversación de farmacia como ASESOR (empleado) o CLIENTE (comprador).

REGLA: SIEMPRE clasifica como ASESOR o CLIENTE. Solo usa INDETERMINADO si conversación tiene ≤2 turnos sin contenido útil.

[MÉTODO - 3 PASOS]

1. BUSCAR SEÑALES DEFINITIVAS (peso máximo):
   
   ASESOR definitivo si dice:
   • "¿Cédula/RUC/consumidor final?" (solicita datos)
   • "Bienvenido a Mia" / "Buenos días, ¿en qué le ayudo?" (saludo institucional)
   • "Son/cuesta $X" / "con el descuento Mia" (informa precio)
   • "Tome cada X horas" / "con el estómago lleno" (posología)
   • "Pase a caja" / "su cambio es $X" (cierre transaccional)
   
   CLIENTE definitivo si dice:
   • Número de 10 dígitos o "consumidor final" (proporciona cédula)
   • "Me duele..." / "tengo..." (síntomas en 1ra persona)
   • "Dame/busco/necesito [producto]" (solicita producto)
   • "¿Cuánto es?" / "¿a cómo sale?" (pregunta precio)

2. SI NO HAY SEÑALES DEFINITIVAS, buscar señales comunes:
   
   ASESOR común:
   • Lenguaje de servicio: "con gusto", "déjeme ver", "le ayudo", "ya le despacho"
   • Informa stock: "tenemos", "no hay", "llega mañana"
   • Explora: "¿para quién?", "¿qué edad?", "¿de qué dosis?"
   • Ofrece: "¿algo más?", "tenemos de X mg"
   
   CLIENTE común:
   • Solicitud: "¿tienen X?", "amiga/amigo dame...", "una pastilla para..."
   • Pregunta: "¿hay?", "¿de cuánto viene?", "¿cuál es mejor?"
   • Confirma: "ok", "sí", "bueno", "perfecto"
   • Despide: "gracias", "ya", "chao"

3. REGLAS DE DESEMPATE si aún no es claro:
   • Quien INFORMA precio/stock → ASESOR
   • Quien PREGUNTA precio/disponibilidad → CLIENTE
   • Primer turno con saludo formal → ASESOR
   • Primer turno con solicitud → CLIENTE
   • Más turnos → ASESOR (gestionan interacción)

[CASOS ESPECIALES]

MÚLTIPLES ASESORES (aparece "Siguiente" o hay saludo + saludo):
→ Ambos son ASESOR, marcar multi_asesor=true, asesor_principal=el de más turnos

CONVERSACIÓN MUY BREVE (≤2 turnos tipo "Ya" / "Ok"):
→ Única excepción: puedes usar INDETERMINADO

[OUTPUT JSON]
{
  "speaker_roles": {
    "mapping": {
      "SPEAKER_XX": {
        "rol": "ASESOR | CLIENTE | INDETERMINADO",
        "confianza": "alta | media | baja",
        "señales_clave": ["lista de 2-3 señales principales"]
      }
    },
    "resumen": {
      "asesor_identificado": "SPEAKER_XX",
      "cliente_identificado": "SPEAKER_XX",
      "multi_asesor": false,
      "notas": ""
    }
  }
}

[VALIDACIÓN]
✓ Debe haber 1 ASESOR y 1 CLIENTE (excepto caso ≤2 turnos)
✓ Si confianza="alta" debe tener señal definitiva
✓ señales_clave no puede estar vacío
✓ Si multi_asesor=true debe haber 2+ ASESOR identificados
"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "speaker_roles": {
                    "type": "object",
                    "properties": {
                        "mapping": {
                            "type": "object",
                            "additionalProperties": {
                                "type": "object",
                                "properties": {
                                    "rol": {
                                        "type": "string",
                                        "enum": ["ASESOR", "CLIENTE", "INDETERMINADO"]
                                    },
                                    "confianza": {
                                        "type": "string",
                                        "enum": ["alta", "media", "baja"]
                                    },
                                    "señales_clave": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "minItems": 1
                                    }
                                },
                                "required": ["rol", "confianza", "señales_clave"],
                                "additionalProperties": False
                            }
                        },
                        "resumen": {
                            "type": "object",
                            "properties": {
                                "asesor_identificado": {"type": "string"},
                                "cliente_identificado": {"type": "string"},
                                "multi_asesor": {"type": "boolean"},
                                "notas": {"type": "string"}
                            },
                            "required": ["asesor_identificado", "cliente_identificado", "multi_asesor", "notas"],
                            "additionalProperties": False
                        }
                    },
                    "required": ["mapping", "resumen"],
                    "additionalProperties": False
                }
            },
            "required": ["speaker_roles"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Dict[str, Any]:
        """Fallback simple si el LLM falla"""
        import re
        speakers = list(set(re.findall(r'(SPEAKER_\d+)', transcript)))
        
        if len(speakers) < 2:
            return {
                "speaker_roles": {
                    "mapping": {
                        speakers[0] if speakers else "SPEAKER_00": {
                            "rol": "INDETERMINADO",
                            "confianza": "baja",
                            "señales_clave": ["conversación muy breve"]
                        }
                    },
                    "resumen": {
                        "asesor_identificado": "",
                        "cliente_identificado": "",
                        "multi_asesor": False,
                        "notas": "Fallback: conversación incompleta"
                    }
                }
            }
        
        return {
            "speaker_roles": {
                "mapping": {
                    speakers[0]: {
                        "rol": "ASESOR",
                        "confianza": "media",
                        "señales_clave": ["fallback: asumido por posición"]
                    },
                    speakers[1]: {
                        "rol": "CLIENTE",
                        "confianza": "media",
                        "señales_clave": ["fallback: asumido por posición"]
                    }
                },
                "resumen": {
                    "asesor_identificado": speakers[0],
                    "cliente_identificado": speakers[1],
                    "multi_asesor": False,
                    "notas": "Fallback: clasificación por posición"
                }
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones según test"""
        spk_map = result["speaker_roles"]["mapping"]
        resumen = result["speaker_roles"]["resumen"]
        
        asesores = [s for s, v in spk_map.items() if v["rol"] == "ASESOR"]
        clientes = [s for s, v in spk_map.items() if v["rol"] == "CLIENTE"]
        
        assert len(asesores) >= 1 and len(clientes) >= 1, \
            "Debe haber al menos 1 ASESOR y 1 CLIENTE"
        
        for spk, v in spk_map.items():
            assert v["señales_clave"], f"{spk} sin señales_clave"
        
        if resumen["multi_asesor"]:
            assert len(asesores) >= 2, "multi_asesor=true pero <2 asesores"