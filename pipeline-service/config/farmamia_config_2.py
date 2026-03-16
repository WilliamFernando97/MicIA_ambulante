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
        "api_url": "https://llm-whisperxapiv2-2-uio.ai-dev.i.telconet.net/transcribe-diarization/",
        "chunk_duration_ms": 5 * 60 * 1000  # 5 minutos
    },
    "openai_config": {
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "transcription_model": "gpt-4o-transcribe",  # Opciones: gpt-4o-transcribe, gpt-4o-mini-transcribe, whisper-1
        "conversation_model": "gpt-4.1-2025-04-14",  # Modelo para separación de conversaciones
        "chunk_duration_ms": 2 * 60 * 1000,  # 2 minutos por chunk (para estar seguros con el límite de 25 min)
        "overlap_ms": 5000,  # 5 segundos de superposición entre chunks
        "max_retries": 3,  # Número de reintentos en caso de error
        "temperature": 0.0,  # Para mayor consistencia en las transcripciones
        "conversation_temperature": 0.1  # Temperatura para separación de conversaciones
    },
    "milvus_config": {
        "uri": "http://ear-farmamia-milvus-proxy.ear-farmamia:19530",
        "user": "admin",
        "password": os.getenv("FARMAMIA_MILVUS_PASSWORD", ""),
        "server": "llmvoice-ear-farmamia-milvus.ai-dev.i.telconet.net",
        "db_name": "micia",
            "collections": {

    }
    },
    "llm_config": {
        "base_url": "https://llama31-70b-thp-bf16-llm.ai-dev.i.telconet.net/v1",
        "api_key": None,
        "model": "meta/llama-3.1-70b-instruct"  # Ejemplo: "gpt-4" o "o3-mini"
    },
    "output_settings": {
        "base_path": "/home/rapids/notebooks/Audios",
        "results_path": "/home/rapids/notebooks/Results"
    },

    # ================= CONFIGURACIÓN DEEPFILTERNET =================
    
    "deepfilter_config": {
        # ⚠️ ADVERTENCIA CRÍTICA: DeepFilterNet requiere Rust/Cargo instalado
        # Si no tienes Rust: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
        # Sin Rust, no podrás instalar: pip install deepfilternet
        
        # ⚠️ ADVERTENCIA: DeepFilterNet es LENTO para archivos grandes
        # RTF (Real-Time Factor) típico: 0.3-0.5x
        # Para 1 hora de audio: ~20-30 minutos de procesamiento
        
        "enabled": False,  # ⚠️ Deshabilitado por defecto - Cambia a True solo si instalaste deepfilternet
        
        # Modelo a usar (DeepFilterNet, DeepFilterNet2, DeepFilterNet3)
        "model_version": "DeepFilterNet3",  # V3 es el más reciente y mejor
        
        # Post-filter para reducción extra de ruido (más lento)
        "post_filter": False,
        
        # GPU/CPU
        "use_gpu": True,  # Usar GPU si está disponible (MUCHO más rápido)
        
        # Configuración de chunks para archivos grandes
        # IMPORTANTE: Audios de 1 hora se procesan por chunks para evitar OOM
        "chunk_duration_sec": 300,  # 5 minutos por chunk (ajustar según RAM/VRAM)
        "overlap_sec": 1,  # Overlap entre chunks para evitar artefactos
        
        # Directorio de salida (relativo o absoluto)
        "output_dir": "/home/rapids/notebooks/Audios_Clean",
        
        # Saltar archivos ya procesados
        "skip_existing": True,
        
        # Fallback a archivo original si falla la limpieza
        "fallback_to_original": True,
        
        # Notas técnicas:
        # - DeepFilterNet requiere 48kHz (se hace resampling automático)
        # - Archivos de 600MB (~1 hora) toman ~20-30 min en GPU
        # - Usa ~4-6 GB VRAM en GPU para chunks de 5 min
        # - En CPU es 10-20x más lento
        # - Solo WAV files son 100% soportados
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

    }
}

# ================= FUNCIONES AUXILIARES PARA FORMATEO =================

def format_products_list(products_list):
    """Formatea la lista de productos para los prompts"""
    return "\n".join([f"- {product}" for product in products_list])

def format_customer_intentions(intentions_list):
    """Formatea la lista de intenciones de cliente para los prompts"""
    return "\n".join([f"- {intention}" for intention in intentions_list])

def format_problem_categories(categories_list):
    """Formatea la lista de categorías de problemas para los prompts"""
    return "\n".join([f"- {category}" for category in categories_list])

def get_formatted_prompt(config, prompt_key, **kwargs):
    """
    Obtiene un prompt del config y lo formatea con los datos del dominio
    
    Args:
        config: Configuración completa
        prompt_key: Clave del prompt en analysis_prompts
        **kwargs: Parámetros adicionales para formatear el prompt
    
    Returns:
        str: Prompt formateado y listo para usar
    """
    # Obtener el template del prompt
    prompt_template = config["analysis_prompts"][prompt_key]
    
    # Obtener datos del dominio
    domain_config = config["domain_config"]
    
    # Formatear las listas del dominio
    products_services_formatted = format_products_list(domain_config["products_services"])
    customer_intentions_formatted = format_customer_intentions(domain_config["customer_intentions"])
    problem_categories_formatted = format_problem_categories(domain_config["problem_categories"])
    
    # Parámetros base para formateo
    format_params = {
        "company_name": domain_config["company_name"],
        "business_sector": domain_config["business_sector"],
        "products_services_formatted": products_services_formatted,
        "customer_intentions_formatted": customer_intentions_formatted,
        "problem_categories_formatted": problem_categories_formatted,
    }
    
    # Agregar parámetros adicionales pasados
    format_params.update(kwargs)
    
    # Formatear el prompt
    return prompt_template.format(**format_params)

def get_schema_from_config(config, schema_key):
    """
    Obtiene un schema de function calling del config
    
    Args:
        config: Configuración completa
        schema_key: Clave del schema en function_calling_schemas
    
    Returns:
        dict: Schema de function calling
    """
    return config["function_calling_schemas"][schema_key]

def get_model_from_config(config, model_key):
    """
    Obtiene un modelo del config
    
    Args:
        config: Configuración completa
        model_key: Clave del modelo en models_config
    
    Returns:
        str: Nombre del modelo
    """
    return config["models_config"][model_key]