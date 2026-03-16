"""
Redis Queue Service

Servicio para manejar colas de mensajes con Redis.
Utilizado para encolar jobs de procesamiento del pipeline.
"""

import os
import json
import logging
from typing import Optional, Dict, Any, Callable
from datetime import datetime

import redis.asyncio as redis

logger = logging.getLogger(__name__)


class RedisQueueService:
    """Servicio de cola de mensajes con Redis"""
    
    def __init__(self):
        self.host = os.getenv("REDIS_HOST", "redis")
        self.port = int(os.getenv("REDIS_PORT", "6379"))
        self.db = int(os.getenv("REDIS_DB", "0"))
        self.password = os.getenv("REDIS_PASSWORD", None)
        
        self._client: Optional[redis.Redis] = None

    async def _get_client(self) -> redis.Redis:
        """Obtiene o crea conexión a Redis"""
        if self._client is None:
            self._client = redis.Redis(
                host=self.host,
                port=self.port,
                db=self.db,
                password=self.password,
                decode_responses=True,
            )
        return self._client

    async def close(self):
        """Cierra la conexión"""
        if self._client:
            await self._client.close()
            self._client = None

    async def publish(self, queue_name: str, message: Dict[str, Any]) -> bool:
        """
        Publica un mensaje en una cola.
        
        Args:
            queue_name: Nombre de la cola (ej: 'pipeline_jobs')
            message: Diccionario con el mensaje
            
        Returns:
            True si se publicó correctamente
        """
        try:
            client = await self._get_client()
            
            # Agregar metadata
            message_with_meta = {
                **message,
                "_published_at": datetime.utcnow().isoformat(),
                "_queue": queue_name,
            }
            
            # Serializar y enviar
            payload = json.dumps(message_with_meta)
            await client.lpush(queue_name, payload)
            
            logger.info(f"Message published to {queue_name}: {message.get('session_id', 'unknown')}")
            return True
            
        except Exception as e:
            logger.error(f"Error publishing to queue: {e}")
            raise

    async def consume(self, queue_name: str, timeout: int = 0) -> Optional[Dict[str, Any]]:
        """
        Consume un mensaje de una cola (blocking).
        
        Args:
            queue_name: Nombre de la cola
            timeout: Timeout en segundos (0 = infinito)
            
        Returns:
            Mensaje deserializado o None si timeout
        """
        try:
            client = await self._get_client()
            
            result = await client.brpop(queue_name, timeout=timeout)
            
            if result:
                _, payload = result
                message = json.loads(payload)
                logger.info(f"Message consumed from {queue_name}")
                return message
                
            return None
            
        except Exception as e:
            logger.error(f"Error consuming from queue: {e}")
            raise

    async def peek(self, queue_name: str, count: int = 10) -> list:
        """
        Mira los próximos mensajes sin consumirlos.
        
        Args:
            queue_name: Nombre de la cola
            count: Cantidad de mensajes a ver
            
        Returns:
            Lista de mensajes
        """
        try:
            client = await self._get_client()
            
            messages = await client.lrange(queue_name, -count, -1)
            
            return [json.loads(m) for m in messages]
            
        except Exception as e:
            logger.error(f"Error peeking queue: {e}")
            raise

    async def queue_length(self, queue_name: str) -> int:
        """
        Obtiene la longitud de una cola.
        
        Args:
            queue_name: Nombre de la cola
            
        Returns:
            Cantidad de mensajes en la cola
        """
        try:
            client = await self._get_client()
            return await client.llen(queue_name)
            
        except Exception as e:
            logger.error(f"Error getting queue length: {e}")
            raise

    async def clear_queue(self, queue_name: str) -> bool:
        """
        Limpia todos los mensajes de una cola.
        
        Args:
            queue_name: Nombre de la cola
            
        Returns:
            True si se limpió correctamente
        """
        try:
            client = await self._get_client()
            await client.delete(queue_name)
            
            logger.info(f"Queue cleared: {queue_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error clearing queue: {e}")
            raise

    # ============================================================================
    # JOB STATUS TRACKING
    # ============================================================================

    async def set_job_status(
        self,
        session_id: str,
        status: str,
        progress: int = 0,
        stage: str = "",
        error: Optional[str] = None,
    ) -> bool:
        """
        Actualiza el estado de un job en Redis (para tracking en tiempo real).
        
        Args:
            session_id: ID de la sesión
            status: Estado actual
            progress: Porcentaje de progreso (0-100)
            stage: Etapa actual
            error: Mensaje de error si aplica
        """
        try:
            client = await self._get_client()
            
            key = f"job_status:{session_id}"
            data = {
                "status": status,
                "progress": progress,
                "stage": stage,
                "error": error or "",
                "updated_at": datetime.utcnow().isoformat(),
            }
            
            await client.hset(key, mapping=data)
            await client.expire(key, 86400)  # Expira en 24 horas
            
            return True
            
        except Exception as e:
            logger.error(f"Error setting job status: {e}")
            raise

    async def get_job_status(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene el estado actual de un job.
        
        Args:
            session_id: ID de la sesión
            
        Returns:
            Dict con estado o None si no existe
        """
        try:
            client = await self._get_client()
            
            key = f"job_status:{session_id}"
            data = await client.hgetall(key)
            
            if data:
                return {
                    "session_id": session_id,
                    "status": data.get("status"),
                    "progress": int(data.get("progress", 0)),
                    "stage": data.get("stage"),
                    "error": data.get("error") or None,
                    "updated_at": data.get("updated_at"),
                }
                
            return None
            
        except Exception as e:
            logger.error(f"Error getting job status: {e}")
            raise

    # ============================================================================
    # PUB/SUB FOR REAL-TIME UPDATES
    # ============================================================================

    async def subscribe(self, channel: str, callback: Callable[[str], None]):
        """
        Suscribe a un canal para recibir actualizaciones en tiempo real.
        
        Args:
            channel: Nombre del canal
            callback: Función a llamar cuando llegue un mensaje
        """
        try:
            client = await self._get_client()
            pubsub = client.pubsub()
            await pubsub.subscribe(channel)
            
            async for message in pubsub.listen():
                if message["type"] == "message":
                    callback(message["data"])
                    
        except Exception as e:
            logger.error(f"Error in subscription: {e}")
            raise

    async def notify(self, channel: str, message: Dict[str, Any]) -> int:
        """
        Envía notificación a un canal pub/sub.
        
        Args:
            channel: Nombre del canal
            message: Mensaje a enviar
            
        Returns:
            Número de suscriptores que recibieron el mensaje
        """
        try:
            client = await self._get_client()
            
            payload = json.dumps(message)
            count = await client.publish(channel, payload)
            
            return count
            
        except Exception as e:
            logger.error(f"Error notifying channel: {e}")
            raise

