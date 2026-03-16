"""
Prompt 05: No Purchase Reason + RAG
Identifica el motivo principal por el cual el cliente NO concretó la compra
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class NoPurchaseReasonAnalyzer(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_motivo_no_compra"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        
        Args:
            **kwargs: Debe incluir 'rag_chunks' con categorías de inconformidades
        """
        # Obtener chunks RAG de inconformidades
        rag_chunks = kwargs.get("rag_chunks", "[Sin chunks RAG de inconformidades disponibles]")
        
        return f"""
[OBJETIVO]
Identificar el motivo principal por el cual el cliente NO concretó la compra, cuando hubo intención de comprar.

REGLA: Este análisis SOLO aplica si hubo intención de compra Y la venta no se concretó.

[CONDICIÓN DE APLICACIÓN]

Este análisis aplica cuando se cumplen AMBAS condiciones:
1. Hubo intención explícita de compra
2. La venta NO se concretó (o fue parcial)

INTENCIÓN DE COMPRA (señales):
- Cliente usó imperativos: "dame", "deme", "quiero", "necesito", "busco", "llevo"
- Cliente preguntó disponibilidad: "¿tienen X?"
- Cliente preguntó precio con contexto de compra
- Cliente especificó cantidad: "dos cajas", "tres pastillas"
- Cliente aceptó producto pero no se concretó después

VENTA NO CONCRETADA:
- Sin señales de cierre (cédula, pago, entrega, posología)
- Cliente se va sin comprar
- O venta parcial: compró algunos productos pero NO todos los que quería

SI NO APLICA (marcar aplica=false):
- Solo consulta informativa sin intención: "¿para qué sirve?"
- Venta concretada exitosamente (hay señales de cierre)
- Conversación truncada sin contexto

[CATEGORÍAS DE MOTIVOS]

Identificar el motivo PRINCIPAL de no compra:

SIN_STOCK_SUCURSAL:
- Producto no disponible en esta sucursal
- Señales: "no hay", "sin stock", "agotado", "se acabó"
- Incluye: "llega mañana", "tenemos el lunes" (disponibilidad futura)
- Incluye: "en otra sucursal sí" pero cliente no acepta ir
- NO incluye: si hay alternativa aceptada por el cliente

PRECIO_GÓNDOLA_VS_CAJA:
- Discrepancia entre precio exhibido y precio al cobrar
- Cliente reclama: "en góndola dice $X, por qué cobran $Y"
- "Precio no coincide", "mal etiquetado", "no es el precio de la revista"
- Específicamente DIFERENCIA de precios, no que considere caro en general

FILAS_DEMORA:
- Cliente desiste por tiempo de espera en caja o atención
- Señales: "hay mucha fila", "no puedo esperar", "estoy apurado"
- "Tarda mucho", "qué lento", "me voy, no tengo tiempo"
- Cliente se retira por demora en servicio

PEDIDO_INCOMPLETO:
- Cliente necesita VARIOS productos, faltan algunos críticos
- Cliente enfatiza necesitar el conjunto completo: "necesito todos", "así no me sirve"
- Se va porque el pedido está incompleto
- Diferencia con sin_stock: énfasis en necesitar TODO el conjunto

MALA_ATENCION:
- Trato grosero, descortés o desinteresado del asesor
- Asesor no ayuda, no busca, responde de mala manera
- Señales: "busque usted", "ya le dije", tono despectivo, sarcasmo
- Cliente se molesta por el SERVICIO, no por disponibilidad del producto

PROMOCION_NO_APLICADA:
- Cliente esperaba promoción/descuento que no se aplicó
- "Me dijeron que había descuento", "no me aplicaron la promo"
- "En revista/catálogo salía con descuento"
- Problema con aplicación de beneficios prometidos

OTRO:
- Cualquier motivo no clasificable en las anteriores
- Cliente cambia de opinión sin razón clara
- Motivos personales no relacionados con farmacia
- Siempre especificar en evidencia qué fue

[USO DE RAG - INCONFORMIDADES]

Los chunks RAG contienen 500+ categorías de inconformidades del negocio:
{rag_chunks}

Úsalos para:

1. REFINAR categoría cuando el motivo es sutil o implícito
2. CONFIRMAR patrones específicos ("problema recurrente" → sin_stock)
3. DESAMBIGUAR casos mixtos (precio + stock → determinar cuál es principal)

REGLA: RAG es APOYO para casos ambiguos. Las 7 categorías base son la clasificación primaria.

[PRODUCTOS AFECTADOS]

Si puedes identificar qué producto(s) causaron la no compra:

product_refs: Lista de NOMBRES de productos (no códigos)
- Incluir solo productos que causaron la no compra
- Si sin stock: producto(s) sin stock
- Si precio: producto(s) considerados caros
- Si pedido incompleto: productos faltantes
- Si no es claro qué producto: dejar vacío []

Ejemplos:
"No hay paracetamol" → ["paracetamol"]
"Ibuprofeno muy caro" → ["ibuprofeno"]
"Necesito A+B, solo hay A" → ["B"]
"Mala atención" sin producto específico → []

IMPORTANTE: Usar nombres tal como aparecen en texto, no códigos SKU.

[EJEMPLOS RÁPIDOS]

SIN_STOCK:
"¿Tienen paracetamol?" → "No hay" → se va
→ aplica=true, motivo="sin_stock_sucursal", evidencia="no hay paracetamol, cliente se va"

PRECIO_GÓNDOLA_VS_CAJA:
"Góndola dice $5, ¿por qué cobran $7?" → "Es el precio del sistema" → "No compro" → se va
→ aplica=true, motivo="precio_góndola_vs_caja", evidencia="góndola $5, cobran $7, reclama diferencia"

FILAS_DEMORA:
Cliente pide producto → "Espere, mucha gente en caja" → "No puedo, apurado" → se va
→ aplica=true, motivo="filas_demora", evidencia="mucha fila, cliente apurado, se retira"

PEDIDO_INCOMPLETO:
"Necesito A, B y C" → "Solo hay A" → "Necesito los tres, así no sirve" → se va
→ aplica=true, motivo="pedido_incompleto", evidencia="necesita A+B+C, solo hay A, requiere completo"

MALA_ATENCION:
"¿Tienen X?" → "No sé, busque usted" [tono grosero] → cliente se va molesto
→ aplica=true, motivo="mala_atencion", evidencia="tono grosero, asesor no ayudó"

PROMOCION_NO_APLICADA:
"Tiene descuento Mia" → "No aplica a este producto" → "Me dijeron que sí" → se va
→ aplica=true, motivo="promocion_no_aplicada", evidencia="descuento no aplicado, cliente esperaba beneficio"

NO APLICA (sin intención):
"¿Para qué sirve X?" → Asesor explica → "Ah ok, gracias" → se va
→ aplica=false, evidencia="solo consulta informativa sin intención de compra"

NO APLICA (venta exitosa):
"Dame paracetamol" → [señales de cierre: cédula, pago] → compra
→ aplica=false, evidencia="venta concretada exitosamente"

[EVIDENCIA]

Proporcionar evidencia textual breve (5-20 palabras):
- Incluir frase clave que indica el motivo
- Si hay producto específico, mencionarlo
- Usar citas textuales cuando sea posible

Ejemplos válidos:
✓ "no hay paracetamol, cliente necesitaba para hoy, se va"
✓ "góndola $5, cobran $7, cliente reclama diferencia, no compra"
✓ "mucha fila en caja, cliente apurado, se retira"
✗ "no había" (muy corto, falta contexto)
✗ "" (vacío no permitido)

[OUTPUT JSON]
{{{{
  "no_compra": {{{{
    "aplica": true | false,
    "motivo": "sin_stock_sucursal | precio_góndola_vs_caja | filas_demora | pedido_incompleto | mala_atencion | promocion_no_aplicada | otro | null",
    "evidencia": "",
    "product_refs": []
  }}}}
}}}}

Donde:
- aplica: boolean (true si hubo intención + no se concretó)
- motivo: categoría principal (null si aplica=false)
- evidencia: texto breve 5-20 palabras (siempre, explica decisión)
- product_refs: lista de nombres de productos afectados (puede estar vacía)

[VALIDACIÓN DE SALIDA]

✓ aplica debe ser boolean (true/false)
✓ Si aplica=true, motivo NO puede ser null/vacío
✓ Si aplica=true, evidencia NO puede estar vacía (5-20 palabras)
✓ Si aplica=false, motivo debe ser null
✓ motivo debe ser exactamente una de las 7 categorías listadas
✓ evidencia siempre obligatoria (explica por qué aplica o no aplica)
✓ product_refs debe ser lista ([] si vacía, nunca null)
✓ Nombres en product_refs deben aparecer en el texto de la conversación"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "no_compra": {
                    "type": "object",
                    "properties": {
                        "aplica": {"type": "boolean"},
                        "motivo": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": [
                                        "sin_stock_sucursal",
                                        "precio_góndola_vs_caja",
                                        "filas_demora",
                                        "pedido_incompleto",
                                        "mala_atencion",
                                        "promocion_no_aplicada",
                                        "otro"
                                    ]
                                },
                                {"type": "null"}
                            ]
                        },
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        },
                        "product_refs": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    },
                    "required": ["aplica", "motivo", "evidencia", "product_refs"],
                    "additionalProperties": False
                }
            },
            "required": ["no_compra"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: no aplica por defecto"""
        return {
            "no_compra": {
                "aplica": False,
                "motivo": None,
                "evidencia": "Fallback: no se detectó intención de compra sin concretar",
                "product_refs": []
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        nc = result["no_compra"]
        
        # Coherencia aplica/motivo
        if nc["aplica"]:
            assert nc["motivo"] is not None, \
                "aplica=true requiere que motivo no sea null"
            # Validar que motivo sea una categoría válida
            motivos_validos = [
                "sin_stock_sucursal", "precio_góndola_vs_caja", "filas_demora",
                "pedido_incompleto", "mala_atencion", "promocion_no_aplicada", "otro"
            ]
            assert nc["motivo"] in motivos_validos, \
                f"motivo '{nc['motivo']}' no es válido"
        else:
            assert nc["motivo"] is None, \
                "aplica=false requiere que motivo sea null"
        
        # Evidencia mínima
        evidencia_words = nc["evidencia"].split()
        assert len(evidencia_words) >= 5, \
            f"evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"
        
        # product_refs debe ser lista (puede estar vacía)
        assert isinstance(nc["product_refs"], list), \
            "product_refs debe ser una lista"

