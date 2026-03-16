#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG Inteligente para Farmamia
==============================
Extracción de menciones de productos farmacéuticos usando LLM + búsqueda individual en Milvus.

Autor: MicIA - Farmamia
Fecha: 2025-01-04
Versión: 1.0.0

ARQUITECTURA:
-------------
1. LLM extrae menciones específicas de productos/medicamentos de la conversación
2. Por cada mención, búsqueda individual en Milvus (farmacia_sku)
3. Agrega resultados sin duplicados
4. Formatea como string para el Prompt 02 (ProductDetector)

VENTAJAS vs RAG TRADICIONAL:
----------------------------
- Búsqueda focalizada por producto (vs embedding de toda la conversación)
- Detecta múltiples productos mencionados
- Filtra ruido semántico (charla personal, saludos)
- Mayor precisión en matching de productos farmacéuticos
"""

import logging
from typing import List, Dict, Any
from pymilvus import MilvusClient
import json

logger = logging.getLogger(__name__)

# ============================================================
# CONTEXTO DEL CATÁLOGO FARMAMIA
# ============================================================

CONTEXTO_CATALOGO = """
CATÁLOGO FARMACÉUTICO FARMAMIA - INFORMACIÓN DE REFERENCIA

CATEGORÍAS DE PRODUCTOS (principales):
- MEDICAMENTOS: analgésicos, antibióticos, antiinflamatorios, antihistamínicos, antihipertensivos
- SUPLEMENTOS: vitaminas, minerales, complementos nutricionales, probióticos
- CUIDADO PERSONAL: cremas, lociones, protectores solares, productos de higiene
- EQUIPOS MÉDICOS: termómetros, tensiómetros, nebulizadores, glucómetros
- PRODUCTOS NATURALES: productos herbales, medicina natural, fitoterapia

PRESENTACIONES COMUNES:
- Sólidos: tabletas, cápsulas, comprimidos, grageas, polvos
- Líquidos: jarabes, suspensiones, soluciones, gotas, inyectables
- Tópicos: cremas, ungüentos, geles, lociones, parches
- Otros: supositorios, óvulos, inhaladores, aerosoles

MARCAS FARMACÉUTICAS COMUNES:
- Multinacionales: BAYER, PFIZER, NOVARTIS, JOHNSON & JOHNSON, GSK, ABBVIE, SANOFI
- Regionales: ROEMMERS, BAGÓ, GENFAR, MK, LAFRANCOL, ECUAQUÍMICA
- Genéricos: MEDICAMENTA, GENVEN, FARMAENLACE, FARMACIAS CRUZ AZUL
- Naturales: NATURE'S BOUNTY, CENTRUM, ENSURE, GNC, HERBALIFE

EJEMPLOS DE PRODUCTOS:
- "PARACETAMOL 500mg TABLETAS" (analgésico genérico)
- "IBUPROFENO 400mg CÁPSULAS GENFAR" (antiinflamatorio con marca)
- "AMOXICILINA 500mg CÁPSULAS" (antibiótico)
- "LOSARTÁN 50mg COMPRIMIDOS ROEMMERS" (antihipertensivo)
- "CENTRUM MULTIVITAMÍNICO ADULTOS" (suplemento)
- "PROTECTOR SOLAR FACIAL FPS 50 ISDIN" (cuidado personal)
- "TERMÓMETRO DIGITAL INFRARROJO" (equipo médico)

