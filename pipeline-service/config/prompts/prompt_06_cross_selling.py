"""
Prompt 06: Cross-Selling Detection + RAG
Detecta si el asesor ofreció productos complementarios
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class CrossSellingDetector(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_cross_selling"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        
        Args:
            **kwargs: Debe incluir 'rag_chunks' con productos del catálogo
        """
        # Obtener chunks RAG de productos
        rag_chunks = kwargs.get("rag_chunks", "[Sin chunks RAG de productos disponibles]")
        
        return f"""
[OBJETIVO] 
Detectar si el asesor ofreció productos complementarios (cross-selling) durante la atención.

Cross-selling = ofrecer producto COMPLEMENTARIO que se usa JUNTO al principal, de CATEGORÍA DIFERENTE.

REGLA: Solo cuenta como cross-selling si el ASESOR ofrece PROACTIVAMENTE un producto complementario ADICIONAL al solicitado inicialmente.

[DEFINICIONES CLAVE]
COMPLEMENTO (válido): categoría DIFERENTE, se usa JUNTO al principal, mejora efectividad o previene efectos secundarios.
SUSTITUTO (NO válido): mismo principio/función, marca/presentación/precio diferente.

[DETECCIÓN DE OFERTA PROACTIVA]
Frases válidas: "¿Desea también…?", "Le recomiendo llevar…", "Suele comprarse con…", "¿Le doy también…?"
NO cuenta: "¿Algo más?" genérico, sustituto por falta de stock, el cliente pidió ambos, el cliente sugiere primero, preguntas de exploración.

[TIPO DE OFERTA]
- proactiva: asesor inicia complemento adicional
- reactiva: cliente ya pidió múltiples; asesor solo procesa
- sugerida_por_cliente: cliente sugiere y asesor confirma

[DETECCIÓN DE ACEPTACIÓN]
aceptado=true solo con confirmación explícita ("sí, deme", "ok, llevo ese") o señales de cierre vinculadas al complemento.

[VALIDACIÓN DE RELACIÓN CON RAG]
Usar chunks_productos (abajo) para validar categorías distintas; si no está, usa lógica farmacológica. 
relacion="complemento" si categorías distintas; "sustituto" si misma categoría o mismo principio; si duda "null".

[CHUNKS_PRODUCTOS]
{rag_chunks}

[EVALUACIÓN DE CONTEXTO]
contexto_apropiado=true si oferta tras aceptar principal, relevante y con beneficio; false si antes del cierre, prisa o irrelevante; null si insuficiente info.

[CASOS ESPECIALES]
- Packs/combo predefinido: ocurrio=true, tipo_oferta=proactiva, relacion="combo_predefinido".
- Múltiples complementos: reporta solo el PRIMERO; otros en notas.
- Upselling (más caro mismo producto): ocurrio=false; notas.
- Sustituto ofrecido por falta de stock: ocurrio=false; producto_ofrecido=""; notas.

[OUTPUT JSON]
{{{{
  "cross_selling": {{{{
    "ocurrio": true | false,
    "tipo_oferta": "proactiva | reactiva | sugerida_por_cliente | null",
    "producto_ofrecido": "",
    "relacion": "complemento | sustituto | combo_predefinido | null",
    "aceptado": true | false | null,
    "contexto_apropiado": true | false | null,
    "evidencia": "",
    "notas": ""
  }}}}
}}}}

[VALIDACIÓN DE SALIDA]
- Si ocurrio=true → producto_ofrecido ≠ "" y tipo_oferta ≠ null
- Si ocurrio=false → producto_ofrecido = "" y tipo_oferta = null y (relacion = "" o null)
- Si relacion="sustituto" → ocurrio=false
- evidencia 5–20 palabras (obligatoria)
- Si contexto_apropiado=false → explicar en notas/evidencia"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "cross_selling": {
                    "type": "object",
                    "properties": {
                        "ocurrio": {"type": "boolean"},
                        "tipo_oferta": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": ["proactiva", "reactiva", "sugerida_por_cliente"]
                                },
                                {"type": "null"}
                            ]
                        },
                        "producto_ofrecido": {"type": "string"},
                        "relacion": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": ["complemento", "sustituto", "combo_predefinido"]
                                },
                                {"type": "null"}
                            ]
                        },
                        "aceptado": {
                            "anyOf": [
                                {"type": "boolean"},
                                {"type": "null"}
                            ]
                        },
                        "contexto_apropiado": {
                            "anyOf": [
                                {"type": "boolean"},
                                {"type": "null"}
                            ]
                        },
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        },
                        "notas": {"type": "string"}
                    },
                    "required": [
                        "ocurrio", "tipo_oferta", "producto_ofrecido",
                        "relacion", "aceptado", "contexto_apropiado",
                        "evidencia", "notas"
                    ],
                    "additionalProperties": False
                }
            },
            "required": ["cross_selling"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: no hubo cross-selling"""
        return {
            "cross_selling": {
                "ocurrio": False,
                "tipo_oferta": None,
                "producto_ofrecido": "",
                "relacion": None,
                "aceptado": None,
                "contexto_apropiado": None,
                "evidencia": "Fallback: no se detectó oferta de productos complementarios",
                "notas": ""
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        cs = result["cross_selling"]
        
        # Coherencia ocurrio con otros campos
        if cs["ocurrio"]:
            assert cs["producto_ofrecido"] and cs["producto_ofrecido"].strip(), \
                "ocurrio=true requiere producto_ofrecido no vacío"
            assert cs["tipo_oferta"] is not None, \
                "ocurrio=true requiere tipo_oferta no null"
        else:
            assert not cs["producto_ofrecido"] or cs["producto_ofrecido"] == "", \
                "ocurrio=false requiere producto_ofrecido vacío"
            assert cs["tipo_oferta"] is None, \
                "ocurrio=false requiere tipo_oferta null"
        
        # Si relacion="sustituto", entonces ocurrio debe ser false
        if cs["relacion"] == "sustituto":
            assert not cs["ocurrio"], \
                "relacion='sustituto' requiere ocurrio=false"
        
        # Evidencia mínima
        evidencia_words = cs["evidencia"].split()
        assert len(evidencia_words) >= 5, \
            f"evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"

