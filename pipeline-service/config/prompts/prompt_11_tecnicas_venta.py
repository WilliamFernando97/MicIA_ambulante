"""
Prompt 11: Técnicas de Venta a Evaluar - Farmacias MIA
Evalúa las 5 técnicas de venta principales según el protocolo de Farmacias MIA
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class TecnicasVentaEvaluator(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_tecnicas_venta"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones para evaluar técnicas de venta.
        
        Args:
            **kwargs: Puede incluir 'rag_chunks' con productos y promociones del catálogo
        """
        # Obtener chunks RAG de productos y promociones
        rag_productos = kwargs.get("rag_productos", "[Sin chunks RAG de productos disponibles]")
        rag_promociones = kwargs.get("rag_promociones", "[Sin chunks RAG de promociones disponibles]")
        
        return f"""
[OBJETIVO PRINCIPAL]
Evaluar las técnicas de venta aplicadas por el asesor durante la atención en Farmacias MIA, identificando cuáles se utilizaron, con qué calidad, y si fueron apropiadas al contexto del cliente.

[CONTEXTO - TÉCNICAS DE VENTA FARMACIAS MIA]
Según el protocolo de Farmacias MIA, existen 5 técnicas de venta fundamentales que deben evaluarse:

1. VENTA CONSULTIVA
2. CROSS-SELLING (Venta Complementaria)
3. UPSELLING (Venta Incremental)
4. VENTA POR IMPULSO
5. VENTA MEDIANTE PROMOCIONES

PRINCIPIO ÉTICO: Todas las técnicas deben aplicarse priorizando la necesidad REAL del cliente sobre el interés comercial inmediato, sin presionar la venta.

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 1: VENTA CONSULTIVA]

DEFINICIÓN:
Asesorar al cliente de forma personalizada, explicando beneficios y alternativas SIN imponer la compra. Prioriza la necesidad real del cliente sobre el interés comercial.

INDICADORES DE APLICACIÓN:
✓ Asesor pregunta sobre síntomas, uso previo, o necesidades específicas
✓ Explica beneficios del producto sin imponer
✓ Ofrece alternativas cuando corresponde
✓ Responde preguntas con información profesional
✓ Considera contraindicaciones o situaciones especiales

NO CUENTA COMO CONSULTIVA:
✗ Solo procesar pedido sin asesoría
✗ Dar precio sin explicar beneficios
✗ Imponer producto sin opciones

CALIDAD DE APLICACIÓN:
- BASICA: Responde preguntas simples, da información mínima
- COMPLETA: Pregunta proactivamente, explica beneficios detalladamente, considera contexto del cliente
- EXCELENTE: Además de lo anterior, educa al cliente, previene mal uso, sugiere seguimiento

EVALUACIÓN:
{{
  "aplico": true | false,
  "calidad": "basica | completa | excelente | null",
  "evidencia": "frase textual del asesor (5-20 palabras)",
  "apropiada_al_contexto": true | false | null
}}

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 2: CROSS-SELLING - Venta Complementaria]

DEFINICIÓN:
Sugerir productos RELACIONADOS o COMPLEMENTARIOS al artículo principal. El producto sugerido debe ser de CATEGORÍA DIFERENTE y usarse JUNTO al principal.

EJEMPLOS VÁLIDOS (del protocolo MIA):
✓ Crema hidratante + tratamiento dermatológico
✓ Pañitos húmedos + pañales
✓ Protector solar + crema facial
✓ Vitamina C + protector hepático
✓ Analgésico + protector gástrico

EJEMPLOS NO VÁLIDOS:
✗ Ofrecer SUSTITUTO del mismo producto (es reemplazo, no complemento)
✗ Ofrecer versión más cara del MISMO producto (eso es UPSELLING)
✗ Cliente ya pidió ambos productos (no es sugerencia del asesor)

CRITERIOS DE VALIDACIÓN CON RAG:
{rag_productos}

TIPO DE INICIATIVA:
- proactiva: Asesor sugiere SIN que cliente pregunte
- reactiva: Cliente pregunta "¿qué más necesito?" y asesor responde
- sugerida_por_cliente: Cliente menciona primero, asesor solo confirma

VALOR AGREGADO:
- mejora_efectividad: El complemento mejora resultado del principal
- previene_efectos: Previene efectos secundarios
- completa_tratamiento: Completa un tratamiento integral
- conveniencia: Facilita uso o aplicación

EVALUACIÓN:
{{
  "aplico": true | false,
  "producto_complementario": "nombre del producto sugerido",
  "iniciativa": "proactiva | reactiva | sugerida_por_cliente | null",
  "valor_agregado": "mejora_efectividad | previene_efectos | completa_tratamiento | conveniencia | null",
  "aceptado_por_cliente": true | false | null,
  "evidencia": "frase textual (5-20 palabras)",
  "apropiada_al_contexto": true | false | null
}}

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 3: UPSELLING - Venta Incremental]

DEFINICIÓN:
Ofrecer al cliente una versión SUPERIOR o de MAYOR BENEFICIO del MISMO producto que busca, explicando ventajas en términos de calidad, duración o efectividad.

EJEMPLOS VÁLIDOS:
✓ Ibuprofeno genérico → Ibuprofeno marca reconocida (mejor absorción)
✓ Vitamina C 500mg → Vitamina C 1000mg (mayor concentración)
✓ Crema hidratante básica → Crema hidratante con activos adicionales
✓ Presentación 30 tabletas → Presentación 60 tabletas (mejor precio por unidad)

CARACTERÍSTICAS DE UPSELLING ÉTICO:
✓ Explica BENEFICIO tangible de la versión superior
✓ Justifica diferencia de precio con ventajas concretas
✓ Considera capacidad/necesidad del cliente
✓ No solo empuja producto más caro

CRITERIOS DE JUSTIFICACIÓN:
- calidad: Mejor formulación, marca reconocida, mejores ingredientes
- duracion: Mayor concentración, presentación que dura más
- efectividad: Mejor absorción, resultados más rápidos, mayor eficacia

NO CUENTA COMO UPSELLING:
✗ Solo mencionar que hay versión más cara sin explicar beneficio
✗ Presionar al cliente a comprar más caro
✗ Ofrecer producto de OTRA categoría (eso es cross-selling)

EVALUACIÓN:
{{
  "aplico": true | false,
  "producto_superior_ofrecido": "nombre del producto",
  "justificacion_tipo": "calidad | duracion | efectividad | precio_unitario | null",
  "explico_beneficio": true | false,
  "aceptado_por_cliente": true | false | null,
  "evidencia": "frase textual (5-20 palabras)",
  "apropiada_al_contexto": true | false | null
}}

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 4: VENTA POR IMPULSO]

DEFINICIÓN:
Captar la atención del cliente con productos estratégicos, especialmente productos de conveniencia, temporada o alta rotación.

PRODUCTOS TÍPICOS DE IMPULSO (según protocolo MIA):
- Vitaminas y suplementos
- Caramelos sin azúcar
- Geles desinfectantes
- Mascarillas
- Productos de temporada
- Snacks saludables
- Artículos de higiene personal pequeños

INDICADORES DE APLICACIÓN:
✓ Asesor menciona producto adicional de conveniencia
✓ Sugiere producto de temporada relevante
✓ Ofrece producto pequeño/económico al cerrar venta
✓ Menciona producto en promoción en punto de venta

MOMENTO APROPIADO:
- Al finalizar la compra principal
- Cuando hay promoción visible
- Producto de temporada relevante (ej: protector solar en verano)

NO CUENTA COMO IMPULSO:
✗ Cliente pregunta específicamente por el producto
✗ Producto es parte del tratamiento principal
✗ Es complemento directo (eso es cross-selling)

EVALUACIÓN:
{{
  "aplico": true | false,
  "producto_impulso": "nombre del producto",
  "momento": "apropiado | prematuro | null",
  "aceptado_por_cliente": true | false | null,
  "evidencia": "frase textual (5-20 palabras)"
}}

═══════════════════════════════════════════════════════════════════════

[TÉCNICA 5: VENTA MEDIANTE PROMOCIONES]

DEFINICIÓN:
Aprovechar campañas promocionales para estimular la decisión de compra, resaltando beneficios como descuentos, combos, puntos o programas especiales.

PROGRAMAS ESPECÍFICOS FARMACIAS MIA:
1. APP MIA: Descargar y usar la aplicación móvil
2. PMAC (Plan de Medicación Continua): Programa de adherencia
3. BOOM DEL AHORRO:
   - Quincena: días 15, 16, 17
   - Fin de mes: 2 últimos días del mes + 2 primeros del siguiente
4. CLUB MAMÁS Y BEBÉS: Todos los domingos
5. VIERNES DE DERMOCARE: Todos los viernes
6. DESCUENTO MIA: Tarjeta de cliente frecuente
7. PRECIO REVISTA: Productos en catálogo
8. MEGAOFERTAS: Ofertas especiales temporales
9. COMBOS Y PACKS: Productos agrupados
10. 2X1 / 3X2: Promociones múltiples

CATÁLOGO DE PROMOCIONES VIGENTES:
{rag_promociones}

INDICADORES DE BUENA PRÁCTICA:
✓ Comunica promoción de forma CLARA
✓ Resalta el BENEFICIO o AHORRO específico
✓ NO presiona la venta
✓ Valida vigencia de la promoción
✓ Explica requisitos (si aplica)

CALIDAD DE COMUNICACIÓN:
- MINIMA: Solo menciona que hay promoción ("está en oferta")
- BASICA: Menciona tipo y precio/descuento ("con Mia $5")
- COMPLETA: Explica tipo, beneficio numérico y ahorro ("antes $10, ahora $7, ahorra $3")

INICIATIVA:
- proactiva: Asesor menciona sin que cliente pregunte
- reactiva: Cliente pregunta y asesor confirma
- cliente: Cliente ya conoce la promoción

EVALUACIÓN:
{{
  "aplico": true | false,
  "tipo_promocion": "APP_MIA | PMAC | BOOM_AHORRO | CLUB_MAMAS_BEBES | VIERNES_DERMOCARE | DESCUENTO_MIA | PRECIO_REVISTA | MEGAOFERTA | COMBO_PACK | 2X1_3X2 | OTRO | null",
  "iniciativa": "proactiva | reactiva | cliente | null",
  "calidad_comunicacion": "minima | basica | completa | null",
  "promocion_aplicada": true | false | null,
  "existe_en_catalogo": true | false,
  "evidencia": "frase textual (5-20 palabras)"
}}

═══════════════════════════════════════════════════════════════════════

[OUTPUT JSON FINAL]

{{
  "tecnicas_venta": {{
    "venta_consultiva": {{
      "aplico": true | false,
      "calidad": "basica | completa | excelente | null",
      "evidencia": "",
      "apropiada_al_contexto": true | false | null
    }},
    "cross_selling": {{
      "aplico": true | false,
      "producto_complementario": "",
      "iniciativa": "proactiva | reactiva | sugerida_por_cliente | null",
      "valor_agregado": "mejora_efectividad | previene_efectos | completa_tratamiento | conveniencia | null",
      "aceptado_por_cliente": true | false | null,
      "evidencia": "",
      "apropiada_al_contexto": true | false | null
    }},
    "upselling": {{
      "aplico": true | false,
      "producto_superior_ofrecido": "",
      "justificacion_tipo": "calidad | duracion | efectividad | precio_unitario | null",
      "explico_beneficio": true | false,
      "aceptado_por_cliente": true | false | null,
      "evidencia": "",
      "apropiada_al_contexto": true | false | null
    }},
    "venta_impulso": {{
      "aplico": true | false,
      "producto_impulso": "",
      "momento": "apropiado | prematuro | null",
      "aceptado_por_cliente": true | false | null,
      "evidencia": ""
    }},
    "venta_promociones": {{
      "aplico": true | false,
      "tipo_promocion": "APP_MIA | PMAC | BOOM_AHORRO | CLUB_MAMAS_BEBES | VIERNES_DERMOCARE | DESCUENTO_MIA | PRECIO_REVISTA | MEGAOFERTA | COMBO_PACK | 2X1_3X2 | OTRO | null",
      "iniciativa": "proactiva | reactiva | cliente | null",
      "calidad_comunicacion": "minima | basica | completa | null",
      "promocion_aplicada": true | false | null,
      "existe_en_catalogo": true | false,
      "evidencia": ""
    }},
    "resumen_tecnicas": {{
      "total_tecnicas_aplicadas": 0,
      "tecnicas_proactivas": [],
      "calidad_general": "deficiente | aceptable | buena | excelente",
      "respeta_etica_profesional": true | false,
      "notas_adicionales": ""
    }}
  }}
}}

═══════════════════════════════════════════════════════════════════════

[VALIDACIONES DE SALIDA]

REGLAS DE COHERENCIA:

1. Si [técnica].aplico = true:
   → evidencia NO puede estar vacía (mínimo 5 palabras)
   → campos específicos de esa técnica NO pueden ser null

2. Si [técnica].aplico = false:
   → evidencia debe estar vacía o explicar por qué no aplicó
   → campos específicos deben ser null o vacíos

3. total_tecnicas_aplicadas debe ser igual al conteo de técnicas con aplico=true

4. tecnicas_proactivas debe listar solo técnicas con iniciativa="proactiva" (para las que aplique)

5. respeta_etica_profesional = false si:
   - Presiona al cliente
   - No considera necesidad real
   - Solo busca vender más caro sin justificación
   - Ofrece productos inadecuados al contexto

6. calidad_general se calcula considerando:
   - deficiente: 0-1 técnicas aplicadas O mala aplicación
   - aceptable: 2 técnicas aplicadas con calidad básica
   - buena: 3-4 técnicas aplicadas, al menos una con calidad completa
   - excelente: 4-5 técnicas aplicadas, múltiples con calidad completa/excelente, todas apropiadas al contexto

IMPORTANTE: 
- NO todas las técnicas deben aplicarse en cada conversación
- Lo importante es que cuando se apliquen, sean APROPIADAS al contexto del cliente
- La ética profesional SIEMPRE debe prevalecer sobre objetivos comerciales"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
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
                                }
                            },
                            "required": ["aplico", "calidad", "evidencia", "apropiada_al_contexto"],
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
                                "valor_agregado": {
                                    "anyOf": [
                                        {"type": "string", "enum": ["mejora_efectividad", "previene_efectos", "completa_tratamiento", "conveniencia"]},
                                        {"type": "null"}
                                    ]
                                },
                                "aceptado_por_cliente": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                },
                                "evidencia": {"type": "string"},
                                "apropiada_al_contexto": {
                                    "anyOf": [{"type": "boolean"}, {"type": "null"}]
                                }
                            },
                            "required": ["aplico", "producto_complementario", "iniciativa", "valor_agregado", "aceptado_por_cliente", "evidencia", "apropiada_al_contexto"],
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
                                }
                            },
                            "required": ["aplico", "producto_superior_ofrecido", "justificacion_tipo", "explico_beneficio", "aceptado_por_cliente", "evidencia", "apropiada_al_contexto"],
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
                                "evidencia": {"type": "string"}
                            },
                            "required": ["aplico", "producto_impulso", "momento", "aceptado_por_cliente", "evidencia"],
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
                                "existe_en_catalogo": {"type": "boolean"},
                                "evidencia": {"type": "string"}
                            },
                            "required": ["aplico", "tipo_promocion", "iniciativa", "calidad_comunicacion", "promocion_aplicada", "existe_en_catalogo", "evidencia"],
                            "additionalProperties": False
                        },
                        "resumen_tecnicas": {
                            "type": "object",
                            "properties": {
                                "total_tecnicas_aplicadas": {"type": "integer", "minimum": 0, "maximum": 5},
                                "tecnicas_proactivas": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "enum": ["venta_consultiva", "cross_selling", "upselling", "venta_impulso", "venta_promociones"]
                                    }
                                },
                                "calidad_general": {
                                    "type": "string",
                                    "enum": ["deficiente", "aceptable", "buena", "excelente"]
                                },
                                "respeta_etica_profesional": {"type": "boolean"},
                                "notas_adicionales": {"type": "string"}
                            },
                            "required": ["total_tecnicas_aplicadas", "tecnicas_proactivas", "calidad_general", "respeta_etica_profesional", "notas_adicionales"],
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
        """Fallback: no se aplicaron técnicas de venta especiales"""
        return {
            "tecnicas_venta": {
                "venta_consultiva": {
                    "aplico": False,
                    "calidad": None,
                    "evidencia": "Fallback: no se detectó venta consultiva",
                    "apropiada_al_contexto": None
                },
                "cross_selling": {
                    "aplico": False,
                    "producto_complementario": "",
                    "iniciativa": None,
                    "valor_agregado": None,
                    "aceptado_por_cliente": None,
                    "evidencia": "Fallback: no se detectó cross-selling",
                    "apropiada_al_contexto": None
                },
                "upselling": {
                    "aplico": False,
                    "producto_superior_ofrecido": "",
                    "justificacion_tipo": None,
                    "explico_beneficio": False,
                    "aceptado_por_cliente": None,
                    "evidencia": "Fallback: no se detectó upselling",
                    "apropiada_al_contexto": None
                },
                "venta_impulso": {
                    "aplico": False,
                    "producto_impulso": "",
                    "momento": None,
                    "aceptado_por_cliente": None,
                    "evidencia": "Fallback: no se detectó venta por impulso"
                },
                "venta_promociones": {
                    "aplico": False,
                    "tipo_promocion": None,
                    "iniciativa": None,
                    "calidad_comunicacion": None,
                    "promocion_aplicada": None,
                    "existe_en_catalogo": False,
                    "evidencia": "Fallback: no se detectó mención de promociones"
                },
                "resumen_tecnicas": {
                    "total_tecnicas_aplicadas": 0,
                    "tecnicas_proactivas": [],
                    "calidad_general": "deficiente",
                    "respeta_etica_profesional": True,
                    "notas_adicionales": "Fallback activado por error en análisis"
                }
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        tv = result["tecnicas_venta"]
        
        # Contar técnicas aplicadas
        tecnicas_aplicadas = sum([
            tv["venta_consultiva"]["aplico"],
            tv["cross_selling"]["aplico"],
            tv["upselling"]["aplico"],
            tv["venta_impulso"]["aplico"],
            tv["venta_promociones"]["aplico"]
        ])
        
        # Validar total_tecnicas_aplicadas
        assert tv["resumen_tecnicas"]["total_tecnicas_aplicadas"] == tecnicas_aplicadas, \
            f"total_tecnicas_aplicadas ({tv['resumen_tecnicas']['total_tecnicas_aplicadas']}) debe ser igual al conteo real ({tecnicas_aplicadas})"
        
        # Validar venta_consultiva
        if tv["venta_consultiva"]["aplico"]:
            assert tv["venta_consultiva"]["calidad"] is not None, \
                "venta_consultiva.aplico=true requiere calidad no null"
            assert tv["venta_consultiva"]["evidencia"].strip(), \
                "venta_consultiva.aplico=true requiere evidencia no vacía"
        else:
            assert tv["venta_consultiva"]["calidad"] is None, \
                "venta_consultiva.aplico=false requiere calidad null"
        
        # Validar cross_selling
        if tv["cross_selling"]["aplico"]:
            assert tv["cross_selling"]["producto_complementario"].strip(), \
                "cross_selling.aplico=true requiere producto_complementario no vacío"
            assert tv["cross_selling"]["iniciativa"] is not None, \
                "cross_selling.aplico=true requiere iniciativa no null"
        else:
            assert not tv["cross_selling"]["producto_complementario"] or tv["cross_selling"]["producto_complementario"] == "", \
                "cross_selling.aplico=false requiere producto_complementario vacío"
            assert tv["cross_selling"]["iniciativa"] is None, \
                "cross_selling.aplico=false requiere iniciativa null"
        
        # Validar upselling
        if tv["upselling"]["aplico"]:
            assert tv["upselling"]["producto_superior_ofrecido"].strip(), \
                "upselling.aplico=true requiere producto_superior_ofrecido no vacío"
            assert tv["upselling"]["justificacion_tipo"] is not None, \
                "upselling.aplico=true requiere justificacion_tipo no null"
        else:
            assert not tv["upselling"]["producto_superior_ofrecido"] or tv["upselling"]["producto_superior_ofrecido"] == "", \
                "upselling.aplico=false requiere producto_superior_ofrecido vacío"
            assert tv["upselling"]["justificacion_tipo"] is None, \
                "upselling.aplico=false requiere justificacion_tipo null"
        
        # Validar venta_impulso
        if tv["venta_impulso"]["aplico"]:
            assert tv["venta_impulso"]["producto_impulso"].strip(), \
                "venta_impulso.aplico=true requiere producto_impulso no vacío"
            assert tv["venta_impulso"]["momento"] is not None, \
                "venta_impulso.aplico=true requiere momento no null"
        else:
            assert not tv["venta_impulso"]["producto_impulso"] or tv["venta_impulso"]["producto_impulso"] == "", \
                "venta_impulso.aplico=false requiere producto_impulso vacío"
        
        # Validar venta_promociones
        if tv["venta_promociones"]["aplico"]:
            assert tv["venta_promociones"]["tipo_promocion"] is not None, \
                "venta_promociones.aplico=true requiere tipo_promocion no null"
            assert tv["venta_promociones"]["iniciativa"] is not None, \
                "venta_promociones.aplico=true requiere iniciativa no null"
            assert tv["venta_promociones"]["calidad_comunicacion"] is not None, \
                "venta_promociones.aplico=true requiere calidad_comunicacion no null"
        else:
            assert tv["venta_promociones"]["tipo_promocion"] is None, \
                "venta_promociones.aplico=false requiere tipo_promocion null"
            assert tv["venta_promociones"]["iniciativa"] is None, \
                "venta_promociones.aplico=false requiere iniciativa null"
        
        # Validar evidencias mínimas para técnicas aplicadas
        for tecnica in ["venta_consultiva", "cross_selling", "upselling", "venta_impulso", "venta_promociones"]:
            if tv[tecnica]["aplico"]:
                evidencia_words = tv[tecnica]["evidencia"].split()
                assert len(evidencia_words) >= 5, \
                    f"{tecnica}.evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"