NOTAS IMPORTANTES:
- Clientes pueden mencionar productos por nombre genérico o comercial
- Las dosis son críticas: 500mg vs 1000mg son productos diferentes
- Las presentaciones importan: jarabe infantil vs tabletas adulto
- Los clientes pueden confundir nombres de medicamentos (ej: "losartán" = "losartan")
- Muchos productos tienen varios nombres comerciales para el mismo principio activo
"""

# ============================================================
# FUNCIÓN 1: EXTRACCIÓN DE MENCIONES CON LLM
# ============================================================

def extraer_menciones_productos_llm(
    conversation: str,
    llm_caller: Any,
    config: Dict
) -> List[str]:
    """
    Extrae menciones de productos farmacéuticos de una conversación usando LLM.
    
    El LLM recibe contexto del catálogo farmacéutico y debe identificar
    qué productos/medicamentos son mencionados, ignorando ruido semántico.
    
    Args:
        conversation: Texto completo de la conversación
        llm_caller: Cliente LLM (call_llm_api function wrapper)
        config: Configuración con llm_config
    
    Returns:
        Lista de menciones detectadas (ej: ["paracetamol 500mg", "ibuprofeno jarabe"])
    """
    
    prompt_extraccion = f"""
{CONTEXTO_CATALOGO}

TAREA: Analiza la siguiente conversación de farmacia y extrae SOLO las menciones de productos/medicamentos que el cliente está solicitando, consultando o mencionando.

REGLAS CRÍTICAS:
1. ✅ INCLUIR: Medicamentos, suplementos, productos de cuidado personal mencionados explícitamente
2. ❌ IGNORAR: Charla personal, saludos, despedidas, síntomas sin mención de producto
3. ✅ SER ESPECÍFICO: Si mencionan dosis/presentación, incluirlo (ej: "paracetamol 500mg tabletas")
4. ✅ NORMALIZAR: Convertir a minúsculas, corregir errores de transcripción evidentes
5. ✅ INCLUIR VARIANTES: Si el cliente dice "losartán" o "losartan", ambos son válidos
6. ❌ NO INVENTAR: Solo extraer lo que realmente dice la conversación
7. ✅ PRINCIPIO ACTIVO: Preferir nombre genérico cuando sea claro (ej: "paracetamol" vs "Tylenol")

FORMATO DE SALIDA:
Devuelve un JSON con lista de menciones:
{{
  "menciones": [
    "descripción del producto 1",
    "descripción del producto 2"
  ],
  "tiene_productos": true/false,
  "razon": "explicación breve"
}}

CONVERSACIÓN:
```
{conversation}
```

IMPORTANTE: Si la conversación NO menciona ningún producto (solo consulta de síntomas, charla personal, etc.), devuelve:
{{
  "menciones": [],
  "tiene_productos": false,
  "razon": "conversación sin mención explícita de productos"
}}

EJEMPLOS DE MENCIONES VÁLIDAS:
- "paracetamol" (nombre genérico)
- "paracetamol 500mg" (con dosis)
- "ibuprofeno jarabe infantil" (con presentación y público objetivo)
- "losartán 50 miligramos" (variante de escritura)
- "centrum multivitamínico" (suplemento)
- "protector solar" (cuidado personal)

