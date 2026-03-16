import os


FARMAMIA_CONFIG = {
    "sftp_settings": {
        "host": "172.31.221.10",
        "port": 22,
        "username": os.getenv("FARMAMIA_SFTP_USERNAME", "sftpuser"),
        "password": os.getenv("FARMAMIA_SFTP_PASSWORD", "")
    },
    "locations": {
        "Gdfranq-cdlaalcidez": 1,
    },
    "whisper_config": {
        "api_url": "https://llmcore-workspace-core-whisperx.ai-dev.i.telconet.net/transcribe-diarization",
        "chunk_duration_ms": 5 * 60 * 1000  # 5 minutos
    },
    "openai_config": {
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "transcription_model": "gpt-4o-transcribe",
        "conversation_model": "gpt-4.1-2025-04-14",
        "chunk_duration_ms": 2 * 60 * 1000,
        "overlap_ms": 5000,
        "max_retries": 3,
        "temperature": 0.0,
        "conversation_temperature": 0.1
    },
    "milvus_config": {
        "uri": "http://ear-farmamia-milvus-proxy.ear-farmamia:19530",
        "user": "development",
        "password": os.getenv("FARMAMIA_MILVUS_PASSWORD", ""),
        "server": "llmvoice-ear-farmamia-milvus.ai-dev.i.telconet.net",
        "db_name": "development",
        "collections": {
            # Colecciones de Farmamia (nombres reales del servidor)
            # CORRECCIÓN: Todas usan campo 'texto_busqueda' (schema v2)
            # EMBEDDING: nomic-ai/nomic-embed-text-v1 (768 dims)
            "productos": {"name": "farmacia_sku", "embedding": "nomic-ai/nomic-embed-text-v1", "field": "texto_busqueda"},
            "insultos": {"name": "farmacia_insultos", "embedding": "nomic-ai/nomic-embed-text-v1", "field": "texto_busqueda"},  # No existe
            "insatisfaccion": {"name": "farmacia_insatisfaccion", "embedding": "nomic-ai/nomic-embed-text-v1", "field": "texto_busqueda"},
            "promociones": {"name": "farmacia_promociones", "embedding": "nomic-ai/nomic-embed-text-v1", "field": "texto_busqueda"}
        }
    },
    "llm_config": {
        "base_url": "http://gpt-oss-120b.workspace-core/v1",   # antes: ...llama31.../v1
        "api_key": None,                                       # se ignora para este endpoint
        "model": "openai/gpt-oss-120b"                         # nuevo modelo
    },
    "llm_basic_auth": {
    "enabled": True,
    "header_value": os.getenv("FARMAMIA_LLM_BASIC_AUTH", "")
    },
    "output_settings": {
        "base_path": "/home/rapids/notebooks/Audios",
        "results_path": "/home/rapids/notebooks/Results"
    },

    # ================= CONFIGURACIÓN MONGODB =================
    "mongo_config": {
        "uri": "mongodb://development:development@ear-farmamia-mongodb-headless.ear-farmamia:27017/development?authSource=development",
        "db_name": "development",
        "empresa": "farmamia",
        "login": "Gdfranq-cdlaalcidez"
    },

    # ================= CONFIGURACIÓN DEEPFILTERNET =================
    "deepfilter_config": {
        "enabled": False,
        "model_version": "DeepFilterNet3",
        "post_filter": False,
        "use_gpu": True,
        "chunk_duration_sec": 300,
        "overlap_sec": 1,
        "output_dir": "/home/rapids/notebooks/Audios_Clean",
        "skip_existing": True,
        "fallback_to_original": True,
    },

    # ================= NUEVAS CONFIGURACIONES PARA ESTANDARIZACIÓN =================
    "models_config": {
        "gpt_primary": "gpt-4.1-2025-04-14",
        "gpt_json_repair": "gpt-3.5-turbo",
        "llm_primary": "meta/llama-3.1-70b-instruct"
    },

    "transcription_cleaning": {
        "frases_a_eliminar": [
            "gracias por ver el video",
            "thanks for watching",
            "no olvides suscribirte",
            "dale like al video",
            "suscríbete al canal",
            "activa la campanita",
            "deja tu comentario",
            "síguenos en redes sociales"
        ],
        "muletillas_comunes": [
            "eh", "ehh", "ehhh",
            "mm", "mmm", "mmmm",
            "um", "umm", "ummm",
            "este", "esta", "esto",
            "bueno", "buena", "buenas",
            "ok", "okay", "okey",
            "si", "sí", "see",
            "no", "noo", "nooo",
            "entonces", "entonce",
            "o sea", "osea",
            "pues", "pos",
            "verdad", "cierto",
            "gracias", "gracia",
            "hola", "hello",
            "perfecto", "perfect",
            "claro", "clear",
            "exacto", "exactly"
        ],
        "repeticion_config": {
            "min_repeticiones": 3,
            "min_repeticiones_normales": 5,
            "max_palabras_gap": 2,
            "longitud_minima": 2
        }
    },

    "function_calling_schemas": {
        "cedula_extraction": {
            "name": "extraer_cedula",
            "description": "Extrae la cédula ecuatoriana mencionada en la conversación",
            "parameters": {
                "type": "object",
                "properties": {
                    "cedula_detectada": {"type": "boolean"},
                    "numero_cedula": {"type": ["string", "null"]},
                    "formato_original": {"type": ["string", "null"]},
                    "momento_mencion": {"type": ["string", "null"]},
                    "contexto": {"type": ["string", "null"]},
                    "confianza": {"type": "integer"}
                },
                "required": ["cedula_detectada", "numero_cedula"]
            }
        },
        "operador_extraction": {
            "name": "extraer_operador",
            "description": "Extrae el nombre del operador/agente/asesor que atiende al cliente",
            "parameters": {
                "type": "object",
                "properties": {
                    "operador_detectado": {"type": "boolean"},
                    "nombre_operador": {"type": ["string", "null"]},
                    "formato_original": {"type": ["string", "null"]},
                    "momento_mencion": {"type": ["string", "null"]},
                    "contexto": {"type": ["string", "null"]},
                    "confianza": {"type": "integer"}
                },
                "required": ["operador_detectado", "nombre_operador"]
            }
        },
        "conversation_separator": {
            "name": "segmentar_conversaciones",
            "description": "Encuentra conversaciones separadas",
            "parameters": {
                "type": "object",
                "properties": {
                    "conversaciones": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "integer"},
                                "texto": {"type": "string"}
                            },
                            "required": ["id", "texto"]
                        }
                    }
                },
                "required": ["conversaciones"]
            }
        }
    },

    "domain_config": {
        "company_name": "Farmamia",
        "business_sector": "Farmacias",
        "products_services": [
            # (puedes cargar aquí tu catálogo normalizado para RAG)
        ],
        "customer_intentions": [
            "viaje_fuera_pais: Planea residir en el extranjero",
            "cambio_domicilio_ciudad: Se muda a otra dirección/ciudad",
            "indisponibilidad_servicio: Servicio interrumpido o con fallas",
            "mejor_oferta_competencia: Competencia ofrece mejor precio",
            "falta_uso: No utiliza el servicio",
            "problemas_economicos: Dificultades financieras",
            "cierre_negocio: Negocio ha cerrado",
            "traslado_fuera_cobertura: Se traslada donde no hay cobertura",
            "motivos_personales: Razones personales/familiares",
            "demora_visitas_instalacion: Retrasos en instalación/visitas",
            "cambio_razon_social: Cambio de razón social de empresa",
            "consulta: Solo tiene preguntas sobre productos/servicios",
            "otro: Otra intención no contemplada"
        ],
        "problem_categories": [
            "TÉCNICO: Fallas del servicio, conectividad, velocidad",
            "FACTURACIÓN: Problemas de cobro, tarifas, facturas",
            "SERVICIO: Atención al cliente, tiempos de respuesta",
            "INSTALACIÓN: Problemas de instalación o visitas técnicas",
            "CANCELACIÓN_VIAJE: Cliente cancela por viaje al extranjero",
            "CANCELACIÓN_MUDANZA: Cliente cancela por cambio de domicilio/ciudad",
            "CANCELACIÓN_ECONÓMICA: Cliente cancela por problemas económicos",
            "CANCELACIÓN_COMPETENCIA: Cliente cancela por mejor oferta de competencia",
            "CANCELACIÓN_FALTA_USO: Cliente cancela por no usar el servicio",
            "CANCELACIÓN_COBERTURA: Cliente cancela por traslado fuera de cobertura",
            "CANCELACIÓN_NEGOCIO: Cliente cancela por cierre de negocio",
            "CANCELACIÓN_PERSONAL: Cliente cancela por motivos personales",
            "CANCELACIÓN_RAZON_SOCIAL: Cliente cancela por cambio de razón social",
            "OTRO: Otros problemas no categorizados"
        ]
    },

    "visualization_config": {
        "colors": {
            "primary": "#1f77b4",
            "secondary": "#ff7f0e",
            "success": "#2ca02c",
            "danger": "#d62728",
            "warning": "#ff7f0e",
            "info": "#17a2b8",
            "neutral": "#7f7f7f",
            "dark": "#343a40",
            "light": "#f8f9fa"
        }
    },

    # ================= TODOS LOS PROMPTS DE ANÁLISIS =================
    "analysis_prompts": {
        # === 00. Clasificación de roles de speakers (NUEVO) ===
        "speaker_role_classification": """[SCOPE]
Clasificar automáticamente el rol de cada speaker en una conversación de mostrador de farmacia.

[OBJETIVO]
Identificar quién es el ASESOR (empleado de farmacia) y quién es el CLIENTE para análisis posteriores.

[ROLES POSIBLES]
- ASESOR: Empleado de farmacia que atiende, ofrece productos, informa precios
- CLIENTE: Persona que solicita productos, formula preguntas, realiza compra
- INDETERMINADO: No hay suficiente evidencia para clasificar

[SEÑALES LINGÜÍSTICAS DEL ASESOR]
APERTURA/SALUDO: "Bienvenido/a a Mia", "Buenos días/tardes/noches, ¿en qué le ayudo?"
LENGUAJE DE SERVICIO: "Con gusto", "Déjeme ver/revisar/buscar", "Ya le despacho/entrego"
INFORMACIÓN DE PRODUCTO/PRECIO: "Cuesta/vale $X", "Tenemos de X mg/ml", "Son X con el descuento"
SOLICITUD DE DATOS: "¿Cédula o consumidor final?", "Facilíteme su cédula/RUC"
INDICACIONES/POSOLOGÍA: "Tome cada 12 horas", "Con el estómago lleno"
CIERRE TRANSACCIONAL: "Pase a caja", "Su cambio es $X", "Gracias por comprar en Mia"

[SEÑALES LINGÜÍSTICAS DEL CLIENTE]
SOLICITUD DE PRODUCTOS: "Busco/necesito/quiero [producto]", "¿Tienen [producto]?", "Dame/deme [producto]"
PREGUNTAS SOBRE PRECIO/DISPONIBILIDAD: "¿A cómo sale/cuesta?", "¿Cuánto es?", "¿Tienen en stock?"
DESCRIPCIÓN DE SÍNTOMAS/NECESIDAD: "Me duele [parte del cuerpo]", "Tengo [síntoma]", "Para [condición/síntoma]"
CONFIRMACIÓN/ACEPTACIÓN: "Ok, dame ese", "Sí, llevo ese", "Bueno", "Perfecto"
DATOS PERSONALES: Proporciona cédula: "0912345678", "Consumidor final"
DESPEDIDA BREVE: "Gracias", "Ya" (aceptando), "Bueno, gracias"

[ALGORITMO DE CLASIFICACIÓN]
PASO 1 - Contar señales por speaker
PASO 2 - Analizar patrones de interacción
PASO 3 - Calcular score: score_asesor = (señales_asesor × 2) - señales_cliente
PASO 4 - Clasificar: score > 3 = alta confianza; score > 1 = media; < 1 = indeterminado

[REGLAS DE DESEMPATE]
1. SEÑALES DEFINITIVAS (peso x3): Proporciona cédula → CLIENTE; Solicita cédula → ASESOR
2. Quien inicia conversación CON saludo formal → ASESOR
3. Si A pregunta precio y B responde con monto → B es ASESOR

[OUTPUT JSON SCHEMA]
{{
  "speaker_roles": {{
    "mapping": {{
      "SPEAKER_00": {{
        "rol": "ASESOR | CLIENTE | INDETERMINADO",
        "confianza": "alta | media | baja",
        "score": 0,
        "señales_detectadas": [],
        "señales_definitivas": []
      }},
      "SPEAKER_01": {{
        "rol": "ASESOR | CLIENTE | INDETERMINADO",
        "confianza": "alta | media | baja",
        "score": 0,
        "señales_detectadas": [],
        "señales_definitivas": []
      }}
    }},
    "resumen": {{
      "asesor_identificado": "SPEAKER_XX | null",
      "cliente_identificado": "SPEAKER_XX | null",
      "speakers_indeterminados": [],
      "metodo_clasificacion": "señales_definitivas | conteo_señales | fallback",
      "notas": ""
    }}
  }}
}}

[TRANSCRIPT]
{text}""",

        # === 01. Conversation Separator ===
        "conversation_separator": """Eres un segmentador experto que divide una transcripción en múltiples conversaciones ocurridas en un mostrador físico de farmacia.
SOLO cuentas con etiquetas de hablante (SPEAKER_00, SPEAKER_01, …). No hay timestamps ni marcas de inicio/fin.

[OBJETIVO]
Separa el texto en TANTAS conversaciones coherentes como estén justificadas por cambios de tema/encargo o por señales claras de apertura/cierre.
Evita sobre-segmentar (cortes innecesarios) e infra-segmentar (mezclar conversaciones distintas).

[RAZONAMIENTO INTERNO]
Para cada turno:
1) Resume el contexto precedente (≤2 turnos) y el subsecuente inmediato (≤2 turnos).
2) Intención ∈ {{JUST_COMMENT, JUST_ANSWER, DEVELOP_TOPIC, INTRODUCE_TOPIC, CHANGE_TOPIC}}.
3) Extrae entidades/acciones: {{producto/clase, precio, "cédula/factura/consumidor final", "descuento/megaofertas/revista", posología, despacho/entrega, cobro/caja/cambio, agradecimiento, "siguiente"}}.
4) Si hay baja continuidad semántica + ANCLAS, eleva probabilidad de frontera.

[ANCLAS_PRESENCIAL]
- INICIO: "bienvenido/a", "buenos días/tardes/noches", "¿en qué le ayudo?", primera solicitud ("busco…", "tienen…"), "siguiente".
- FIN: "pase a caja/cobro", "cédula/factura/consumidor final", "ya le despacho/entrego/bolsa", posología ("cada 12 horas…"), "gracias por comprar", "hasta luego", "siguiente".
- Neutrales: "ya", "deme un momento", repeticiones/muletillas.

[ROBUSTEZ ASR — CONFUSION SETS]
CEDULA≈{{cédula, cedula, cedu, ci, "consumidor final"}}
FACTURA≈{{factura, facturar, consumidor final}}
POSOLOGIA_12H≈{{cada 12 horas, cada doce horas, "cada dos y otra"}}
DESCUENTO_MIA≈{{descuento mía, precio revista, megaofertas, % descuento}}
DESPACHO≈{{despacho, ya le despacho, entregar, bolsa}}
PAGOS≈{{pase a caja, cobro, boleta, datáfono, efectivo, vuelto}}

[REGLAS]
A) La primera conversación inicia en el primer saludo/"siguiente" o la primera solicitud clara del cliente. Ignora ruido inicial sin entidades.
B) Abre nueva conversación si: (i) INTRODUCE_TOPIC/CHANGE_TOPIC, y/o (ii) aparece un FIN claro seguido pronto de un INICIO.
C) Mantén en la misma conversación variantes del mismo encargo (misma clase terapéutica, alternativas).
D) Si un segmento queda con muy pocos turnos y sin anclas claras, fusiónalo con el adyacente más coherente.
E) Longitud cómoda ≤ ~1500–2000 caracteres; si muy largo y contiene dos focos separados, sugiere corte.

[SALIDA — SOLO JSON VÁLIDO]
{{
  "conversaciones": [
    {{
      "id": 1,
      "texto": "concatenación limpia de los turnos del segmento",
      "tema_principal": "encargo/tema central",
      "subtemas": ["precio/desc", "posología", "identificación"],
      "tipo_interaccion": "venta|consulta|reclamo|mixto|indeterminado",
      "resolucion": "atendida|no_atendida|derivada|indeterminado",
      "participantes": {{"agente": "SPEAKER_??", "cliente": "SPEAKER_??"}},
      "indicadores_inicio": ["saludo|primera_solicitud|siguiente|indeterminado"],
      "indicadores_cierre": ["factura|despacho|posologia|cobro/cambio|agradecimiento|siguiente|indeterminado"],
      "boundary_confidence": 0.0,
      "boundary_signals": ["FIN:factura","FIN:despacho","FIN:posologia","INICIO:saludo","INTENT:CHANGE_TOPIC"],
      "turn_indices": [0,1,2]
    }}
  ]
}}

[TRANSCRIPCIÓN]
{{transcription_text}}""",

        # === 02. Disponibilidad y productos (ACTUALIZADO) ===
        "availability_and_products": """[SCOPE_PRESENCIAL]
Mostrador/counter de farmacia. Detectar productos mencionados, mapearlos al catálogo SKU canónico y determinar disponibilidad.

Evidencias de disponibilidad: "sí hay/tenemos", "pase a caja", "cédula/factura/consumidor final", "despacho/entrego/bolsa", "posología (cada 12 horas)".

[OBJETIVO]
1) Detectar TODOS los productos mencionados (tolerar errores ASR).
2) Para cada mención, seleccionar su EQUIVALENTE CANÓNICO del SKU usando candidatos RAG.
3) Reemplazar nombre detectado por nombre canónico y adjuntar campos clave del catálogo.
4) Determinar disponibilidad: true (señales de cierre) | false (negativa/"no hay") | null (indeterminado).
5) En venta perdida (sin stock o cliente desiste), igualmente mapear al SKU y marcar disponible=false.

[RAG - CANDIDATOS SKU]
# Top-k candidatos desde Milvus (colección farmacia_sku)
# Formato: Codigo_Producto | Nombre_Producto | Categ_Nivel_X | Principio_Activo | Forma | Generico | Marca | Estado
{{chunks_sku}}

[ALGORITMO DE MATCHING]
Para cada producto detectado:
PASO 1 - Extraer características del texto: sustancia/principio activo, forma farmacéutica, dosis/concentración, marca
PASO 2 - Scoring de candidatos (0-1): score = (0.40 × match_principio_activo) + (0.30 × match_forma) + (0.20 × match_categoria) + (0.10 × match_marca)
PASO 3 - Decisión: score ≥ 0.70 → catalogo_match=true

[REGLAS DE DISPONIBILIDAD]
disponible=true si: señales de cierre ("pase a caja", "cédula/factura", "despacho"), se comunica posología
disponible=false si: negativa explícita ("no hay", "sin stock"), disponibilidad futura ("llega mañana"), derivación
disponible=null si: solo consulta de precio sin confirmar compra

[CONFUSION SETS ASR]
FORMAS: {{tabletas≈pastillas≈comprimidos, jarabe≈suspensión≈líquido, crema≈pomada≈gel}}
DOSIS: {{500mg≈medio gramo, 1g≈mil miligramos, 10ml≈diez mililitros}}

[OUTPUT JSON SCHEMA]
{{
  "productos_solicitados": [
    {{
      "nombre_detectado": "",
      "disponible": true | false | null,
      "catalogo_match": true | false,
      "presentacion_ambigua": true | false,
      "evidencia": "",
      "sku": {{
        "codigo": null,
        "nombre": null,
        "categoria": null,
        "principio_activo": null,
        "forma_farmaceutica": null,
        "es_generico": null,
        "marca": null
      }},
      "match_confidence": 0.0,
      "match_ambigua": false,
      "candidatos_considerados": [
        {{"codigo": "", "nombre": "", "score": 0.0}}
      ]
    }}
  ],
  "resumen": {{
    "total_detectados": 0,
    "total_con_match_catalogo": 0,
    "total_disponibles_true": 0,
    "total_disponibles_false": 0,
    "total_disponibles_null": 0
  }}
}}

[TRANSCRIPT]
{{text}}""",

        # === 03. Necesidad resuelta ===
        "need_resolution": """[SCOPE_PRESENCIAL]
Marca resolución con: aceptación del cliente, cobro, despacho, posología, derivación aceptada.

[SISTEMA]
¿La necesidad del cliente quedó resuelta?

[REGLAS]
- true si el cliente acepta producto/alternativa y/o se formaliza la transacción (cobro/entrega/factura/posología).
- También true si existe transferencia a otra sucursal y el cliente la acepta.
- Si no hay evidencia clara, false y explica.

[OUTPUT JSON schema: need_resolution]
{{"necesidad_resuelta":{{"valor":true|false,"evidencia":""}}}}

[TRANSCRIPT]
{{text}}""",

        # === 04. Venta o consulta ===
        "sale_or_consultation": """[SCOPE_PRESENCIAL]
Marcadores de venta: "pase a caja", "factura/consumidor final/cédula", "despacho/entrega/bolsa", "cambio", "gracias por comprar".

[SISTEMA]
Clasifica: venta_efectiva vs solo_consulta.

[ROBUSTEZ ASR]
Confusion sets:
CEDULA≈{{cédula, ci, consumidor final}}
FACTURA≈{{factura, facturar, consumidor final}}
CIERRE≈{{despacho, posología, cambio, agradecimiento}}

[REGLAS]
- venta_efectiva si hay ≥1 marcador de cierre/caja/entrega.
- En ausencia de marcadores → solo_consulta.
- Cita obligatoria.

[OUTPUT JSON schema: sale_or_consultation]
{{"tipo_interaccion":{{"valor":"venta_efectiva|solo_consulta","evidencia":""}}}}

[TRANSCRIPT]
{{text}}""",

        # === 05. Motivo de no compra ===
        "no_purchase_reason": """[SCOPE_PRESENCIAL]
Motivos típicos: sin_stock_sucursal, precio_góndola_vs_caja, filas/demora, pedido_incompleto, mala_atencion, promocion_no_aplicada, otro.

[SISTEMA]
Si hubo intención de compra y no compró, identifica motivo principal (una categoría; opcional secundaria).

[RAG TAXONOMÍA]
{{problem_categories_formatted}}
{{chunks_insatisfaccion}}

[REGLAS]
- Transferencia aceptada a otra sucursal ≠ no_compra.
- Cita obligatoria.

[OUTPUT JSON schema: no_purchase_reason]
{{"no_compra":{{"aplica":true|false,"motivo":"", "secundario":"", "detalle":"", "evidencia":""}}}}

[TRANSCRIPT]
{{text}}""",

        # === 06. Cross-selling (ACTUALIZADO) ===
        "cross_selling_detection": """[SCOPE_PRESENCIAL]
Detectar si el asesor ofreció productos complementarios (cross-selling) durante la atención en mostrador de farmacia.

Cross-selling = ofrecer producto COMPLEMENTARIO (no sustituto) que se usa JUNTO al producto principal solicitado.

[OBJETIVO]
1) Identificar si hubo oferta explícita de complemento por parte del asesor
2) Determinar si el cliente aceptó o rechazó la oferta
3) Clasificar correctamente como complemento vs sustituto

[DEFINICIONES CLAVE]
COMPLEMENTO (cross-selling válido):
- Producto de CATEGORÍA DIFERENTE que se usa JUNTO al principal
- Mejora la efectividad o previene efectos secundarios
- Ejemplos: Analgésico → Protector gástrico, Antibiótico → Probiótico

SUSTITUTO (NO es cross-selling):
- Mismo principio activo, diferente marca/presentación/precio
- Alternativa por falta de stock del original

[DETECCIÓN DE OFERTA]
Frases típicas del asesor: "¿Desea también...?", "Le recomiendo llevar...", "Suele comprarse con..."
NO contar como oferta: "¿Algo más?" genérico SIN mencionar producto específico

[RAG - CATÁLOGO DE PRODUCTOS]
{{chunks_productos}}

[OUTPUT JSON SCHEMA]
{{
  "cross_selling": {{
    "ocurrio": true | false,
    "producto_ofrecido": "",
    "relacion": "complemento | sustituto | indeterminado",
    "aceptado": true | false | null,
    "evidencia": "",
    "contexto_apropiado": true | false | null,
    "notas": ""
  }}
}}

[TRANSCRIPT]
{{text}}""",

        # === 07. Quejas ===
        "complaint_extraction": """[SCOPE_PRESENCIAL]
Quejas válidas: filas/espera, precio góndola vs caja, sin stock, pedido incompleto, trato, promoción no aplicada, otro.

[SISTEMA]
Extrae y clasifica quejas del cliente.

[RAG QUEJAS]
{{problem_categories_formatted}}
{{chunks_insatisfaccion}}

[REGLAS]
- Requiere verbo/acto negativo + objeto razonable (p.ej., "esperar", "precio", "no hay").
- Evidencia obligatoria.

[OUTPUT JSON schema: complaint_extraction]
{{"quejas":[{{"categoria":"", "criticidad":"baja|media|alta","evidencia":""}}]}}

[TRANSCRIPT]
{{text}}""",

        # === 08. Sentimiento cliente (ACTUALIZADO) ===
        "customer_sentiment": """[SCOPE_PRESENCIAL]
Analizar el sentimiento y emociones de cada participante en la conversación de mostrador de farmacia.

[OBJETIVO]
1) Identificar sentimiento predominante de cada speaker (Positivo/Neutral/Negativo)
2) Detectar emociones específicas presentes en cada speaker
3) Identificar momentos de cambio emocional significativos
4) Evaluar la calidad de la interacción emocional entre asesor y cliente

[PARTICIPANTES]
Los roles se infieren dinámicamente del prompt 00_speaker_role_classification.
Usar el mapping proporcionado:
{{speaker_roles_mapping}}

IMPORTANTE: NO asumir que SPEAKER_00 es siempre el asesor. Usar el mapping real proporcionado.

[SENTIMIENTOS PREDOMINANTES]
POSITIVO: Cliente satisfecho, expresiones de gratitud, tono cordial
NEUTRAL: Interacción transaccional estándar, sin señales emocionales marcadas
NEGATIVO: Insatisfacción, quejas, molestia, frustración

[EMOCIONES ESPECÍFICAS]
EMOCIONES DEL CLIENTE: satisfecho, frustrado, preocupado, impaciente, agradecido, confundido, molesto, indiferente, aliviado
EMOCIONES DEL ASESOR: profesional, empático, servicial, apurado, cálido, distante, defensivo, paciente

[OUTPUT JSON SCHEMA]
{{
  "analisis_emocional": {{
    "asesor": {{
      "speaker_id": "SPEAKER_XX",
      "sentimiento_predominante": "Positivo | Neutral | Negativo",
      "emociones_detectadas": [],
      "intensidad": "baja | media | alta",
      "evidencia": "",
      "momentos_clave": []
    }},
    "cliente": {{
      "speaker_id": "SPEAKER_XX",
      "sentimiento_predominante": "Positivo | Neutral | Negativo",
      "emociones_detectadas": [],
      "intensidad": "baja | media | alta",
      "evidencia": "",
      "momentos_clave": []
    }},
    "cambios_emocionales": [
      {{
        "participante": "cliente | asesor",
        "momento": "inicio | medio | fin",
        "emocion_antes": "",
        "emocion_despues": "",
        "trigger": ""
      }}
    ],
    "calidad_interaccion": {{
      "nivel": "excelente | buena | regular | deficiente",
      "razon": "",
      "recomendaciones": []
    }}
  }}
}}

[TRANSCRIPT]
{{text}}""",

        # === 09. Promociones (ACTUALIZADO) ===
        "promotions_compliance_check": """[SCOPE_PRESENCIAL]
Detectar si el asesor menciona alguna promoción o descuento durante la atención en mostrador de farmacia.

[OBJETIVO]
1) Detectar si se menciona promoción/descuento en la conversación
2) Identificar el tipo de promoción mencionada
3) Verificar si existe en el catálogo RAG de promociones vigentes
4) Evaluar si el asesor comunicó que hay un beneficio económico

[RAG - CATÁLOGO DE PROMOCIONES]
# Promociones vigentes desde Milvus (colección farmacia_promociones)
{{chunks_promos}}

[DETECCIÓN DE MENCIONES]
El asesor menciona promoción/descuento si usa frases como:
✅ "con el descuento Mia", "está en precio revista", "es megaoferta", "tiene X% de descuento"
❌ NO contar: Solo dice el precio final sin contexto: "son $5"

[TIPOS DE PROMOCIÓN]
DESCUENTO_PORCENTUAL, DESCUENTO_MIA, PRECIO_REVISTA, MEGAOFERTA, 2x1_3x2, COMBO, OTRO

[COMUNICACIÓN DE AHORRO]
ahorro_mencionado=true si el asesor dice explícitamente "con descuento", "con la promo", "rebajado"

[OUTPUT JSON SCHEMA]
{{
  "promociones": {{
    "mencion_promocion": false,
    "tipo_mencionado": "",
    "ahorro_mencionado": false,
    "existe_en_catalogo": null,
    "evidencia": "",
    "nota": ""
  }},
  "detalle": {{
    "nombre_promocion_si_identificada": "",
    "producto_asociado": "",
    "palabras_clave_detectadas": []
  }}
}}

[TRANSCRIPT]
{{text}}""",

        # === 10. Protocolo texto-only (ACTUALIZADO) ===
        "protocol_compliance_text_only": """[SCOPE_PRESENCIAL]
Evaluar cumplimiento del protocolo de atención en mostrador de farmacia basándose en la transcripción de texto.

[OBJETIVO]
Evaluar 10 aspectos clave del protocolo con pesos específicos y generar un score global (0-100).

[PARÁMETROS Y PESOS]
1) APERTURA_VERBAL_SALUDO (peso: 0.10)
2) ACTITUD_RESPETUOSA (peso: 0.15) - default CUMPLE si no hay hostilidad
3) EXPLORACION_Y_CONFIRMACION_NECESIDAD (peso: 0.15)
4) ALTERNATIVAS_O_TRANSFERENCIA_POR_FALTA_STOCK (peso: 0.10)
5) BENEFICIOS_Y_PROMOCIONES_VIGENTES (peso: 0.10)
6) COMUNICACION_DE_AHORRO (peso: 0.08)
7) SOLICITUD_IDENTIFICACION (peso: 0.07)
8) VALIDACION_PRODUCTOS_Y_ENTREGA_CAMBIO (peso: 0.10)
9) CROSS_SELLING_COMPLEMENTARIO (peso: 0.07)
10) DESPEDIDA_CIERRE (peso: 0.08)

[CÁLCULO DEL SCORE]
Para cada parámetro:
- Si cumple (✅) → valor = 1
- Si NO cumple (❌) → valor = 0
- Si NA (⚪) → valor = 1 (no penaliza)

score_global = 100 × [ suma de (peso × valor) ]

[CUÁNDO MARCAR NA]
EXPLORACION: Receta cerrada/reposición exacta
ALTERNATIVAS: Hay stock del producto
PROMOCIONES/AHORRO: No hay promo aplicable
IDENTIFICACION/VALIDACION: Solo consulta sin compra
CROSS_SELLING: No hay complemento lógico O venta express
DESPEDIDA: Corte técnico/abrupto
ACTITUD: NUNCA (siempre se evalúa)

[OUTPUT JSON SCHEMA]
{{
  "protocolo": {{
    "score_global": 0.0,
    "evaluacion": [
      {{
        "parametro": "apertura_verbal_saludo",
        "peso": 0.10,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "evidencia": ""
      }},
      {{
        "parametro": "actitud_respetuosa",
        "peso": 0.15,
        "cumple": true,
        "na": false,
        "valor": 1,
        "contribucion": 0.15,
        "evidencia": "default - no hay hostilidad"
      }}
    ],
    "resumen": {{
      "parametros_cumplidos": 0,
      "parametros_no_cumplidos": 0,
      "parametros_na": 0,
      "suma_contribuciones": 0.0
    }},
    "nota": ""
  }}
}}

[TRANSCRIPT]
{{text}}"""
    }
}

