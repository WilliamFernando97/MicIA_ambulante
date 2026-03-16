"""
Prompt 02: Product Detection + RAG
Detecta productos mencionados, los mapea al catálogo SKU y determina disponibilidad
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class ProductDetector(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_productos_detectados"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        
        Args:
            **kwargs: Debe incluir 'rag_chunks' con los candidatos SKU
        """
        # Obtener chunks RAG de productos
        rag_chunks = kwargs.get("rag_chunks", "[Sin chunks RAG disponibles]")
        
        return f"""
[OBJETIVO]
Detectar productos mencionados en conversación de farmacia, mapearlos al catálogo SKU y determinar disponibilidad.

REGLAS CRÍTICAS:
1. Detectar TODOS los productos mencionados (no omitir ninguno)
2. Siempre intentar mapear al catálogo usando chunks RAG
3. Determinar `intencion_principal` de la conversación
4. Distinguir entre disponible (true), no disponible (false), e indeterminado (null)

[RAG - CANDIDATOS SKU]
Los chunks RAG contienen productos del catálogo en formato:
Codigo_Producto | Nombre_Producto | Categoria | Principio_Activo | Forma | Generico | Marca | Estado

{rag_chunks}

[DETECCIÓN DE INTENCIÓN]
Determinar intención a nivel conversación:
COMPRA: (imperativos, acepta precio, señales de cierre: cédula/pago/posología/despacho, especifica cantidad)
CONSULTA: (pregunta sin aceptar, características, "solo preguntaba", sin cierre)
OTRO: (truncada, reclamo/devolución, no busca producto)

→ Asignar "compra", "consulta" u "otro" a campo `intencion_principal`

[MAPEO AL CATÁLOGO SKU]
PASO 1 - Extraer lo que cliente pide (sustancia/nombre, forma, dosis, marca)
PASO 2 - Buscar en candidatos RAG:
- EXACTO: principio activo y (si hay) dosis/forma coinciden
- PARCIAL: principio activo coincide, cliente no especifica dosis/forma, único candidato
- AMBIGUO: principio coincide, múltiples candidatos similares
- SIN MATCH: no coincide con RAG o es no farmacéutico
PASO 3 - Seleccionar candidato (exacto > parcial único > ambiguo primero > sin match)
PASO 4 - CRÍTICO: Si catalogo_match=true:
  • `nombre_detectado` = NOMBRE COMPLETO DEL SKU (desde RAG, NO desde transcripción)
  • Llenar TODOS los campos SKU con datos del catálogo
  Si catalogo_match=false:
  • `nombre_detectado` = lo que dijo el cliente (desde transcripción)
  • Todos campos sku = null

[DETERMINACIÓN DE DISPONIBILIDAD]
- DISPONIBLE=true: señales de cierre (cédula, posología, "ya le despacho", "gracias por comprar", etc.)
- DISPONIBLE=false: negativa explícita/agotado/sin stock/derivación/futuro
- DISPONIBLE=null: indeterminado (solo precio, sin confirmación, contexto insuficiente)
- Venta perdida: disponible=false, catalogo_match=true, evidencia "no hay/sin stock/…"

[MÚLTIPLES PRODUCTOS]
- 1 entrada por producto distinto. Unificar duplicados del mismo SKU.
- Diferentes presentaciones/dosis ⇒ entradas separadas.
- Concatenar evidencia.

[CONFUSION SETS ASR]
Formas: tabletas≈pastillas≈comprimidos≈cápsulas; jarabe≈suspensión≈líquido≈sirope; crema≈pomada≈gel≈ungüento; gotas≈solución oftálmica≈colirio
Dosis: 500mg≈medio gramo; 1g≈1000mg
Genéricos: genérico≈similar≈bioequivalente≈sin marca
Coloquialismos: "para tomar"→oral, "para ponerse"→tópico, "para el dolor"→analgésico

[OUTPUT JSON]
{{
  "intencion_principal": "compra | consulta | otro",
  "productos_solicitados": [
    {{
      "nombre_detectado": "← SI catalogo_match=true: USAR NOMBRE DEL SKU (ej: Paklitax 80mg Caja x 30 Tabletas). SI catalogo_match=false: usar lo de transcripción",
      "disponible": true | false | null,
      "catalogo_match": true | false,
      "nivel_certeza": "exacto | parcial | ambiguo",
      "evidencia": "",
      "sku": {{
        "codigo": null,
        "nombre": "← MISMO que nombre_detectado si catalogo_match=true",
        "categoria": null,
        "principio_activo": null,
        "forma_farmaceutica": null,
        "es_generico": null,
        "marca": null
      }}
    }}
  ],
  "resumen": {{
    "total_detectados": 0,
    "total_con_match_catalogo": 0,
    "total_disponibles_true": 0,
    "total_disponibles_false": 0,
    "total_disponibles_null": 0,
    "intencion_compra_detectada": false
  }}
}}

[VALIDACIÓN]
✓ Cada producto debe tener evidencia no vacía
✓ Si catalogo_match=true, entonces sku.codigo no es null Y nombre_detectado = sku.nombre
✓ Si catalogo_match=false, entonces todos campos sku son null
✓ nivel_certeza ∈ {{exacto, parcial, ambiguo}}
✓ Suma de disponibles = total_detectados
✓ intencion_principal no puede estar vacío"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "intencion_principal": {
                    "type": "string",
                    "enum": ["compra", "consulta", "otro"]
                },
                "productos_solicitados": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "nombre_detectado": {"type": "string", "minLength": 1},
                            "disponible": {
                                "anyOf": [
                                    {"type": "boolean"},
                                    {"type": "null"}
                                ]
                            },
                            "catalogo_match": {"type": "boolean"},
                            "nivel_certeza": {
                                "type": "string",
                                "enum": ["exacto", "parcial", "ambiguo"]
                            },
                            "evidencia": {"type": "string", "minLength": 5},
                            "sku": {
                                "type": "object",
                                "properties": {
                                    "codigo": {
                                        "anyOf": [{"type": "string"}, {"type": "null"}]
                                    },
                                    "nombre": {
                                        "anyOf": [{"type": "string"}, {"type": "null"}]
                                    },
                                    "categoria": {
                                        "anyOf": [{"type": "string"}, {"type": "null"}]
                                    },
                                    "principio_activo": {
                                        "anyOf": [{"type": "string"}, {"type": "null"}]
                                    },
                                    "forma_farmaceutica": {
                                        "anyOf": [{"type": "string"}, {"type": "null"}]
                                    },
                                    "es_generico": {
                                        "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                    },
                                    "marca": {
                                        "anyOf": [{"type": "string"}, {"type": "null"}]
                                    }
                                },
                                "required": [
                                    "codigo", "nombre", "categoria", "principio_activo",
                                    "forma_farmaceutica", "es_generico", "marca"
                                ],
                                "additionalProperties": False
                            }
                        },
                        "required": [
                            "nombre_detectado", "disponible", "catalogo_match",
                            "nivel_certeza", "evidencia", "sku"
                        ],
                        "additionalProperties": False
                    }
                },
                "resumen": {
                    "type": "object",
                    "properties": {
                        "total_detectados": {"type": "integer", "minimum": 0},
                        "total_con_match_catalogo": {"type": "integer", "minimum": 0},
                        "total_disponibles_true": {"type": "integer", "minimum": 0},
                        "total_disponibles_false": {"type": "integer", "minimum": 0},
                        "total_disponibles_null": {"type": "integer", "minimum": 0},
                        "intencion_compra_detectada": {"type": "boolean"}
                    },
                    "required": [
                        "total_detectados", "total_con_match_catalogo",
                        "total_disponibles_true", "total_disponibles_false",
                        "total_disponibles_null", "intencion_compra_detectada"
                    ],
                    "additionalProperties": False
                }
            },
            "required": ["intencion_principal", "productos_solicitados", "resumen"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: sin productos detectados"""
        return {
            "intencion_principal": "otro",
            "productos_solicitados": [],
            "resumen": {
                "total_detectados": 0,
                "total_con_match_catalogo": 0,
                "total_disponibles_true": 0,
                "total_disponibles_false": 0,
                "total_disponibles_null": 0,
                "intencion_compra_detectada": False
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        productos = result.get("productos_solicitados", [])
        resumen = result.get("resumen", {})
        
        # Validar coherencia de conteos
        assert resumen["total_detectados"] == len(productos), \
            f"total_detectados ({resumen['total_detectados']}) != len(productos) ({len(productos)})"
        
        # Validar suma de disponibles
        suma_disponibles = (
            resumen["total_disponibles_true"] +
            resumen["total_disponibles_false"] +
            resumen["total_disponibles_null"]
        )
        assert suma_disponibles == resumen["total_detectados"], \
            f"Suma de disponibles ({suma_disponibles}) != total_detectados ({resumen['total_detectados']})"
        
        # Validar cada producto
        for idx, prod in enumerate(productos):
            # Si hay match, debe tener código SKU Y nombre_detectado = sku.nombre
            if prod["catalogo_match"]:
                assert prod["sku"]["codigo"] is not None, \
                    f"Producto {idx}: catalogo_match=true pero sku.codigo es null"
                assert prod["sku"]["nombre"] is not None, \
                    f"Producto {idx}: catalogo_match=true pero sku.nombre es null"
                # NUEVA VALIDACIÓN: nombre_detectado debe coincidir con sku.nombre
                assert prod["nombre_detectado"] == prod["sku"]["nombre"], \
                    f"Producto {idx}: nombre_detectado ('{prod['nombre_detectado']}') != sku.nombre ('{prod['sku']['nombre']}'). DEBE usar el nombre del SKU del catálogo."
            else:
                # Si no hay match, todos los campos SKU deben ser null
                sku = prod["sku"]
                assert all(v is None for v in sku.values()), \
                    f"Producto {idx}: catalogo_match=false pero SKU tiene valores no-null"
            
            # Validar evidencia mínima
            assert len(prod["evidencia"].split()) >= 3, \
                f"Producto {idx}: evidencia debe tener al menos 3 palabras"
        
        # Validar total_con_match_catalogo
        count_match = sum(1 for p in productos if p["catalogo_match"])
        assert count_match == resumen["total_con_match_catalogo"], \
            f"total_con_match_catalogo inconsistente: {resumen['total_con_match_catalogo']} vs {count_match}"