RESPONDE SOLO CON EL JSON, SIN TEXTO ADICIONAL.
"""

    try:
        # Llamar al LLM a través del wrapper
        logger.info("🤖 Llamando LLM para extracción de menciones de productos farmacéuticos...")
        
        # El llm_caller es la función call_llm_api
        response_content = llm_caller(prompt_extraccion, config, temperature=0.0, max_tokens=500)
        
        # Limpiar markdown si existe
        response_text = response_content.strip()
        if response_text.startswith("```json"):
            response_text = response_text.replace("```json", "").replace("```", "").strip()
        elif response_text.startswith("```"):
            response_text = response_text.replace("```", "").strip()
        
        # Parsear JSON
        resultado = json.loads(response_text)
        
        menciones = resultado.get("menciones", [])
        tiene_productos = resultado.get("tiene_productos", False)
        razon = resultado.get("razon", "")
        
        if not tiene_productos or len(menciones) == 0:
            logger.info(f"ℹ️ No se detectaron productos en conversación: {razon}")
            return []
        
        logger.info(f"✅ LLM detectó {len(menciones)} menciones: {menciones}")
        return menciones
        
    except json.JSONDecodeError as e:
        logger.error(f"❌ Error parseando JSON del LLM: {e}")
        logger.error(f"Respuesta LLM: {response_text}")
        return []
    except Exception as e:
        logger.error(f"❌ Error en extracción con LLM: {e}")
        return []


# ============================================================
# FUNCIÓN 2: BÚSQUEDA INDIVIDUAL POR MENCIÓN
# ============================================================

def buscar_productos_por_mencion(
    mencion: str,
    milvus_client: MilvusClient,
    collection_name: str,
    embed_function: callable,
    limit: int = 3,
    umbral_similitud: float = 0.60
) -> List[Dict]:
    """
    Busca productos farmacéuticos en Milvus para una mención específica.
    
    Args:
        mencion: Texto de la mención (ej: "paracetamol 500mg")
        milvus_client: Cliente de Milvus
        collection_name: Nombre de la colección (farmacia_sku)
        embed_function: Función para generar embeddings
        limit: Cantidad de resultados por mención (default: 3)
        umbral_similitud: Cosine similarity mínimo (default: 0.75)
    
    Returns:
        Lista de productos encontrados (con metadata: SKU, nombre, presentación, etc.)
    """
    try:
        logger.debug(f"🔍 Buscando productos farmacéuticos para mención: '{mencion}'")
        
        # Generar embedding de la mención específica
        embedding_result = embed_function([mencion])
        if not embedding_result or not embedding_result.get("embeddings"):
            logger.warning(f"⚠️ No se pudo generar embedding para: {mencion}")
            return []
        
        embedding = embedding_result["embeddings"][0]
        
        # Buscar en Milvus
        search_params = {"metric_type": "COSINE", "params": {"ef": 100}}
        
        results = milvus_client.search(
            collection_name=collection_name,
            data=[embedding],
            limit=limit,
            output_fields=["codigo_producto", "nombre_producto", "forma_farmaceutica", "principio_activo", "marca", "categoria_nivel_0", "estado", "texto_busqueda"],
            search_params=search_params
        )
        
        if not results or len(results) == 0:
            logger.debug(f"ℹ️ No se encontraron resultados para: '{mencion}'")
            return []
        
        # Filtrar por umbral de similitud
        productos_filtrados = []
        for hits in results:
            for hit in hits:
                distancia = hit.get("distance", 0)
                if distancia >= umbral_similitud:
                    producto = {
                        "mencion_original": mencion,
                        "codigo_producto": hit.entity.get("codigo_producto"),
                        "nombre_producto": hit.entity.get("nombre_producto"),
                        "forma_farmaceutica": hit.entity.get("forma_farmaceutica"),
                        "principio_activo": hit.entity.get("principio_activo"),
                        "marca": hit.entity.get("marca"),
                        "categoria": hit.entity.get("categoria_nivel_0"),
                        "estado": hit.entity.get("estado"),
                        "similitud": round(distancia, 3)
                    }
                    productos_filtrados.append(producto)
        
        logger.info(f"✅ Mención '{mencion}': {len(productos_filtrados)} productos (similitud >= {umbral_similitud})")
        return productos_filtrados
        
    except Exception as e:
        logger.error(f"❌ Error buscando productos para '{mencion}': {e}")
        return []


# ============================================================
# FUNCIÓN 3: RAG INTELIGENTE (ORQUESTADOR)
# ============================================================

def get_productos_rag_chunks_inteligente(
    conversation: str,
    milvus_client: MilvusClient,
    llm_caller: Any,
    embed_function: callable,
    config: Dict,
    limit_por_mencion: int = 3,
    umbral_similitud: float = 0.60
) -> str:
    """
    Recupera chunks RAG de forma inteligente usando LLM + búsqueda individual.
    
    FLUJO:
    1. LLM extrae menciones de productos farmacéuticos de la conversación
    2. Por cada mención, búsqueda individual en Milvus
    3. Agrega resultados sin duplicados (por SKU)
    4. Formatea como string para el Prompt 02
    
    Args:
        conversation: Texto completo de la conversación
        milvus_client: Cliente de Milvus conectado
        llm_caller: Función call_llm_api para extracción con LLM
        embed_function: Función para generar embeddings
        config: Config con milvus_config.collections.productos
        limit_por_mencion: Top N productos por cada mención (default: 3)
        umbral_similitud: Cosine similarity mínimo (default: 0.75)
    
    Returns:
        str: Chunks formateados para el prompt, vacío si no hay menciones
    """
    try:
        collection_config = config["milvus_config"]["collections"]["productos"]
        collection_name = collection_config["name"]
        
        logger.info("=" * 80)
        logger.info("🚀 RAG INTELIGENTE FARMAMIA - Iniciando extracción de productos")
        logger.info("=" * 80)
        
        # PASO 1: Extraer menciones con LLM
        menciones = extraer_menciones_productos_llm(
            conversation=conversation,
            llm_caller=llm_caller,
            config=config
        )
        
        if not menciones or len(menciones) == 0:
            logger.info("ℹ️ No se detectaron menciones de productos farmacéuticos. RAG vacío.")
            return ""
        
        logger.info(f"📋 Menciones detectadas: {len(menciones)}")
        for i, m in enumerate(menciones, 1):
            logger.info(f"   {i}. '{m}'")
        
        # PASO 2: Buscar en Milvus por cada mención
        logger.info(f"\n🔍 Iniciando búsqueda individual en Milvus (umbral: {umbral_similitud})...")
        
        productos_agregados = []
        for mencion in menciones:
            resultados = buscar_productos_por_mencion(
                mencion=mencion,
                milvus_client=milvus_client,
                collection_name=collection_name,
                embed_function=embed_function,
                limit=limit_por_mencion,
                umbral_similitud=umbral_similitud
            )
            productos_agregados.extend(resultados)
        
        if not productos_agregados:
            logger.warning("⚠️ No se encontraron productos en Milvus para las menciones detectadas")
            return ""
        
        # PASO 3: Eliminar duplicados (por codigo_producto)
        productos_unicos = {}
        for producto in productos_agregados:
            codigo = producto.get("codigo_producto")
            if codigo and codigo not in productos_unicos:
                productos_unicos[codigo] = producto
            elif codigo and productos_unicos[codigo]["similitud"] < producto["similitud"]:
                # Mantener el de mayor similitud
                productos_unicos[codigo] = producto
        
        logger.info(f"\n✅ Total productos únicos encontrados: {len(productos_unicos)}")
        
        # PASO 4: Formatear como string para Prompt 02
        chunks_formateados = []
        for producto in sorted(productos_unicos.values(), key=lambda x: x["similitud"], reverse=True):
            chunk_text = f"""
