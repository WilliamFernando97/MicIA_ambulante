import pandas as pd
import json
import os
import logging
import time
import re
from typing import Dict, Any, List
from graph.state import FarmamiaProcessingState, PipelineMetrics, get_file_size_mb, log_performance_summary
from graph.nodes.metadata_extractor import extract_audio_metadata, generate_conversation_metadata
from graph.nodes.mongo_persist import persist_to_mongodb

logger = logging.getLogger(__name__)

# Las funciones de extracción de metadatos están ahora en metadata_extractor.py

def generate_output(state: FarmamiaProcessingState) -> Dict[str, Any]:
    """
    Genera archivos XLSX y CSV con metadatos incluidos y reporte de rendimiento
    """
    # Inicializar métricas
    metrics = state.get("performance_metrics", PipelineMetrics())
    if not isinstance(metrics, PipelineMetrics):
        metrics = PipelineMetrics()
    
    node_name = "output_node"
    metrics.start_node(node_name)
    node_start_time = time.time()
    
    config = state["config"]
    analysis_results = state["analysis_results"]
    
    # Validar que hay resultados
    if not analysis_results:
        logger.error("No hay resultados de análisis para exportar")
        return {
            "output_files": [],
            "errors": ["No hay resultados para exportar"],
            "processing_logs": state.get("processing_logs", []) + ["Error: Sin resultados para exportar"]
        }
    
    output_files = []
    errors = []
    
    try:
        # Preparar rutas de archivos
        base_filename = f"AnalisisNetlife{state.get('anio', 2025)}{state.get('mes', '').upper()}{state.get('dia', '')}"
        xlsx_path = f"/home/rapids/notebooks/Results/{base_filename}.xlsx"
        csv_path = f"/home/rapids/notebooks/Results/{base_filename}.csv"
        
        # Crear directorio si no existe
        os.makedirs(os.path.dirname(xlsx_path), exist_ok=True)
        
        # Generar reporte de métricas
        metrics_report_path = f"/home/rapids/notebooks/Results/{base_filename}_performance_metrics.json"
        
        # ===============================================================
        # ASOCIAR CONVERSACIONES CON ARCHIVOS DE AUDIO
        # ===============================================================
        conversations = state.get("conversations", [])
        transcriptions = state.get("transcriptions", [])
        
        # Crear mapa de conversación -> archivo de audio y contar conversaciones por archivo
        conversation_audio_map = {}
        audio_conversation_count = {}
        
        for conversation in conversations:
            conv_id = conversation.get("conversation_id", 0)
            audio_file = conversation.get("audio_file", "")
            if audio_file:
                conversation_audio_map[conv_id] = audio_file
                # Contar conversaciones por archivo
                if audio_file not in audio_conversation_count:
                    audio_conversation_count[audio_file] = 0
                audio_conversation_count[audio_file] += 1
        
        logger.info(f"📎 Mapa de conversaciones creado: {len(conversation_audio_map)} asociaciones")
        logger.info(f"📊 Conversaciones por archivo: {dict(list(audio_conversation_count.items())[:3])}...")
        
        # ===============================================================
        # GENERAR XLSX CON METADATOS
        # ===============================================================
        xlsx_data = []
        metadata_stats = {"archivos_procesados": set(), "parsing_exitoso": 0, "conversaciones_con_metadatos": 0}
        
        for result in analysis_results:
            conv_id = result.get("conversation_id", 0)
            
            # Obtener archivo de audio asociado a esta conversación
            audio_file = conversation_audio_map.get(conv_id, "")
            
            # Si no se encuentra en el mapa, buscar en el resultado directo
            if not audio_file:
                audio_file = result.get("audio_file", "")
            
            # Extraer metadatos del archivo de audio
            if audio_file:
                audio_metadata = extract_audio_metadata(audio_file)
                conversations_same_audio = audio_conversation_count.get(audio_file, 1)
                metadata = generate_conversation_metadata(
                    audio_metadata, 
                    conv_id,
                    result,
                    conversations_same_audio
                )
            else:
                logger.warning(f"⚠️ No se encontró archivo de audio para conversación {conv_id}")
                metadata = {
                    "archivo_original": "",
                    "empresa": "Megadatos",
                    "login": "megadatos-coloncorp2",
                    "caja": "caja1",
                    "numero_serie": "DUMMY001",
                    "anio": "",
                    "mes": "",
                    "dia": "",
                    "fecha_formateada": "",
                    "hora_archivo_formateada": "",
                    "hora_conversacion_estimada": "",
                    "parsing_exitoso": False
                }
            
            # Actualizar estadísticas
            if metadata.get("archivo_original"):
                metadata_stats["archivos_procesados"].add(metadata["archivo_original"])
                metadata_stats["conversaciones_con_metadatos"] += 1
                if metadata.get("parsing_exitoso", False):
                    metadata_stats["parsing_exitoso"] += 1
            
            # ===============================================================
            # EXTRAER DATOS PRINCIPALES PARA COLUMNAS EXPANDIDAS
            # ===============================================================
            
            # Protocolo (prompt 10) - Campos clave expandidos
            protocolo = result.get("protocolo", {})
            score_global = protocolo.get("score_global", 0.0)
            score_final = protocolo.get("score_final", 0.0)
            penalizaciones = protocolo.get("penalizaciones", 0.0)
            
            # Extraer evaluación de los 10 parámetros del protocolo
            evaluacion = protocolo.get("evaluacion", [])
            parametros_dict = {}
            for param in evaluacion:
                nombre_param = param.get("parametro", "")
                cumple = param.get("cumple", False)
                na = param.get("na", False)
                # Crear columna con formato "Proto_<nombre>": "SI" / "NO" / "N/A"
                if na:
                    parametros_dict[nombre_param] = "N/A"
                elif cumple:
                    parametros_dict[nombre_param] = "SI"
                else:
                    parametros_dict[nombre_param] = "NO"
            
            # Obtener valores de cada parámetro (con defaults si no existen)
            # IMPORTANTE: Nombres de parámetros deben coincidir con 10_protocol_compliance_text_only_v1.txt
            proto_saludo = parametros_dict.get("apertura_verbal_saludo", "N/A")
            proto_actitud = parametros_dict.get("actitud_respetuosa", "N/A")
            proto_exploracion = parametros_dict.get("exploracion_y_confirmacion_necesidad", "N/A")
            proto_alternativas = parametros_dict.get("alternativas_o_transferencia_por_falta_stock", "N/A")
            proto_promociones = parametros_dict.get("beneficios_y_promociones_vigentes", "N/A")
            proto_cross_selling = parametros_dict.get("cross_selling_sugerencia_complementos", "N/A")
            proto_lenguaje = parametros_dict.get("lenguaje_accesible_sin_tecnicismos", "N/A")
            proto_cordialidad = parametros_dict.get("cordialidad_y_empatia_sostenidas", "N/A")
            proto_confirmacion = parametros_dict.get("confirmacion_de_comprension", "N/A")
            proto_cierre = parametros_dict.get("cierre_apropiado_y_despedida", "N/A")
            
            # Sentimientos (prompt 08) - Campos clave expandidos
            sentimientos = result.get("sentimientos_speakers", {})
            sentimiento_cliente = sentimientos.get("cliente", {}).get("sentimiento_predominante", "N/A")
            sentimiento_asesor = sentimientos.get("asesor", {}).get("sentimiento_predominante", "N/A")
            
            # Tipo de interacción (prompt 04) - Campo clave expandido
            sale_consultation = result.get("sale_consultation", {})
            tipo_interaccion = sale_consultation.get("tipo_interaccion", {}).get("valor", "") or sale_consultation.get("valor", "indeterminado")
            
            # Necesidad resuelta (prompt 03) - Campo clave expandido
            need_resolution = result.get("need_resolution", {})
            necesidad_resuelta = need_resolution.get("necesidad_resuelta", {}).get("valor", False) or need_resolution.get("valor", False)
            
            # Cross-selling (prompt 06) - Campo clave expandido
            cross_selling = result.get("cross_selling", {})
            cross_selling_ocurrio = cross_selling.get("cross_selling", {}).get("ocurrio", False) or cross_selling.get("ocurrio", False)
            
            # Productos (prompt 02) - Contar productos mencionados
            productos = result.get("productos", {})
            num_productos = len(productos.get("productos_mencionados", []))
            
            # Quejas (prompt 07) - Contar quejas
            complaints = result.get("complaints", {})
            num_quejas = len(complaints.get("quejas", []))
            
            row = {
                # COLUMNAS DE METADATOS (NUEVAS - PRIMERO)
                "Archivo": os.path.basename(metadata.get("archivo_original", "")),
                "Empresa": metadata.get("empresa", config.get("empresa_name", "Megadatos")),
                "Login": metadata.get("login", config.get("login_name", "megadatos-coloncorp2")),
                "Caja": metadata.get("caja", config.get("caja_name", "caja1")),
                "NumeroSerie": metadata.get("numero_serie", "DUMMY001"),
                "Año": metadata.get("fecha_formateada", "").split("-")[0] if metadata.get("fecha_formateada") and "-" in metadata.get("fecha_formateada", "") else state.get("anio", ""),
                "Mes": metadata.get("fecha_formateada", "").split("-")[1] if metadata.get("fecha_formateada") and "-" in metadata.get("fecha_formateada", "") else state.get("mes_num", ""),
                "Dia": metadata.get("fecha_formateada", "").split("-")[2] if metadata.get("fecha_formateada") and "-" in metadata.get("fecha_formateada", "") else state.get("dia", ""),
                "Hora": metadata.get("hora_conversacion_estimada", metadata.get("hora_archivo_formateada", "")),
                
                # COLUMNAS DE ANÁLISIS - DATOS BÁSICOS
                "conversation_id": result.get("conversation_id", ""),
                "conversation": result.get("conversation", ""),
                
                # === COLUMNAS EXPANDIDAS (CAMPOS CLAVE PARA ANÁLISIS RÁPIDO) ===
                "Protocolo_ScoreFinal": round(score_final, 2),
                "Protocolo_ScoreGlobal": round(score_global, 2),
                "Protocolo_Penalizaciones": round(penalizaciones, 2),
                # 10 Parámetros del Protocolo (SI/NO/N/A)
                "Proto_AperturaVerbalSaludo": proto_saludo,
                "Proto_ActitudRespetuosa": proto_actitud,
                "Proto_ExploracionNecesidad": proto_exploracion,
                "Proto_AlternativasPorFaltaStock": proto_alternativas,
                "Proto_BeneficiosPromociones": proto_promociones,
                "Proto_CrossSelling": proto_cross_selling,
                "Proto_LenguajeAccesible": proto_lenguaje,
                "Proto_CordialidadEmpatia": proto_cordialidad,
                "Proto_ConfirmacionComprension": proto_confirmacion,
                "Proto_CierreApropiado": proto_cierre,
                # Otros KPIs
                "Sentimiento_Cliente": sentimiento_cliente,
                "Sentimiento_Asesor": sentimiento_asesor,
                "TipoInteraccion": tipo_interaccion,
                "NecesidadResuelta": necesidad_resuelta,
                "CrossSelling_Ocurrio": cross_selling_ocurrio,
                "NumProductos": num_productos,
                "NumQuejas": num_quejas,
                
                # === ANÁLISIS FARMAMIA (JSON COMPLETOS PARA REFERENCIA) ===
                "productos": json.dumps(result.get("productos", {}), ensure_ascii=False),  # 02
                "need_resolution": json.dumps(result.get("need_resolution", {}), ensure_ascii=False),  # 03
                "sale_consultation": json.dumps(result.get("sale_consultation", {}), ensure_ascii=False),  # 04
                "no_purchase_reason": json.dumps(result.get("no_purchase_reason", {}), ensure_ascii=False),  # 05
                "cross_selling": json.dumps(result.get("cross_selling", {}), ensure_ascii=False),  # 06
                "complaints": json.dumps(result.get("complaints", {}), ensure_ascii=False),  # 07
                "sentimientos_speakers": json.dumps(result.get("sentimientos_speakers", {}), ensure_ascii=False),  # 08
                "promotions": json.dumps(result.get("promotions", {}), ensure_ascii=False),  # 09
                "protocolo": json.dumps(result.get("protocolo", {}), ensure_ascii=False)  # 10
                
                # === CAMPOS OBSOLETOS ELIMINADOS ===
                # ❌ resolucion_problemas (ISP)
                # ❌ predisposicion (call center hostil)
                # ❌ keywords_satisfaccion (redundante)
                # ❌ evolucion_sentimiento (redundante)
                # ❌ empatia (redundante)
                # ❌ tiempo_resolucion (ISP SLA)
                # ❌ cancelacion_retencion (ISP)
            }
            xlsx_data.append(row)
        
        # Crear DataFrame con orden específico de columnas (METADATOS PRIMERO)
        columnas_orden = [
            # METADATOS PRIMERO
            "Archivo", "Empresa", "Login", "Caja", "NumeroSerie", "Año", "Mes", "Dia", "Hora",
            # DATOS DE CONVERSACIÓN BÁSICOS
            "conversation_id", "conversation",
            # === COLUMNAS EXPANDIDAS (MÉTRICAS CLAVE - PARA ANÁLISIS RÁPIDO) ===
            "Protocolo_ScoreFinal",
            "Protocolo_ScoreGlobal",
            "Protocolo_Penalizaciones",
            # 10 Parámetros del Protocolo
            "Proto_AperturaVerbalSaludo",
            "Proto_ActitudRespetuosa",
            "Proto_ExploracionNecesidad",
            "Proto_AlternativasPorFaltaStock",
            "Proto_BeneficiosPromociones",
            "Proto_CrossSelling",
            "Proto_LenguajeAccesible",
            "Proto_CordialidadEmpatia",
            "Proto_ConfirmacionComprension",
            "Proto_CierreApropiado",
            # Otros KPIs
            "Sentimiento_Cliente",
            "Sentimiento_Asesor",
            "TipoInteraccion",
            "NecesidadResuelta",
            "CrossSelling_Ocurrio",
            "NumProductos",
            "NumQuejas",
            # === ANÁLISIS FARMAMIA (JSON COMPLETOS - PARA REFERENCIA DETALLADA) ===
            "productos",            # 02. Disponibilidad y productos
            "need_resolution",      # 03. Necesidad resuelta
            "sale_consultation",    # 04. Venta efectiva o consulta
            "no_purchase_reason",   # 05. Motivo de no compra
            "cross_selling",        # 06. Cross-selling
            "complaints",           # 07. Quejas
            "sentimientos_speakers",# 08. Sentimiento del cliente
            "promotions",           # 09. Cumplimiento promociones
            "protocolo"             # 10. Cumplimiento protocolo atención
        ]
        
        df_xlsx = pd.DataFrame(xlsx_data)
        
        # Asegurar que todas las columnas existan
        for col in columnas_orden:
            if col not in df_xlsx.columns:
                df_xlsx[col] = None
        
        df_xlsx = df_xlsx[columnas_orden]
        
        # ===============================================================
        # EXPORTAR XLSX CON FORMATO
        # ===============================================================
        with pd.ExcelWriter(xlsx_path, engine='openpyxl') as writer:
            df_xlsx.to_excel(writer, sheet_name='Análisis Conversaciones', index=False)
            
            # Ajustar ancho de columnas
            worksheet = writer.sheets['Análisis Conversaciones']
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                # Limitar ancho máximo para legibilidad
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        output_files.append(xlsx_path)
        logger.info(f"XLSX con metadatos guardado en: {xlsx_path}")
        
        # ===============================================================
        # EXPORTAR CSV COMO BACKUP
        # ===============================================================
        df_xlsx.to_csv(csv_path, index=False, encoding='utf-8-sig')
        output_files.append(csv_path)
        
        # Métricas de archivos generados
        xlsx_size = get_file_size_mb(xlsx_path)
        csv_size = get_file_size_mb(csv_path)
        metrics.add_file_metric(xlsx_path, "output_files", xlsx_size)
        metrics.add_file_metric(csv_path, "output_files", csv_size)
        
        logger.info(f"CSV backup con metadatos guardado en: {csv_path} ({csv_size:.2f} MB)")
        
        # ===============================================================
        # GENERAR REPORTE DE MÉTRICAS DE RENDIMIENTO
        # ===============================================================
        metrics.end_pipeline()  # Finalizar pipeline completo
        performance_summary = metrics.get_summary()
        
        try:
            with open(metrics_report_path, "w", encoding="utf-8") as f:
                json.dump(performance_summary, f, ensure_ascii=False, indent=2)
            
            metrics_size = get_file_size_mb(metrics_report_path)
            metrics.add_file_metric(metrics_report_path, "output_files", metrics_size)
            output_files.append(metrics_report_path)
            
            logger.info(f"📊 Reporte de métricas guardado en: {metrics_report_path} ({metrics_size:.2f} MB)")
            
            # Log detallado de métricas en consola
            log_performance_summary(metrics, logger)
            
        except Exception as e:
            logger.error(f"Error generando reporte de métricas: {str(e)}")
        
        # ===============================================================
        # VALIDACIÓN DE COBERTURA: Detectar audios faltantes
        # ===============================================================
        transcriptions_audio_files = set(t.get("audio_file", "") for t in transcriptions if t.get("audio_file"))
        output_audio_files = set(r.get("audio_file", "") for r in analysis_results if r.get("audio_file"))
        
        missing_audios = transcriptions_audio_files - output_audio_files
        
        if missing_audios:
            logger.warning(f"⚠️ {len(missing_audios)} audios transcriptos NO aparecen en el output final:")
            for audio in sorted(missing_audios):
                logger.warning(f"   - {audio}")
            logger.warning("💡 Verifica que estos audios tengan conversaciones separadas y análisis completados")
        else:
            logger.info(f"✅ COBERTURA COMPLETA: Todos los {len(transcriptions_audio_files)} audios aparecen en el output")
        
        # ===============================================================
        # ESTADÍSTICAS DE METADATOS
        # ===============================================================
        metadata_stats["archivos_procesados"] = len(metadata_stats["archivos_procesados"])
        
        logger.info(f"📊 ESTADÍSTICAS DE METADATOS:")
        logger.info(f"   Archivos procesados: {metadata_stats['archivos_procesados']}")
        logger.info(f"   Conversaciones con metadatos: {metadata_stats['conversaciones_con_metadatos']}")
        logger.info(f"   Parsing exitoso: {metadata_stats['parsing_exitoso']}")
        logger.info(f"   Ejemplo de metadatos extraídos:")
        if xlsx_data:
            sample = xlsx_data[0]
            logger.info(f"     📁 Archivo: {sample.get('Archivo', 'N/A')}")
            logger.info(f"     🏢 Empresa: {sample.get('Empresa', 'N/A')}")
            logger.info(f"     🔐 Login: {sample.get('Login', 'N/A')}")
            logger.info(f"     📦 Caja: {sample.get('Caja', 'N/A')}")
            logger.info(f"     🔢 NumeroSerie: {sample.get('NumeroSerie', 'N/A')}")
            logger.info(f"     📅 Fecha: {sample.get('Año', 'N/A')}-{sample.get('Mes', 'N/A')}-{sample.get('Dia', 'N/A')}")
            logger.info(f"     🕐 Hora: {sample.get('Hora', 'N/A')}")
        
        # ===============================================================
        # PERSISTIR EN MONGODB
        # ===============================================================
        mongo_stats = {"recordings_created": 0, "conversations_created": 0, "analyses_created": 0, "errors": []}
        try:
            logger.info("📥 Iniciando persistencia en MongoDB...")
            mongo_stats = persist_to_mongodb(
                analysis_results=analysis_results,
                xlsx_data=xlsx_data,
                conversations=conversations,
                config=config
            )
            
            if mongo_stats.get("analyses_created", 0) > 0:
                logger.info(f"✅ MongoDB: {mongo_stats['recordings_created']} recordings, "
                           f"{mongo_stats['conversations_created']} conversations, "
                           f"{mongo_stats['analyses_created']} analyses insertados")
            else:
                logger.warning("⚠️ No se insertaron análisis en MongoDB")
                
            if mongo_stats.get("errors"):
                for err in mongo_stats["errors"][:5]:  # Mostrar solo los primeros 5 errores
                    logger.warning(f"   ⚠️ {err}")
                    
        except Exception as mongo_error:
            error_msg = f"Error persistiendo en MongoDB: {str(mongo_error)}"
            logger.error(f"❌ {error_msg}")
            mongo_stats["errors"].append(error_msg)
            # No fallar el pipeline por error de MongoDB, solo registrar
        
    except Exception as e:
        error_msg = f"Error generando archivos de salida con metadatos: {str(e)}"
        logger.error(error_msg)
        errors.append(error_msg)
    
    # Finalizar métricas del nodo
    execution_time = time.time() - node_start_time
    success = len(errors) == 0
    
    # Actualizar métricas del nodo
    metrics.metrics["node_metrics"][node_name]["files_processed"] = len(analysis_results)
    metrics.metrics["node_metrics"][node_name]["files_created"] = len(output_files)
    metrics.end_node(node_name, success)
    
    # Agregar errores de MongoDB si los hay (sin fallar el pipeline)
    mongo_errors = mongo_stats.get("errors", []) if 'mongo_stats' in locals() else []
    
    return {
        "output_files": output_files,
        "errors": state.get("errors", []) + errors,
        "processing_logs": state.get("processing_logs", []) + [
            f"Archivos generados: {len(output_files)} en {execution_time:.2f}s",
            f"Metadatos extraídos de {metadata_stats.get('archivos_procesados', 0)} archivos",
            f"Conversaciones con metadatos: {metadata_stats.get('conversaciones_con_metadatos', 0)}",
            f"Reporte de métricas: {metrics_report_path if 'metrics_report_path' in locals() else 'No generado'}",
            f"MongoDB: {mongo_stats.get('analyses_created', 0)} análisis insertados" if 'mongo_stats' in locals() else "MongoDB: No ejecutado"
        ],
        "performance_metrics": metrics,
        "final_dataframe": df_xlsx if 'df_xlsx' in locals() else pd.DataFrame(),
        "mongo_stats": mongo_stats if 'mongo_stats' in locals() else {}
    }

