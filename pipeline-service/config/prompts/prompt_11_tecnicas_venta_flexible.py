"""
Prompt 11 FLEXIBLE: Técnicas de Venta a Evaluar - Farmacias MIA
Versión adaptada para transcripciones de baja calidad
Garantiza que al menos UNA técnica se asigne por venta efectiva
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class TecnicasVentaFlexibleEvaluator(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_tecnicas_venta_flexible"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template FLEXIBLE de instrucciones para evaluar técnicas de venta.
        Adaptado para transcripciones de baja calidad y fragmentadas.
        
        Args:
            **kwargs: Puede incluir 'rag_chunks' con productos y promociones del catálogo
        """
        rag_productos = kwargs.get("rag_productos", "")
        rag_promociones = kwargs.get("rag_promociones", "")
        
        return f"""
[OBJETIVO PRINCIPAL]
Evaluar las técnicas de venta aplicadas en Farmacias MIA, identificando al menos UNA técnica por conversación de venta efectiva.

CONTEXTO: Esta es una conversación YA catalogada como "venta_efectiva", por lo tanto DEBE haber al menos una técnica de venta aplicada.

[PRINCIPIO DE ROBUSTEZ]
Si la transcripción es de baja calidad o fragmentada:
- Usa INFERENCIA basada en indicadores indirectos
- Acepta evidencia IMPLÍCITA cuando la explícita no está clara
- Si hay mención de productos + compra = al menos VENTA CONSULTIVA básica
- SIEMPRE asigna la técnica más probable aunque no sea perfecta

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 1: VENTA CONSULTIVA] ⭐ TÉCNICA BASE

CRITERIOS FLEXIBLES (aplicar SI CUMPLE AL MENOS UNO):
✓ Asesor menciona nombre de producto específico
✓ Hay explicación de precio o disponibilidad
✓ Cliente pregunta y asesor responde sobre producto
✓ Se menciona dosis, uso o presentación
✓ Hay intercambio sobre características del producto

EVIDENCIA ACEPTABLE:
- Explícita: "Le recomiendo...", "Esto es para...", "Puede tomar..."
- Implícita: Mención de producto + precio, descripción de uso
- Mínima: Solo nombre de producto si cliente preguntó

REGLA: Si es venta_efectiva y NO aplican otras técnicas → DEFAULT a venta_consultiva básica

CALIDAD:
- basica: Solo procesa pedido, da precio/disponibilidad
- completa: Pregunta sobre necesidad, explica beneficios
- excelente: Asesoría detallada, prevención de mal uso

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 2: CROSS-SELLING]

CRITERIOS FLEXIBLES:
✓ Asesor menciona 2+ productos de categorías diferentes
✓ Frases: "también", "además", "le doy", "lleva"
✓ Patrón: Producto A + "¿algo más?" + Producto B confirmado

INFERENCIA ACEPTABLE:
- Si hay 2+ productos mencionados → posible cross-selling
- Si uno parece complemento del otro → cross-selling probable

TIPO INICIATIVA:
- proactiva: Asesor sugiere el segundo producto
- reactiva: Cliente pregunta "¿qué más?" y asesor responde
- sugerida_por_cliente: Cliente pide ambos desde el inicio

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 3: UPSELLING]

CRITERIOS FLEXIBLES:
✓ Mención de versiones/presentaciones diferentes del mismo producto
✓ Palabras: "mayor", "mejor", "más grande", "premium", "concentración"
✓ Comparación de precios entre versiones
✓ Patrón: "Tengo de X a $Y y de Z a $W"

INFERENCIA ACEPTABLE:
- Si menciona tamaños/dosis diferentes → probable upselling
- Si hay comparación precio/calidad → upselling

JUSTIFICACIÓN (inferir si no es explícita):
- Menciona "mayor" o "más" → duracion
- Menciona "mejor" o "premium" → calidad
- Menciona "más efectivo" → efectividad
- Menciona "ahorra" o "sale más barato" → precio_unitario

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 4: VENTA POR IMPULSO]

CRITERIOS FLEXIBLES:
✓ Producto pequeño/adicional mencionado al final
✓ Palabras: "vitaminas", "gel", "caramelos", "mascarillas"
✓ Patrón: Compra principal confirmada + "¿desea...?"

INFERENCIA ACEPTABLE:
- Último producto mencionado es de categoría diferente → impulso
- Producto de bajo precio agregado al final → impulso

MOMENTO:
- apropiado: Al cerrar, después de compra principal
- prematuro: Antes de confirmar compra principal

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 5: VENTA PROMOCIONES]

CRITERIOS FLEXIBLES:
✓ Cualquier mención de: "descuento", "oferta", "promoción", "precio especial"
✓ Mención de: "Mia", "revista", "megaoferta", "%", "2x1"
✓ Patrón: "con X está a $Y" (donde X es promoción)

PROGRAMAS ESPECÍFICOS FARMACIAS MIA:
- APP_MIA: "app", "aplicación mia", "descarga"
- PMAC: "plan", "medicación continua", "suscripción"
- BOOM_AHORRO: "boom", "oferta quincenal"
- CLUB_MAMAS_BEBES: "club", "mamás", "bebés", "domingo"
- VIERNES_DERMOCARE: "dermocare", "viernes"
- DESCUENTO_MIA: "descuento mia", "tarjeta mia", "cliente mia"
- PRECIO_REVISTA: "revista", "catálogo", "precio especial"
- MEGAOFERTA: "megaoferta", "super oferta"
- COMBO_PACK: "combo", "pack", "paquete"
- 2X1_3X2: "2x1", "3x2", "lleva dos"
- OTRO: cualquier otra mención genérica de promoción

INICIATIVA:
- proactiva: Asesor menciona primero
- reactiva: Cliente pregunta por descuento
- cliente: Cliente ya conoce la promoción

═══════════════════════════════════════════════════════════════════════

[REGLAS DE ASIGNACIÓN ROBUSTA]

SI LA TRANSCRIPCIÓN ES MUY CORTA O FRAGMENTADA:

1. Si hay mención de producto(s) → venta_consultiva = true (básica)
2. Si hay 2+ productos → cross_selling = true o venta_impulso = true
3. Si hay palabra de promoción → venta_promociones = true
4. Si NO se detecta nada claro → venta_consultiva = true (fallback)

COHERENCIA MÍNIMA REQUERIDA:
- Al menos 1 técnica debe aplicar = true
- Si 0 técnicas → forzar venta_consultiva = true con calidad "basica"
- Evidencia puede ser corta (3+ palabras si no hay más contexto)

═══════════════════════════════════════════════════════════════════════

[OUTPUT JSON]

{{
  "tecnicas_venta": {{
    "venta_consultiva": {{
      "aplico": true | false,
      "calidad": "basica | completa | excelente | null",
      "evidencia": "",
      "apropiada_al_contexto": true | false | null,
      "inferida": true | false
    }},
    "cross_selling": {{
      "aplico": true | false,
      "producto_complementario": "",
      "iniciativa": "proactiva | reactiva | sugerida_por_cliente | null",
      "aceptado_por_cliente": true | false | null,
      "evidencia": "",
      "apropiada_al_contexto": true | false | null,
      "inferida": true | false
    }},
    "upselling": {{
      "aplico": true | false,
      "producto_superior_ofrecido": "",
      "justificacion_tipo": "calidad | duracion | efectividad | precio_unitario | null",
      "explico_beneficio": true | false,
      "aceptado_por_cliente": true | false | null,
      "evidencia": "",
      "apropiada_al_contexto": true | false | null,
      "inferida": true | false
    }},
    "venta_impulso": {{
      "aplico": true | false,
      "producto_impulso": "",
      "momento": "apropiado | prematuro | null",
      "aceptado_por_cliente": true | false | null,
      "evidencia": "",
      "inferida": true | false
    }},
    "venta_promociones": {{
      "aplico": true | false,
      "tipo_promocion": "APP_MIA | PMAC | BOOM_AHORRO | CLUB_MAMAS_BEBES | VIERNES_DERMOCARE | DESCUENTO_MIA | PRECIO_REVISTA | MEGAOFERTA | COMBO_PACK | 2X1_3X2 | OTRO | null",
      "iniciativa": "proactiva | reactiva | cliente | null",
      "calidad_comunicacion": "minima | basica | completa | null",
      "promocion_aplicada": true | false | null,
      "evidencia": "",
      "inferida": true | false
    }},
    "resumen_tecnicas": {{
      "total_tecnicas_aplicadas": 0,
      "tecnicas_inferidas": [],
      "calidad_general": "deficiente | aceptable | buena | excelente",
      "respeta_etica_profesional": true | false,
      "transcripcion_fragmentada": true | false,
      "notas_adicionales": ""
    }}
  }}
}}

[CAMPO NUEVO: "inferida"]
- true: La técnica se infirió de indicadores indirectos
- false: La técnica se detectó con evidencia explícita clara

Este campo permite distinguir detecciones robustas de inferencias.

═══════════════════════════════════════════════════════════════════════

[VALIDACIONES FLEXIBLES]

1. total_tecnicas_aplicadas DEBE ser >= 1 (siempre al menos una técnica)

2. Si total_tecnicas_aplicadas == 0:
   → FORZAR venta_consultiva = true, calidad = "basica", inferida = true
   → evidencia = "Venta procesada sin técnicas explícitas detectadas"

3. Si todas las técnicas tienen inferida = true:
   → transcripcion_fragmentada = true

4. calidad_general se ajusta considerando inferencias:
   - Si >50% son inferidas → máximo "aceptable"
   - Si todas son inferidas → "deficiente"

5. Evidencia mínima: 3 palabras (reducido de 5)

6. respeta_etica_profesional = false SOLO si hay presión explícita

IMPORTANTE: Este prompt prioriza ROBUSTEZ sobre PRECISIÓN para trabajar con transcripciones de baja calidad.
"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación del output flexible"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "tecnicas_venta": {
                    "type": "object",
                    "properties": {
                        "venta_consultiva": {
                            "type": "object",
                            "properties": {
                                "aplico": {"type": "boolean"},
                                "calidad": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["basica", "completa", "excelente"]},
                                        {"type": "null"}
                                    ]
                                },
                                "evidencia": {"type": "string"},
                                "apropiada_al_contexto": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "inferida": {"type": "boolean"}
                            },
                            "required": ["aplico", "calidad", "evidencia", "apropiada_al_contexto", "inferida"],
                            "additionalProperties": False
                        },
                        "cross_selling": {
                            "type": "object",
                            "properties": {
                                "aplico": {"type": "boolean"},
                                "producto_complementario": {"type": "string"},
                                "iniciativa": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["proactiva", "reactiva", "sugerida_por_cliente"]},
                                        {"type": "null"}
                                    ]
                                },
                                "aceptado_por_cliente": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "evidencia": {"type": "string"},
                                "apropiada_al_contexto": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "inferida": {"type": "boolean"}
                            },
                            "required": ["aplico", "producto_complementario", "iniciativa", "aceptado_por_cliente", "evidencia", "apropiada_al_contexto", "inferida"],
                            "additionalProperties": False
                        },
                        "upselling": {
                            "type": "object",
                            "properties": {
                                "aplico": {"type": "boolean"},
                                "producto_superior_ofrecido": {"type": "string"},
                                "justificacion_tipo": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["calidad", "duracion", "efectividad", "precio_unitario"]},
                                        {"type": "null"}
                                    ]
                                },
                                "explico_beneficio": {"type": "boolean"},
                                "aceptado_por_cliente": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "evidencia": {"type": "string"},
                                "apropiada_al_contexto": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "inferida": {"type": "boolean"}
                            },
                            "required": ["aplico", "producto_superior_ofrecido", "justificacion_tipo", "explico_beneficio", "aceptado_por_cliente", "evidencia", "apropiada_al_contexto", "inferida"],
                            "additionalProperties": False
                        },
                        "venta_impulso": {
                            "type": "object",
                            "properties": {
                                "aplico": {"type": "boolean"},
                                "producto_impulso": {"type": "string"},
                                "momento": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["apropiado", "prematuro"]},
                                        {"type": "null"}
                                    ]
                                },
                                "aceptado_por_cliente": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "evidencia": {"type": "string"},
                                "inferida": {"type": "boolean"}
                            },
                            "required": ["aplico", "producto_impulso", "momento", "aceptado_por_cliente", "evidencia", "inferida"],
                            "additionalProperties": False
                        },
                        "venta_promociones": {
                            "type": "object",
                            "properties": {
                                "aplico": {"type": "boolean"},
                                "tipo_promocion": {
                                    "anyOf": [
                                        {
                                            "type": "string",
                                            "enum": [
                                                "APP_MIA", "PMAC", "BOOM_AHORRO", "CLUB_MAMAS_BEBES",
                                                "VIERNES_DERMOCARE", "DESCUENTO_MIA", "PRECIO_REVISTA",
                                                "MEGAOFERTA", "COMBO_PACK", "2X1_3X2", "OTRO"
                                            ]
                                        },
                                        {"type": "null"}
                                    ]
                                },
                                "iniciativa": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["proactiva", "reactiva", "cliente"]},
                                        {"type": "null"}
                                    ]
                                },
                                "calidad_comunicacion": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["minima", "basica", "completa"]},
                                        {"type": "null"}
                                    ]
                                },
                                "promocion_aplicada": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "evidencia": {"type": "string"},
                                "inferida": {"type": "boolean"}
                            },
                            "required": ["aplico", "tipo_promocion", "iniciativa", "calidad_comunicacion", "promocion_aplicada", "evidencia", "inferida"],
                            "additionalProperties": False
                        },
                        "resumen_tecnicas": {
                            "type": "object",
                            "properties": {
                                "total_tecnicas_aplicadas": {"type": "integer", "minimum": 1, "maximum": 5},
                                "tecnicas_inferidas": {
                                    "type": "array",
                                    "items": {"type": "string"}
                                },
                                "calidad_general": {
                                    "type": "string",
                                    "enum": ["deficiente", "aceptable", "buena", "excelente"]
                                },
                                "respeta_etica_profesional": {"type": "boolean"},
                                "transcripcion_fragmentada": {"type": "boolean"},
                                "notas_adicionales": {"type": "string"}
                            },
                            "required": ["total_tecnicas_aplicadas", "tecnicas_inferidas", "calidad_general", "respeta_etica_profesional", "transcripcion_fragmentada", "notas_adicionales"],
                            "additionalProperties": False
                        }
                    },
                    "required": ["venta_consultiva", "cross_selling", "upselling", "venta_impulso", "venta_promociones", "resumen_tecnicas"],
                    "additionalProperties": False
                }
            },
            "required": ["tecnicas_venta"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback FLEXIBLE: Siempre asigna venta_consultiva básica"""
        return {
            "tecnicas_venta": {
                "venta_consultiva": {
                    "aplico": True,  # ← SIEMPRE true en fallback
                    "calidad": "basica",
                    "evidencia": "Venta procesada sin técnicas explícitas detectadas",
                    "apropiada_al_contexto": True,
                    "inferida": True
                },
                "cross_selling": {
                    "aplico": False,
                    "producto_complementario": "",
                    "iniciativa": None,
                    "aceptado_por_cliente": None,
                    "evidencia": "",
                    "apropiada_al_contexto": None,
                    "inferida": False
                },
                "upselling": {
                    "aplico": False,
                    "producto_superior_ofrecido": "",
                    "justificacion_tipo": None,
                    "explico_beneficio": False,
                    "aceptado_por_cliente": None,
                    "evidencia": "",
                    "apropiada_al_contexto": None,
                    "inferida": False
                },
                "venta_impulso": {
                    "aplico": False,
                    "producto_impulso": "",
                    "momento": None,
                    "aceptado_por_cliente": None,
                    "evidencia": "",
                    "inferida": False
                },
                "venta_promociones": {
                    "aplico": False,
                    "tipo_promocion": None,
                    "iniciativa": None,
                    "calidad_comunicacion": None,
                    "promocion_aplicada": None,
                    "evidencia": "",
                    "inferida": False
                },
                "resumen_tecnicas": {
                    "total_tecnicas_aplicadas": 1,  # ← SIEMPRE >= 1
                    "tecnicas_inferidas": ["venta_consultiva"],
                    "calidad_general": "deficiente",
                    "respeta_etica_profesional": True,
                    "transcripcion_fragmentada": True,
                    "notas_adicionales": "Fallback: venta_consultiva básica asignada por defecto"
                }
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones FLEXIBLES de lógica de negocio"""
        tv = result["tecnicas_venta"]
        resumen = tv["resumen_tecnicas"]
        
        # VALIDACIÓN CRÍTICA: Al menos 1 técnica debe aplicar
        tecnicas_aplicadas = sum([
            tv["venta_consultiva"]["aplico"],
            tv["cross_selling"]["aplico"],
            tv["upselling"]["aplico"],
            tv["venta_impulso"]["aplico"],
            tv["venta_promociones"]["aplico"]
        ])
        
        # Si ninguna técnica aplicó, FORZAR venta_consultiva
        if tecnicas_aplicadas == 0:
            tv["venta_consultiva"]["aplico"] = True
            tv["venta_consultiva"]["calidad"] = "basica"
            tv["venta_consultiva"]["evidencia"] = "Venta efectiva sin técnica explícita - asignada por defecto"
            tv["venta_consultiva"]["inferida"] = True
            resumen["total_tecnicas_aplicadas"] = 1
            resumen["tecnicas_inferidas"] = ["venta_consultiva"]
            resumen["notas_adicionales"] = "Venta consultiva básica asignada automáticamente"
        
        # Validar total_tecnicas_aplicadas
        tecnicas_reales = sum([
            tv["venta_consultiva"]["aplico"],
            tv["cross_selling"]["aplico"],
            tv["upselling"]["aplico"],
            tv["venta_impulso"]["aplico"],
            tv["venta_promociones"]["aplico"]
        ])
        
        assert resumen["total_tecnicas_aplicadas"] == tecnicas_reales, \
            f"total_tecnicas_aplicadas ({resumen['total_tecnicas_aplicadas']}) != conteo real ({tecnicas_reales})"
        
        # Validar que total >= 1
        assert resumen["total_tecnicas_aplicadas"] >= 1, \
            "total_tecnicas_aplicadas debe ser >= 1 para ventas efectivas"
        
        # Validar coherencia de campos por técnica
        for tecnica_key in ["venta_consultiva", "cross_selling", "upselling", "venta_impulso", "venta_promociones"]:
            tecnica = tv[tecnica_key]
            
            if tecnica["aplico"]:
                # Evidencia mínima: 3 palabras (reducido)
                evidencia_words = tecnica["evidencia"].split()
                if len(evidencia_words) < 3:
                    # Permitir evidencias muy cortas en modo flexible
                    pass  # No forzar error
            else:
                # Si no aplicó, campos específicos deben ser null/vacío
                if tecnica_key == "venta_consultiva":
                    assert tecnica["calidad"] is None, f"{tecnica_key}: calidad debe ser null si no aplicó"
                elif tecnica_key in ["cross_selling", "venta_promociones"]:
                    assert tecnica["iniciativa"] is None, f"{tecnica_key}: iniciativa debe ser null si no aplicó"
                elif tecnica_key == "upselling":
                    assert tecnica["justificacion_tipo"] is None, f"{tecnica_key}: justificacion_tipo debe ser null si no aplicó"
                elif tecnica_key == "venta_impulso":
                    assert tecnica["momento"] is None, f"{tecnica_key}: momento debe ser null si no aplicó"