─────────────────────────────────────────────
MENCIÓN: {producto['mencion_original']}
CÓDIGO: {producto['codigo_producto']}
NOMBRE: {producto['nombre_producto']}
FORMA FARMACÉUTICA: {producto['forma_farmaceutica'] or 'N/A'}
PRINCIPIO ACTIVO: {producto['principio_activo'] or 'N/A'}
MARCA: {producto['marca'] or 'N/A'}
CATEGORÍA: {producto['categoria'] or 'N/A'}
ESTADO: {producto['estado'] or 'N/A'}
SIMILITUD: {producto['similitud']} (cosine)
─────────────────────────────────────────────"""
            chunks_formateados.append(chunk_text)
        
        resultado_final = "\n".join(chunks_formateados)
        
        logger.info(f"\n📦 Chunks RAG generados: {len(chunks_formateados)} productos farmacéuticos")
        logger.info("=" * 80)
        
        return resultado_final
        
    except Exception as e:
        logger.error(f"❌ Error crítico en get_productos_rag_chunks_inteligente: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return ""


# ============================================================
# FUNCIÓN 4: WRAPPER PARA COMPATIBILIDAD CON CÓDIGO EXISTENTE
# ============================================================

def get_productos_rag_chunks_fallback_solo_llm(
    conversation: str,
    llm_caller: Any,
    config: Dict
) -> str:
    """
    Fallback cuando Milvus NO está disponible.
    
    Usa SOLO el LLM para extraer menciones de productos y retornarlas
    en un formato útil para el Prompt 02, sin necesidad de vectorización.
    
    Args:
        conversation: Texto de la conversación
        llm_caller: Función call_llm_api
        config: Configuración
    
    Returns:
        Chunks formateados con productos detectados (sin metadata de catálogo)
    """
    try:
        logger.warning("⚠️ MILVUS NO DISPONIBLE - Usando fallback solo LLM")
        logger.info("🤖 Extrayendo productos con LLM (sin validación de catálogo)...")
        
        # Extraer menciones con LLM
        menciones = extraer_menciones_productos_llm(
            conversation=conversation,
            llm_caller=llm_caller,
            config=config
        )
        
        if not menciones or len(menciones) == 0:
            logger.info("ℹ️ No se detectaron productos en la conversación")
            return ""
        
        logger.info(f"✅ LLM detectó {len(menciones)} productos (sin validación de catálogo)")
        
        # Formatear como chunks RAG (sin metadata de catálogo)
        chunks_formateados = []
        for i, mencion in enumerate(menciones, 1):
            chunk_text = f"""
