"""
Prompt 03: Need Resolution
Determina si la necesidad del cliente fue resuelta durante la atención
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class NeedResolutionAnalyzer(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_necesidad_resuelta"
    
    def get_instructions_template(self, **kwargs) -> str:
        """Template de instrucciones SIN el transcript"""
        return """
[OBJETIVO]
Determinar si la necesidad del cliente fue resuelta durante la atención en mostrador de farmacia.

REGLA: Priorizar TRUE o FALSE. Solo usar INDETERMINADO en casos extremos de información insuficiente.

[SEÑALES DE RESOLUCIÓN]

La necesidad se considera RESUELTA (true) si hay al menos UNA de estas señales:

SEÑALES DE CIERRE TRANSACCIONAL:
- Solicitud de identificación: "¿cédula?", "¿consumidor final?", "¿RUC?"
- Cliente proporciona cédula: dice número de 10 dígitos
- Proceso de pago: "pase a caja", "son $X", "¿efectivo o tarjeta?"
- Entrega confirmada: "ya le despacho", "aquí está", "en la bolsa"
- Cliente paga: menciona dinero, tarjeta, "aquí tiene"
- Cambio dado: "su cambio es $X", "su vuelto"
- Agradecimiento de compra: "gracias por comprar", "vuelva pronto"

SEÑALES DE RESOLUCIÓN SIN COMPRA DIRECTA:
- Posología explicada: "tome cada 12 horas", "con el estómago lleno"
  (implica que se entregó el producto)
- Derivación ACEPTADA: "en matriz hay" + cliente acepta ir
- Alternativa ACEPTADA: "no hay X pero tengo Y" + cliente acepta Y
- Información proporcionada: cliente pregunta características y queda satisfecho

ACEPTACIÓN EXPLÍCITA DEL CLIENTE:
- "Ok, llevo ese"
- "Sí, deme"
- "Perfecto" / "Dale" / "Bueno" (en contexto de aceptación)
- "Ya" (aceptando)

[CUÁNDO USAR CADA VALOR]

TRUE - Necesidad resuelta:
Hay al menos 1 señal de cierre transaccional, O hay derivación/alternativa aceptada, O hay aceptación verbal clara con contexto de concreción.

FALSE - Necesidad NO resuelta:
- Asesor dice "no hay" sin alternativa + cliente se va
- Cliente rechaza explícitamente: "no gracias", "muy caro", "otra vez"
- Cliente desiste sin concretar después de negociación
- Sin señales de cierre después de consulta

INDETERMINADO - Solo casos extremos:
- Conversación truncada (≤3 turnos sin contenido útil)
- Audio corrupto o ininteligible
- Cliente pregunta pero asesor no responde
- Conversación termina sin conclusión (no es rechazo claro ni cierre)

[DRIVERS DE RESOLUCIÓN]

Si valor="true", identificar cómo se resolvió (driver principal):

- cobro: Señales de pago (cédula, "pase a caja", cambio) - PRIORITARIO
- entrega: Entrega física confirmada ("ya le despacho", "aquí está")
- posologia: Instrucciones de uso dadas (implica entrega)
- derivacion: Referencia a otra ubicación/horario aceptada
- aceptacion_verbal: Cliente acepta sin otras señales transaccionales claras
- otro: Resolución por medio no estándar

PRIORIDAD si hay múltiples señales: cobro > entrega > posologia > derivacion > aceptacion_verbal

[RAZÓN DE NO RESOLUCIÓN]

Si valor="false", identificar por qué:

- sin_stock: Producto no disponible, sin alternativa aceptada
- precio_alto: Cliente rechaza por considerar caro
- cliente_desiste: Cliente decide no comprar sin razón clara
- sin_alternativa: No hay producto y no se ofrece opción
- otro: Otro motivo (especificar en evidencia)

[CASOS ESPECIALES]

RESOLUCIÓN PARCIAL (múltiples productos):
Cliente pedía A+B+C, solo obtiene A+B:
→ TRUE si cliente acepta la resolución parcial
→ Evidencia: "resolvió 2 de 3 productos solicitados"

CAMBIO DE NECESIDAD:
Cliente pedía X, termina con Y (alternativa):
→ TRUE si hay cierre con Y
→ Evidencia: "cambió de X a Y, necesidad resuelta"

DERIVACIÓN SIN CONFIRMACIÓN:
Asesor sugiere otra sucursal, cliente no confirma:
→ INDETERMINADO
→ Evidencia: "derivado sin confirmación"

SOLO INFORMACIÓN:
Cliente pregunta características sin intención de compra:
→ TRUE si se le dio la información
→ driver: "aceptacion_verbal" o "otro"

[OUTPUT JSON]
{{
  "necesidad_resuelta": {{
    "valor": "true | false | indeterminado",
    "driver": "cobro | entrega | posologia | derivacion | aceptacion_verbal | otro | null",
    "razon_no_resolucion": "sin_stock | precio_alto | cliente_desiste | sin_alternativa | otro | null",
    "evidencia": ""
  }}
}}

Donde:
- driver: solo si valor="true"
- razon_no_resolucion: solo si valor="false"
- evidencia: siempre (5-20 palabras)

[VALIDACIÓN DE SALIDA]

✓ valor debe ser: "true", "false" o "indeterminado"
✓ evidencia NO puede estar vacía (5-20 palabras)
✓ Si valor="true", driver NO puede ser null
✓ Si valor="false", razon_no_resolucion NO puede ser null
✓ Si valor="indeterminado", driver y razon_no_resolucion deben ser null
✓ evidencia debe contener cita textual o descripción concreta"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "necesidad_resuelta": {
                    "type": "object",
                    "properties": {
                        "valor": {
                            "type": "string",
                            "enum": ["true", "false", "indeterminado"]
                        },
                        "driver": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": ["cobro", "entrega", "posologia", "derivacion", "aceptacion_verbal", "otro"]
                                },
                                {"type": "null"}
                            ]
                        },
                        "razon_no_resolucion": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": ["sin_stock", "precio_alto", "cliente_desiste", "sin_alternativa", "otro"]
                                },
                                {"type": "null"}
                            ]
                        },
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        }
                    },
                    "required": ["valor", "driver", "razon_no_resolucion", "evidencia"],
                    "additionalProperties": False
                }
            },
            "required": ["necesidad_resuelta"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: indeterminado por falta de información"""
        return {
            "necesidad_resuelta": {
                "valor": "indeterminado",
                "driver": None,
                "razon_no_resolucion": None,
                "evidencia": "Fallback: conversación sin señales claras de resolución o rechazo"
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        nr = result["necesidad_resuelta"]
        valor = nr["valor"]
        
        # Validar coherencia de campos según el valor
        if valor == "true":
            assert nr["driver"] is not None, \
                "valor='true' requiere que driver no sea null"
            assert nr["razon_no_resolucion"] is None, \
                "valor='true' requiere que razon_no_resolucion sea null"
        
        elif valor == "false":
            assert nr["razon_no_resolucion"] is not None, \
                "valor='false' requiere que razon_no_resolucion no sea null"
            assert nr["driver"] is None, \
                "valor='false' requiere que driver sea null"
        
        elif valor == "indeterminado":
            assert nr["driver"] is None, \
                "valor='indeterminado' requiere que driver sea null"
            assert nr["razon_no_resolucion"] is None, \
                "valor='indeterminado' requiere que razon_no_resolucion sea null"
        
        # Validar evidencia mínima
        evidencia_words = nr["evidencia"].split()
        assert len(evidencia_words) >= 5, \
            f"evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"