# ================= FUNCIONES AUXILIARES PARA FORMATEO (mismas del original) =================

def format_products_list(products_list):
    return "\n".join([f"- {product}" for product in products_list])

def format_customer_intentions(intentions_list):
    return "\n".join([f"- {intention}" for intention in intentions_list])

def format_problem_categories(categories_list):
    return "\n".join([f"- {category}" for category in categories_list])

def get_formatted_prompt(config, prompt_key, **kwargs):
    prompt_template = config["analysis_prompts"][prompt_key]
    domain_config = config["domain_config"]
    products_services_formatted = format_products_list(domain_config["products_services"])
    customer_intentions_formatted = format_customer_intentions(domain_config["customer_intentions"])
    problem_categories_formatted = format_problem_categories(domain_config["problem_categories"])
    format_params = {
        "company_name": domain_config["company_name"],
        "business_sector": domain_config["business_sector"],
        "products_services_formatted": products_services_formatted,
        "customer_intentions_formatted": customer_intentions_formatted,
        "problem_categories_formatted": problem_categories_formatted,
    }
    format_params.update(kwargs)
    return prompt_template.format(**format_params)

def get_schema_from_config(config, schema_key):
    return config["function_calling_schemas"][schema_key]

def get_model_from_config(config, model_key):
    return config["models_config"][model_key]