─────────────────────────────────────────────
PRODUCTO DETECTADO #{i}: {mencion}
CÓDIGO: N/A (Milvus no disponible)
NOMBRE: {mencion}
FORMA FARMACÉUTICA: N/A
PRINCIPIO ACTIVO: N/A
MARCA: N/A
CATEGORÍA: N/A
ESTADO: N/A
NOTA: Detectado por LLM sin validación de catálogo
─────────────────────────────────────────────"""
            chunks_formateados.append(chunk_text)
        
        resultado = "\n".join(chunks_formateados)
        logger.info(f"📦 Chunks RAG fallback generados: {len(menciones)} productos")
        
        return resultado
        
    except Exception as e:
        logger.error(f"❌ Error en fallback solo LLM: {e}")
        return ""


def get_productos_rag_chunks_wrapper(
    text: str,
    milvus_client: MilvusClient,
    llm_caller: Any,
    embed_function: callable,
    config: Dict,
    usar_modo_inteligente: bool = True
) -> str:
    """
    Wrapper que decide si usar modo inteligente, fallback simple o fallback solo LLM.
    
    MODOS:
    1. Modo completo: LLM + Milvus (si milvus_client está disponible)
    2. Fallback solo LLM: Solo extracción con LLM (si Milvus no disponible)
    
    Args:
        text: Conversación
        milvus_client: Cliente Milvus (puede ser None)
        llm_caller: Función call_llm_api
        embed_function: Función de embeddings (puede ser None)
        config: Configuración
        usar_modo_inteligente: Si True, usa extracción LLM
    
    Returns:
        Chunks RAG formateados
    """
    # Verificar si Milvus está disponible
    milvus_disponible = False
    if milvus_client is not None:
        try:
            # Intentar listar colecciones como health check
            milvus_client.list_collections()
            milvus_disponible = True
        except Exception as e:
            logger.warning(f"⚠️ Milvus no disponible: {e}")
            milvus_disponible = False
    
    if milvus_disponible and usar_modo_inteligente:
        # Modo completo: LLM + Milvus
        try:
            return get_productos_rag_chunks_inteligente(
                conversation=text,
                milvus_client=milvus_client,
                llm_caller=llm_caller,
                embed_function=embed_function,
                config=config,
                limit_por_mencion=3,
                umbral_similitud=0.60
            )
        except Exception as e:
            logger.error(f"❌ Error en modo inteligente, usando fallback solo LLM: {e}")
            # Si falla Milvus, usar fallback solo LLM
            return get_productos_rag_chunks_fallback_solo_llm(
                conversation=text,
                llm_caller=llm_caller,
                config=config
            )
    else:
        # Fallback solo LLM (sin Milvus)
        logger.info("🔄 Modo fallback activado: Solo LLM (sin validación de catálogo)")
        return get_productos_rag_chunks_fallback_solo_llm(
            conversation=text,
            llm_caller=llm_caller,
            config=config
        )
