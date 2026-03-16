"""
Router para el servicio de cliente Farmamia.

Este router maneja todos los endpoints relacionados con:
- Gestión de clientes, agencias, puntos y micrófonos
- Transcripciones y análisis de conversaciones farmacéuticas
- Dashboards generales y semánticos
- KPIs específicos de Farmamia
- Categorías de análisis (9 categorías)
- Gráficos y visualizaciones (18 gráficos en 9 categorías)
- Operadores (farmacéuticos) y coordinadores (supervisores)

Farmamia analiza conversaciones en farmacias para evaluar:
- Disponibilidad de productos farmacéuticos
- Resolución de necesidades del cliente
- Tipos de interacción (venta, consulta, mixta)
- Ventas perdidas y sus causas
- Efectividad de cross-selling
- Promociones y ofertas mencionadas
- Satisfacción del cliente
- Quejas y reclamos
- Cumplimiento del protocolo de atención farmacéutica
"""
import logging
import base64
import requests
from requests.auth import HTTPBasicAuth
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)
from typing import Optional

from app.services.auth_service.models import AuthorizedUser
from app.services.auth_service.self_auth import SelfAuthUserService
from app.services.auth_service.auth_middleware import MultipleAuthSchemes

from .database import DatabaseManager
from .services import ClientService, TranscriptionService
from .dashboard_services import DashboardService, SemanticDashboardService, KPIDashboardService
from .chart_services import ChartService
from .categorias_service import CategoriasService
from .operadores_service import OperadoresService
from .validators import ValidationError, ObjectIdValidator, ClientValidator
from app.utils.config import settings
from .chart_models import (
    ChartsListResponse, ChartResponse, ChartsCategoriesResponse,
    ChartFiltersAvailable, ChartStatsResponse
)
from .categorias_models import CategoriasListResponse
from .operadores_models import (
    OperadoresListResponse, CoordinadoresListResponse, OperadoresStatsResponse
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Client Service"])


def get_database_manager(
    authorized_user: AuthorizedUser = Depends(MultipleAuthSchemes())
) -> DatabaseManager:
    """Dependency to get database manager."""
    logger.info(f"[get_database_manager] Iniciando conexión a DB...")
    try:
        db_manager = DatabaseManager()
        logger.info(f"[get_database_manager] DatabaseManager creado, conectando...")
        db_manager.connect(authorized_user)
        logger.info(f"[get_database_manager] Conexión exitosa a DB")
        return db_manager
    except Exception as e:
        logger.error(f"[get_database_manager] Error al conectar: {str(e)}", exc_info=True)
        raise


@router.post("/farmamia")
async def initialize_database(
    authorized_user: AuthorizedUser = Depends(SelfAuthUserService.get_auth_user)
):
    """
    Endpoint de inicialización del servicio Farmamia.
    
    Verifica que el servicio esté activo y la base de datos conectada.
    No requiere parámetros adicionales.
    """
    return {"ok": "Todo está ok"}


@router.get("/clientes")
async def get_client_data(
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Obtiene los datos del cliente Farmamia autenticado.
    
    Args:
        client_id: UUID o username del cliente Farmamia
        
    Returns:
        Datos del cliente incluyendo nombre y configuración
        
    Example:
        GET /clientes?client_id=farmamia-uuid
    """
    logger.info(f"[GET /clientes] Solicitando datos del cliente: {client_id}")
    try:
        with db_manager:
            db = db_manager._db
            logger.info(f"[GET /clientes] Base de datos conectada: {db.name}")
            client_service = ClientService(db)
            result = client_service.get_client_data(client_id)
            logger.info(f"[GET /clientes] Datos obtenidos exitosamente para: {client_id}")
            return result
    except ValidationError as e:
        logger.error(f"[GET /clientes] Error de validación: {str(e)}")
        raise e
    except Exception as e:
        logger.error(f"[GET /clientes] Error inesperado: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error al obtener datos del cliente: {str(e)}")


@router.get("/agencias")
async def get_agencias(
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Lista todas las sucursales de farmacias (agencias) asociadas al cliente.
    
    Args:
        client_id: UUID del cliente Farmamia
        
    Returns:
        Lista de agencias (sucursales) con ID y nombre
        
    Example:
        GET /agencias?client_id=farmamia-uuid
    """
    logger.info(f"[GET /agencias] Solicitando agencias para cliente: {client_id}")
    try:
        with db_manager:
            db = db_manager._db
            logger.info(f"[GET /agencias] DB conectada: {db.name}")
            client_service = ClientService(db)
            return client_service.get_agencies(client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting agencies: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener agencias: {str(e)}")


@router.get("/agencias/{agencia_id}/puntos")
async def get_puntos_agencia(
    agencia_id: str,
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Lista los puntos de venta (mostradores de farmacia) asociados a una sucursal específica.
    
    Args:
        agencia_id: ID de la agencia (sucursal de farmacia)
        client_id: UUID del cliente Farmamia
        
    Returns:
        Lista de puntos de venta dentro de la sucursal
        
    Example:
        GET /agencias/AG001/puntos?client_id=farmamia-uuid
    """
    try:
        with db_manager:
            db = db_manager._db
            client_service = ClientService(db)
            return client_service.get_points_by_agency(agencia_id, client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting points: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener puntos: {str(e)}")


@router.get("/agencias/{agencia_id}/puntos/{punto_id}/microphonos")
async def get_microphones_punto(
    agencia_id: str,
    punto_id: str,
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Lista los micrófonos de grabación asociados a un punto de venta específico.
    
    Los micrófonos capturan las conversaciones entre farmacéuticos y clientes
    en el mostrador de la farmacia.
    
    Args:
        agencia_id: ID de la agencia (sucursal)
        punto_id: ID del punto de venta (mostrador)
        client_id: UUID del cliente Farmamia
        
    Returns:
        Lista de micrófonos con serial number, modelo y estado
        
    Example:
        GET /agencias/AG001/puntos/PT001/microphonos?client_id=farmamia-uuid
    """
    try:
        with db_manager:
            db = db_manager._db
            client_service = ClientService(db)
            return client_service.get_microphones_by_point(agencia_id, punto_id, client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting microphones: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener micrófonos: {str(e)}")


@router.get("/puntos/{punto_id}/grabaciones")
async def get_recordings_punto(
    punto_id: str,
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Lista las grabaciones de un punto específico."""
    try:
        with db_manager:
            db = db_manager._db
            client_service = ClientService(db)
            return client_service.get_recordings_by_point(punto_id, client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting recordings: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener grabaciones: {str(e)}")


@router.get("/grabaciones/{grabacion_id}/conversaciones")
async def get_conversations_grabacion(
    grabacion_id: str,
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Lista las conversaciones (transcripciones) de una grabación específica."""
    try:
        with db_manager:
            db = db_manager._db
            client_service = ClientService(db)
            return client_service.get_conversations_by_recording(grabacion_id, client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting conversations: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener conversaciones: {str(e)}")


@router.get("/conversaciones/{conversacion_id}/analisis")
async def get_analysis_conversacion(
    conversacion_id: str,
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Obtiene el análisis completo de una conversación farmacéutica específica.
    
    El análisis incluye:
    - Disponibilidad de productos solicitados
    - Resolución de necesidades del cliente
    - Tipo de interacción (venta/consulta/mixta)
    - Ventas perdidas y sus motivos
    - Efectividad de cross-selling
    - Promociones mencionadas
    - Sentimientos del cliente y farmacéutico
    - Quejas o reclamos detectados
    - Cumplimiento del protocolo farmacéutico (score 0-100)
    
    Args:
        conversacion_id: ID de la conversación
        client_id: UUID del cliente Farmamia
        
    Returns:
        Objeto completo de análisis con todas las categorías evaluadas
        
    Example:
        GET /conversaciones/conv-123/analisis?client_id=farmamia-uuid
    """
    try:
        with db_manager:
            db = db_manager._db
            client_service = ClientService(db)
            return client_service.get_analysis_by_conversation(conversacion_id, client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener análisis: {str(e)}")


@router.get("/transcripciones")
async def get_transcripciones(
    client_id: str = Query(..., description="ID del cliente"),
    agencia_id: Optional[str] = Query(None, description="ID de la agencia (opcional)"),
    punto_id: Optional[str] = Query(None, description="ID del punto (opcional)"),
    microphone_id: Optional[str] = Query(None, description="ID del micrófono (opcional)"),
    fecha_inicio: Optional[str] = Query(None, description="Fecha inicio YYYY-MM-DD (opcional)"),
    fecha_fin: Optional[str] = Query(None, description="Fecha fin YYYY-MM-DD (opcional)"),
    limit: int = Query(50, description="Límite de resultados"),
    offset: int = Query(0, description="Desplazamiento para paginación"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Lista conversaciones farmacéuticas transcritas con filtros opcionales.
    
    Cada transcripción incluye:
    - Identificación (agencia, punto, fecha, hora)
    - Farmacéutico y supervisor asociados
    - Productos farmacéuticos mencionados (keywords)
    - Sentimiento del cliente
    - Score de protocolo farmacéutico
    - Duración de la conversación
    
    Args:
        client_id: UUID del cliente Farmamia (requerido)
        agencia_id: Filtrar por sucursal específica (opcional)
        punto_id: Filtrar por punto de venta específico (opcional)
        microphone_id: Filtrar por micrófono específico (opcional)
        fecha_inicio: Fecha inicio del rango YYYY-MM-DD (opcional)
        fecha_fin: Fecha fin del rango YYYY-MM-DD (opcional)
        limit: Número máximo de resultados (default 50)
        offset: Desplazamiento para paginación (default 0)
        
    Returns:
        Lista de transcripciones ordenadas de más reciente a más antigua
        
    Example:
        GET /transcripciones?client_id=farmamia-uuid&fecha_inicio=2025-11-01&fecha_fin=2025-11-30&limit=100
    """
    try:
        with db_manager:
            db = db_manager._db
            transcription_service = TranscriptionService(db)
            return transcription_service.get_transcriptions(
                client_id=client_id,
                agencia_id=agencia_id,
                punto_id=punto_id,
                microphone_id=microphone_id,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                limit=limit,
                offset=offset
            )
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting transcriptions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener transcripciones: {str(e)}")


@router.get("/decrypt")
async def decrypt_conversation(
    client_id: str = Query(..., description="UUID del cliente"),
    transcriptionId: str = Query(..., description="ID de la transcripción (ObjectId)"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Desencripta una conversación farmacéutica usando el servicio externo EAAS.
    
    Las conversaciones entre farmacéuticos y clientes se almacenan encriptadas
    por privacidad y cumplimiento normativo. Este endpoint permite desencriptarlas
    para visualización o análisis detallado.
    
    Proceso:
    1. Valida el cliente y la transcripción
    2. Extrae `encrypted_conversation` del documento en `conversations`
    3. Llama al servicio EAAS de decrypt con Basic Auth
    4. Decodifica el resultado base64 y retorna el texto desencriptado
    
    Args:
        client_id: UUID del cliente Farmamia
        transcriptionId: ObjectId de la transcripción en MongoDB
        
    Returns:
        Objeto con el texto desencriptado de la conversación
        
    Example:
        GET /decrypt?client_id=farmamia-uuid&transcriptionId=507f1f77bcf86cd799439011
    """
    try:
        with db_manager:
            db = db_manager._db

            # Validar cliente y obtener ObjectId
            from .database import ClientRepository
            repository = ClientRepository(db)
            client_doc = repository.get_client_by_uuid(client_id, {"_id": 1})
            ClientValidator.validate_client_exists(client_doc, client_id)

            # Validar ObjectId de la transcripción y obtener conversación del cliente
            conv_oid = ObjectIdValidator.validate(transcriptionId, "transcriptionId")
            conversation = db.conversations.find_one(
                {"_id": conv_oid, "clientId": client_doc["_id"]},
                {"_id": 1, "encrypted_conversation": 1}
            )
            ClientValidator.validate_conversation_exists(conversation, transcriptionId)

            encrypted_value = conversation.get("encrypted_conversation")
            if not encrypted_value:
                raise ValidationError("La conversación no tiene encrypted_conversation")

            # Si viene como objeto { encrypted_data, ... } usar el campo, si es string usarlo directo
            if isinstance(encrypted_value, dict):
                encrypted_data_str = encrypted_value.get("encrypted_data")
            else:
                encrypted_data_str = encrypted_value

            if not encrypted_data_str or not isinstance(encrypted_data_str, str):
                raise ValidationError("encrypted_conversation no tiene un encrypted_data válido")

            # Llamar servicio externo de decrypt (parametrizado por env)
            base = settings.decrypt_service_host.rstrip('/')
            route = settings.decrypt_service_route.lstrip('/')
            url_decrypt = f"{base}/{route}"
            headers_decrypt = {
                "accept": "application/json",
                "Content-Type": "application/json"
            }
            payload_decrypt = {
                "encrypted_data": encrypted_data_str,
                "clientUUID": client_id
            }
            # Usar credenciales desde variables de entorno o configuración
            username_decrypt = settings.decrypt_service_user if hasattr(settings, 'decrypt_service_user') else "bodega"
            password_decrypt = settings.decrypt_service_password if hasattr(settings, 'decrypt_service_password') else "bodega*2025"

            response_decrypt = requests.post(
                url_decrypt,
                headers=headers_decrypt,
                json=payload_decrypt,
                auth=HTTPBasicAuth(username_decrypt, password_decrypt),
                timeout=30
            )

            # Intentar parsear JSON y decodificar base64
            try:
                response_decrypt_json = response_decrypt.json()
            except ValueError:
                raise HTTPException(status_code=502, detail=f"Respuesta inválida del servicio de decrypt: {response_decrypt.text}")

            decrypted_b64 = response_decrypt_json.get("decrypted_data", "")
            if not decrypted_b64:
                raise HTTPException(status_code=502, detail="Servicio de decrypt no retornó decrypted_data")

            try:
                conversation_decrypted_bytes = base64.b64decode(decrypted_b64)
                conversation_decrypted = conversation_decrypted_bytes.decode("utf-8", errors="replace")
            except Exception as ex:
                raise HTTPException(status_code=502, detail=f"Error decodificando decrypted_data: {str(ex)}")

            return {
                "cliente_id": client_id,
                "transcripcion_id": transcriptionId,
                "decrypted_text": conversation_decrypted
            }

    except ValidationError as e:
        raise e
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error en la petición al servicio de decrypt: {str(e)}")
    except Exception as e:
        logger.error(f"Error decrypting conversation: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al desencriptar conversación: {str(e)}")


@router.get("/dashboard/general")
async def get_dashboard_general(
    client_id: str = Query(..., description="ID del cliente"),
    fecha_inicio: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    fecha_fin: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    agencia_id: Optional[str] = Query(None, description="ID de la agencia (opcional)"),
    punto_id: Optional[str] = Query(None, description="ID del punto (opcional)"),
    microphone_id: Optional[str] = Query(None, description="ID del micrófono (opcional)"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Devuelve resumen jerárquico por cliente → agencia → punto → micrófono → mes → día."""
    logger.info(f"[GET /dashboard/general] Params: client={client_id}, fecha_inicio={fecha_inicio}, fecha_fin={fecha_fin}")
    try:
        with db_manager:
            db = db_manager._db
            logger.info(f"[GET /dashboard/general] DB conectada: {db.name}")
            dashboard_service = DashboardService(db)
            result = dashboard_service.get_general_dashboard(
                client_id=client_id,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                agencia_id=agencia_id,
                punto_id=punto_id,
                microphone_id=microphone_id
            )
            logger.info(f"[GET /dashboard/general] Dashboard generado exitosamente")
            return result
    except ValidationError as e:
        logger.error(f"[GET /dashboard/general] Error de validación: {str(e)}")
        raise e
    except Exception as e:
        logger.error(f"[GET /dashboard/general] Error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error al obtener dashboard general: {str(e)}")


@router.get("/dashboard/flexible")
async def get_dashboard_flexible(
    client_id: str = Query(..., description="ID del cliente"),
    fecha_inicio: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    fecha_fin: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    agencia_id: Optional[str] = Query(None, description="ID de la agencia (opcional)"),
    punto_id: Optional[str] = Query(None, description="ID del punto (opcional)"),
    microphone_id: Optional[str] = Query(None, description="ID del micrófono (opcional)"),
    include_agencies: bool = Query(True, description="Incluir nivel de agencias"),
    include_points: bool = Query(True, description="Incluir nivel de puntos"),
    include_microphones: bool = Query(True, description="Incluir nivel de micrófonos"),
    include_months: bool = Query(True, description="Incluir desglose temporal por meses"),
    include_days: bool = Query(True, description="Incluir desglose temporal por días"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Dashboard con control de nivel de detalle en la respuesta jerárquica."""
    try:
        with db_manager:
            db = db_manager._db
            dashboard_service = DashboardService(db)
            return dashboard_service.get_flexible_dashboard(
                client_id=client_id,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                agencia_id=agencia_id,
                punto_id=punto_id,
                microphone_id=microphone_id,
                include_agencies=include_agencies,
                include_points=include_points,
                include_microphones=include_microphones,
                include_months=include_months,
                include_days=include_days
            )
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting flexible dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener dashboard flexible: {str(e)}")


@router.get("/dashboard/semantico")
async def get_dashboard_semantico(
    client_id: str = Query(..., description="ID del cliente"),
    fecha_inicio: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    fecha_fin: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    agencia_id: Optional[str] = Query(None, description="ID de la agencia (opcional)"),
    punto_id: Optional[str] = Query(None, description="ID del punto (opcional)"),
    microphone_id: Optional[str] = Query(None, description="ID del micrófono (opcional)"),
    operador: Optional[str] = Query(None, description="Nombre del farmacéutico (opcional)"),
    coordinador: Optional[str] = Query(None, description="Nombre del supervisor (opcional)"),
    categoria: Optional[str] = Query(None, description="Búsqueda en análisis (productos, quejas, promociones, etc.)"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Dashboard semántico completamente rediseñado usando directamente la colección analyses."""
    try:
        with db_manager:
            db = db_manager._db
            semantic_service = SemanticDashboardService(db)
            return semantic_service.get_semantic_dashboard(
                client_id=client_id,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                agencia_id=agencia_id,
                punto_id=punto_id,
                microphone_id=microphone_id,
                operador=operador,
                coordinador=coordinador,
                categoria=categoria
            )
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting semantic dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener dashboard semántico: {str(e)}")


@router.get("/kpi")
async def get_kpi_dashboard(
    cliente_id: str = Query(..., alias="client_id", description="ID del cliente (UUID)"),
    fecha_inicio: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    fecha_fin: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    agencia_id: Optional[str] = Query(None, description="ID de la agencia (opcional)"),
    punto_id: Optional[str] = Query(None, description="ID del punto (opcional)"),
    operador: Optional[str] = Query(None, description="Nombre del operador (opcional)"),
    coordinador: Optional[str] = Query(None, description="Nombre del coordinador (opcional)"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Devuelve los 4 KPIs principales de Farmamia con deltas respecto al período anterior.
    
    KPIs de Farmamia:
    1. Volumen de Conversaciones - Total de interacciones cliente-farmacéutico
    2. Mayor Producto Venta Perdida - Producto con más frecuencia de venta perdida (TOP 3)
    3. Sentimiento General del Cliente - Distribución de sentimientos (positivo/neutral/negativo)
    4. Promedio Media Protocolo - Score promedio de cumplimiento de protocolo (0-100)
    
    Los deltas se calculan automáticamente comparando con un período anterior de la misma duración.
    
    Args:
        client_id: UUID del cliente Farmamia
        fecha_inicio: Fecha inicio del período (YYYY-MM-DD)
        fecha_fin: Fecha fin del período (YYYY-MM-DD)
        
    Returns:
        Dashboard con los 4 KPIs y sus deltas vs período anterior
        
    Example:
        GET /kpi?client_id=farmamia-uuid&fecha_inicio=2025-11-01&fecha_fin=2025-11-30
    """
    try:
        with db_manager:
            db = db_manager._db
            kpi_service = KPIDashboardService(db)
            return kpi_service.get_kpi_dashboard(
                client_id=cliente_id,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                agencia_id=agencia_id,
                punto_id=punto_id,
                operador=operador,
                coordinador=coordinador
            )
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting KPI dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener KPI dashboard: {str(e)}")


@router.get("/categorias", response_model=CategoriasListResponse)
async def get_categorias():
    """
    Devuelve las 9 categorías de análisis farmacéutico en el orden oficial.
    
    Categorías de Farmamia:
    1. Disponibilidad de Productos - Análisis de inventario y productos farmacéuticos solicitados
    2. Resolución de Necesidades - Evaluación de si las necesidades del cliente fueron resueltas
    3. Tipo de Interacción - Clasificación: venta, consulta, mixta o venta perdida
    4. Ventas Perdidas - Identificación y análisis de conversaciones sin venta
    5. Cross-Selling - Efectividad de venta cruzada de productos adicionales
    6. Promociones y Ofertas - Análisis de menciones de promociones (proactivas/reactivas)
    7. Satisfacción del Cliente - Medición de sentimientos y frases clave positivas/negativas
    8. Quejas y Reclamos - Detección y clasificación de quejas por categoría y severidad
    9. Cumplimiento de Protocolo - Evaluación del protocolo de atención farmacéutica (score 0-100)
    
    Estas categorías son estáticas y se usan para organizar gráficos y métricas.
    
    Returns:
        Lista de 9 categorías con orden, nombre, código y descripción
        
    Example:
        GET /categorias
    """
    try:
        categorias = CategoriasService.get_all_categorias()
        
        return CategoriasListResponse(
            success=True,
            total=len(categorias),
            categorias=categorias
        )
    except Exception as e:
        logger.error(f"Error getting categorias: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener categorías: {str(e)}")


@router.get("/operadores", response_model=OperadoresListResponse)
async def get_operadores(
    client_id: str = Query(..., description="ID del cliente"),
    coordinador: Optional[str] = Query(None, description="Filtrar por coordinador/supervisor"),
    fecha_inicio: Optional[str] = Query(None, description="Fecha inicio YYYY-MM-DD (filtros dinámicos)"),
    fecha_fin: Optional[str] = Query(None, description="Fecha fin YYYY-MM-DD (filtros dinámicos)"),
    estado: str = Query("activo", description="Filtrar por estado (activo/inactivo/todos)"),
    search: Optional[str] = Query(None, description="Búsqueda por nombre"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Devuelve la lista de farmacéuticos (operadores) con filtros opcionales.
    
    Los farmacéuticos son los agentes que atienden a clientes en el mostrador
    de la farmacia. Son supervisados por coordinadores.
    
    FILTROS DINÁMICOS (NUEVO):
    Si se proporcionan fecha_inicio y fecha_fin, devuelve SOLO operadores
    con datos reales en ese período (consulta analyses).
    
    Si NO se proporcionan fechas, devuelve todos los operadores registrados
    (consulta colección maestra - comportamiento original).
    
    Filtros disponibles:
    - coordinador: Nombre del supervisor/coordinador
    - fecha_inicio: YYYY-MM-DD (opcional, activa filtros dinámicos)
    - fecha_fin: YYYY-MM-DD (opcional, activa filtros dinámicos)
    - estado: activo/inactivo/todos (default: activo, solo sin fechas)
    - search: Búsqueda por nombre (parcial, case-insensitive, solo sin fechas)
    
    Los farmacéuticos se ordenan alfabéticamente por nombre.
    
    Args:
        client_id: UUID del cliente
        coordinador: Filtrar por supervisor específico (opcional)
        fecha_inicio: Fecha inicio para filtros dinámicos (opcional)
        fecha_fin: Fecha fin para filtros dinámicos (opcional)
        estado: Estado del farmacéutico (activo/inactivo/todos)
        search: Búsqueda por nombre parcial (opcional)
        
    Returns:
        Lista de farmacéuticos con estadísticas
        
    Example:
        GET /operadores?estado=activo&coordinador=Supervisor%20Principal
        GET /operadores?fecha_inicio=2025-11-01&fecha_fin=2025-11-30
    """
    logger.info(f"[GET /operadores] Filtros: coordinador={coordinador}, fechas={fecha_inicio} a {fecha_fin}, estado={estado}, search={search}")
    try:
        with db_manager:
            db = db_manager._db
            logger.info(f"[GET /operadores] DB conectada: {db.name}")
            operadores_service = OperadoresService(db)
            
            # Si hay filtros de fecha, usar método dinámico (analyses)
            if fecha_inicio and fecha_fin:
                logger.info(f"[GET /operadores] Usando filtros dinámicos desde analyses")
                operadores = operadores_service.get_operadores_from_analyses(
                    client_id=client_id,
                    coordinador=coordinador,
                    fecha_inicio=fecha_inicio,
                    fecha_fin=fecha_fin
                )
            else:
                # Sin fechas, usar método original (colección maestra)
                logger.info(f"[GET /operadores] Usando colección maestra")
                operadores = operadores_service.get_all_operadores(
                    client_id=client_id,
                    coordinador=coordinador,
                    estado=estado,
                    search=search
                )
            
            logger.info(f"[GET /operadores] Encontrados {len(operadores)} operadores")
            return OperadoresListResponse(
                success=True,
                total=len(operadores),
                operadores=operadores
            )
    except Exception as e:
        logger.error(f"[GET /operadores] Error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error al obtener operadores: {str(e)}")


@router.get("/coordinadores", response_model=CoordinadoresListResponse)
async def get_coordinadores(
    client_id: str = Query(..., description="ID del cliente"),
    fecha_inicio: Optional[str] = Query(None, description="Fecha inicio YYYY-MM-DD (filtros dinámicos)"),
    fecha_fin: Optional[str] = Query(None, description="Fecha fin YYYY-MM-DD (filtros dinámicos)"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Devuelve la lista de coordinadores con sus operadores asignados.
    
    FILTROS DINÁMICOS (NUEVO):
    Si se proporcionan fecha_inicio y fecha_fin, devuelve SOLO coordinadores
    con datos reales en ese período (consulta analyses).
    
    Si NO se proporcionan fechas, devuelve todos los coordinadores registrados
    (consulta colección maestra - comportamiento original).
    
    Útil para:
    - Mostrar jerarquía coordinador → operadores
    - Filtros en cascada en el dashboard
    - Estadísticas por coordinador
    
    Args:
        client_id: UUID del cliente
        fecha_inicio: Fecha inicio para filtros dinámicos (opcional)
        fecha_fin: Fecha fin para filtros dinámicos (opcional)
    
    Returns:
        Lista de coordinadores con sus operadores asignados
    
    Example:
        GET /coordinadores?client_id=xxx
        GET /coordinadores?client_id=xxx&fecha_inicio=2025-11-01&fecha_fin=2025-11-30
    """
    logger.info(f"[GET /coordinadores] client_id={client_id}, fechas={fecha_inicio} a {fecha_fin}")
    try:
        with db_manager:
            db = db_manager._db
            operadores_service = OperadoresService(db)
            
            # Si hay filtros de fecha, usar método dinámico (analyses)
            if fecha_inicio and fecha_fin:
                logger.info(f"[GET /coordinadores] Usando filtros dinámicos desde analyses")
                coordinadores = operadores_service.get_coordinadores_from_analyses(
                    client_id=client_id,
                    fecha_inicio=fecha_inicio,
                    fecha_fin=fecha_fin
                )
            else:
                # Sin fechas, usar método original (colección maestra)
                logger.info(f"[GET /coordinadores] Usando colección maestra")
                coordinadores = operadores_service.get_coordinadores_list()
            
            logger.info(f"[GET /coordinadores] Encontrados {len(coordinadores)} coordinadores")
            return CoordinadoresListResponse(
                success=True,
                total=len(coordinadores),
                coordinadores=coordinadores
            )
    except Exception as e:
        logger.error(f"Error getting coordinadores: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener coordinadores: {str(e)}")


@router.get("/operadores/stats", response_model=OperadoresStatsResponse)
async def get_operadores_stats(
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Devuelve estadísticas generales de operadores y coordinadores.
    
    Incluye:
    - Total de operadores
    - Total de coordinadores
    - Operadores activos/inactivos
    - Distribución por coordinador
    """
    try:
        with db_manager:
            db = db_manager._db
            operadores_service = OperadoresService(db)
            
            stats = operadores_service.get_operadores_stats()
            
            return OperadoresStatsResponse(
                success=True,
                **stats
            )
    except Exception as e:
        logger.error(f"Error getting operadores stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener estadísticas de operadores: {str(e)}")


# ===============================================================
# ENDPOINTS DE GRÁFICOS APEXCHARTS
# ===============================================================

@router.get("/charts")
async def get_charts(
    client_id: str = Query(..., description="ID del cliente"),
    category: Optional[str] = Query(None, description="Categoría de gráfico"),
    chart_type: Optional[str] = Query(None, description="Tipo de gráfico"),
    agencia_id: Optional[str] = Query(None, description="ID de la agencia"),
    punto_id: Optional[str] = Query(None, description="ID del punto"),
    fecha_inicio: Optional[str] = Query(None, description="Fecha de inicio (YYYY-MM-DD)"),
    fecha_fin: Optional[str] = Query(None, description="Fecha de fin (YYYY-MM-DD)"),
    operador: Optional[str] = Query(None, description="Nombre del operador (opcional)"),
    coordinador: Optional[str] = Query(None, description="Nombre del coordinador (opcional)"),
    periodo: Optional[str] = Query(None, description="Periodo predefinido"),
    limit: int = Query(50, description="Límite de resultados"),
    offset: int = Query(0, description="Offset para paginación"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Lista gráficos ApexCharts con filtros avanzados."""
    logger.info(f"[GET /charts] client_id={client_id}, category={category}, limit={limit}")
    try:
        with db_manager:
            db = db_manager._db
            logger.info(f"[GET /charts] DB conectada: {db.name}")
            chart_service = ChartService(db)
            logger.info(f"[GET /charts] ChartService iniciado, llamando get_charts...")
            result = await chart_service.get_charts(
                client_id=client_id,
                category=category,
                chart_type=chart_type,
                agencia_id=agencia_id,
                punto_id=punto_id,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                operador=operador,
                coordinador=coordinador,
                periodo=periodo,
                limit=limit,
                offset=offset
            )
            logger.info(f"[GET /charts] Charts obtenidos exitosamente")
            return result
    except ValidationError as e:
        logger.error(f"[GET /charts] ValidationError: {str(e)}")
        raise e
    except Exception as e:
        logger.error(f"[GET /charts] Error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error al obtener gráficos: {str(e)}")


@router.get("/charts/{chart_uuid}")
async def get_chart_by_uuid(
    chart_uuid: str,
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Obtiene un gráfico específico por su UUID."""
    try:
        with db_manager:
            db = db_manager._db
            chart_service = ChartService(db)
            result = await chart_service.get_chart_by_uuid(chart_uuid, client_id)
            if not result:
                return {"error": f"Gráfico no encontrado: {chart_uuid}"}
            return result
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting chart by UUID: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener gráfico: {str(e)}")


@router.get("/charts/by-category")
async def get_charts_by_category(
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Obtiene gráficos agrupados por categoría para un cliente."""
    try:
        with db_manager:
            db = db_manager._db
            chart_service = ChartService(db)
            return await chart_service.get_charts_by_category(client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting charts by category: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener gráficos por categoría: {str(e)}")


@router.get("/charts/filters/available")
async def get_available_filters(
    client_id: str = Query(..., description="ID del cliente"),
    fecha_inicio: Optional[str] = Query(None, description="Fecha inicio YYYY-MM-DD (opcional, para filtros dinámicos)"),
    fecha_fin: Optional[str] = Query(None, description="Fecha fin YYYY-MM-DD (opcional, para filtros dinámicos)"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """
    Obtiene filtros disponibles para gráficos.
    
    Si se proporcionan fecha_inicio y fecha_fin, devuelve solo operadores/coordinadores
    que tienen datos reales en ese período (filtros dinámicos).
    
    Si no se proporcionan fechas, devuelve todos los filtros disponibles.
    """
    try:
        with db_manager:
            db = db_manager._db
            chart_service = ChartService(db)
            return await chart_service.get_available_filters(client_id, fecha_inicio, fecha_fin)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting available filters: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener filtros disponibles: {str(e)}")


@router.get("/charts/stats")
async def get_chart_statistics(
    client_id: str = Query(..., description="ID del cliente"),
    db_manager: DatabaseManager = Depends(get_database_manager)
):
    """Obtiene estadísticas generales de gráficos."""
    try:
        with db_manager:
            db = db_manager._db
            chart_service = ChartService(db)
            return await chart_service.get_chart_stats(client_id)
    except ValidationError as e:
        raise e
    except Exception as e:
        logger.error(f"Error getting chart statistics: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener estadísticas de gráficos: {str(e)}")


@router.get("/charts/catalog")
async def get_charts_catalog():
    """
    Obtener el catálogo completo de gráficos disponibles para Farmamia.
    
    Retorna todos los gráficos definidos en el catálogo con sus configuraciones.
    Incluye 18 gráficos organizados en 9 categorías de análisis farmacéutico.
    """
    try:
        from .chart_catalog import get_available_charts, CHART_CATALOG_FIXED
        
        charts = get_available_charts()
        
        return {
            "success": True,
            "message": "Catálogo de gráficos de Farmamia obtenido exitosamente",
            "data": {
                "total_charts": len(charts),
                "total_categories": len(CHART_CATALOG_FIXED.keys()),
                "charts": charts,
                "categories": list(CHART_CATALOG_FIXED.keys()),
                "features": {
                    "product_availability": "2 gráficos: distribución disponibilidad, top productos solicitados",
                    "need_resolution": "2 gráficos: donut resolución, wordcloud razones no resolución",
                    "interaction_type": "2 gráficos: pie tipo interacción, line tasa conversión diaria",
                    "lost_sales": "2 gráficos: line ventas perdidas tiempo, bar top productos venta perdida",
                    "cross_selling": "2 gráficos: donut efectividad, wordcloud productos cross-selling",
                    "promotions": "2 gráficos: pie iniciativa promociones, bar tipos promociones",
                    "customer_satisfaction": "3 gráficos: donut satisfacción, wordcloud términos positivos y negativos",
                    "complaints": "2 gráficos: bar quejas por categoría, bar stacked severidad",
                    "protocol_compliance": "1 gráfico: bar parámetros con líneas objetivo (80%) y promedio, colores dinámicos",
                    "advanced_charts": "WordClouds nativos, líneas de anotación, colores dinámicos por umbral, series temporales"
                },
                "description": "Catálogo adaptado para Farmamia con métricas de disponibilidad de productos, resolución de necesidades, ventas perdidas, cross-selling, promociones, satisfacción del cliente, quejas y cumplimiento de protocolo farmacéutico"
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting charts catalog: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al obtener catálogo: {str(e)}")
