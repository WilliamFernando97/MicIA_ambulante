"""
CLIP Service - Servicio para Generar Embeddings de Imágenes

Este servicio utiliza CLIP (Contrastive Language-Image Pre-Training) para:
- Generar embeddings de imágenes de productos
- Generar embeddings de texto (para búsqueda texto→imagen)
- Comparar similitud entre imágenes y texto

Configuración vía variables de entorno:
- CLIP_MODEL: Modelo CLIP a usar (default: openai/clip-vit-base-patch32)
- CLIP_DEVICE: Dispositivo para inferencia (default: auto)
"""

import os
import logging
from typing import Dict, Any, List, Optional, Union, Tuple
from pathlib import Path
import base64
from io import BytesIO

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

CLIP_MODEL = os.getenv("CLIP_MODEL", "openai/clip-vit-base-patch32")
CLIP_DEVICE = os.getenv("CLIP_DEVICE", "auto")  # auto, cpu, cuda

# Dimensiones del embedding según modelo
MODEL_DIMENSIONS = {
    "openai/clip-vit-base-patch32": 512,
    "openai/clip-vit-base-patch16": 512,
    "openai/clip-vit-large-patch14": 768,
    "openai/clip-vit-large-patch14-336": 768,
}


# ============================================================================
# SERVICIO CLIP
# ============================================================================

class CLIPService:
    """
    Servicio para generar embeddings con CLIP.
    
    Uso:
        service = CLIPService()
        service.load_model()
        
        # Embedding de imagen
        embedding = service.get_image_embedding("path/to/image.jpg")
        
        # Embedding de texto
        embedding = service.get_text_embedding("paracetamol 500mg")
        
        # Similitud
        score = service.compute_similarity(image_embedding, text_embedding)
    """
    
    def __init__(self, model_name: str = CLIP_MODEL):
        self.model_name = model_name
        self.model = None
        self.processor = None
        self.device = None
        self._loaded = False
        self.embedding_dim = MODEL_DIMENSIONS.get(model_name, 512)
    
    def load_model(self) -> bool:
        """
        Cargar modelo CLIP.
        
        Returns:
            bool: True si se cargó correctamente
        """
        try:
            import torch
            from transformers import CLIPProcessor, CLIPModel
            
            logger.info(f"Cargando modelo CLIP: {self.model_name}...")
            
            # Determinar dispositivo
            if CLIP_DEVICE == "auto":
                self.device = "cuda" if torch.cuda.is_available() else "cpu"
            else:
                self.device = CLIP_DEVICE
            
            logger.info(f"Usando dispositivo: {self.device}")
            
            # Cargar modelo y processor
            self.model = CLIPModel.from_pretrained(self.model_name)
            self.processor = CLIPProcessor.from_pretrained(self.model_name)
            
            # Mover a dispositivo
            self.model = self.model.to(self.device)
            self.model.eval()
            
            self._loaded = True
            logger.info(f"Modelo CLIP cargado correctamente ({self.embedding_dim} dimensiones)")
            return True
            
        except ImportError as e:
            logger.error(f"Error importando dependencias CLIP: {e}")
            logger.error("Instalar: pip install transformers torch torchvision")
            return False
        except Exception as e:
            logger.error(f"Error cargando modelo CLIP: {e}")
            return False
    
    def is_loaded(self) -> bool:
        """Verificar si el modelo está cargado."""
        return self._loaded
    
    def _ensure_loaded(self):
        """Asegurar que el modelo esté cargado."""
        if not self._loaded:
            if not self.load_model():
                raise RuntimeError("No se pudo cargar el modelo CLIP")
    
    def get_image_embedding(
        self,
        image_source: Union[str, bytes, "PIL.Image.Image"],
    ) -> Optional[List[float]]:
        """
        Generar embedding de una imagen.
        
        Args:
            image_source: Ruta a imagen, bytes, o objeto PIL Image
            
        Returns:
            Lista de floats con el embedding, o None si falla
        """
        try:
            self._ensure_loaded()
            
            import torch
            from PIL import Image
            
            # Cargar imagen según el tipo de entrada
            if isinstance(image_source, str):
                # Ruta a archivo
                if not Path(image_source).exists():
                    logger.error(f"Imagen no existe: {image_source}")
                    return None
                img = Image.open(image_source).convert("RGB")
            elif isinstance(image_source, bytes):
                # Bytes de imagen
                img = Image.open(BytesIO(image_source)).convert("RGB")
            else:
                # Asumir que es PIL Image
                img = image_source.convert("RGB")
            
            # Procesar imagen
            inputs = self.processor(images=img, return_tensors="pt")
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Generar embedding
            with torch.no_grad():
                output = self.model.get_image_features(**inputs)
            
            # Compatibilidad: algunas versiones de transformers retornan
            # BaseModelOutputWithPooling en vez de tensor directo
            if isinstance(output, torch.Tensor):
                image_features = output
            elif hasattr(output, 'pooler_output'):
                image_features = output.pooler_output
            elif hasattr(output, 'image_embeds'):
                image_features = output.image_embeds
            else:
                # Fallback: intentar indexar como tuple
                image_features = output[0] if hasattr(output, '__getitem__') else output
            
            # Normalizar (para similitud coseno)
            image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            
            # Convertir a lista
            embedding = image_features[0].cpu().numpy().tolist()
            
            return embedding
            
        except Exception as e:
            logger.error(f"Error generando embedding de imagen: {e}")
            return None
    
    def get_image_embedding_from_crop(
        self,
        image_path: str,
        bbox: List[float],
    ) -> Optional[List[float]]:
        """
        Generar embedding de una región recortada de una imagen.
        
        Args:
            image_path: Ruta a la imagen
            bbox: Bounding box [x1, y1, x2, y2]
            
        Returns:
            Embedding de la región recortada
        """
        try:
            from PIL import Image
            
            if not Path(image_path).exists():
                logger.error(f"Imagen no existe: {image_path}")
                return None
            
            img = Image.open(image_path).convert("RGB")
            
            # Recortar región
            crop = img.crop((
                int(bbox[0]), int(bbox[1]),
                int(bbox[2]), int(bbox[3])
            ))
            
            return self.get_image_embedding(crop)
            
        except Exception as e:
            logger.error(f"Error en embedding de crop: {e}")
            return None
    
    def get_text_embedding(self, text: str) -> Optional[List[float]]:
        """
        Generar embedding de texto.
        
        Args:
            text: Texto a procesar (nombre de producto, descripción, etc.)
            
        Returns:
            Lista de floats con el embedding
        """
        try:
            self._ensure_loaded()
            
            import torch
            
            # Procesar texto
            inputs = self.processor(text=[text], return_tensors="pt", padding=True)
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Generar embedding
            with torch.no_grad():
                output = self.model.get_text_features(**inputs)
            
            # Compatibilidad con diferentes versiones de transformers
            if isinstance(output, torch.Tensor):
                text_features = output
            elif hasattr(output, 'pooler_output'):
                text_features = output.pooler_output
            elif hasattr(output, 'text_embeds'):
                text_features = output.text_embeds
            else:
                text_features = output[0] if hasattr(output, '__getitem__') else output
            
            # Normalizar
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            
            # Convertir a lista
            embedding = text_features[0].cpu().numpy().tolist()
            
            return embedding
            
        except Exception as e:
            logger.error(f"Error generando embedding de texto: {e}")
            return None
    
    def get_batch_image_embeddings(
        self,
        image_paths: List[str],
        batch_size: int = 16,
    ) -> List[Tuple[str, Optional[List[float]]]]:
        """
        Generar embeddings para múltiples imágenes en batch.
        
        Args:
            image_paths: Lista de rutas a imágenes
            batch_size: Tamaño del batch para procesamiento
            
        Returns:
            Lista de tuplas (path, embedding)
        """
        results = []
        
        try:
            self._ensure_loaded()
            
            import torch
            from PIL import Image
            
            # Procesar en batches
            for i in range(0, len(image_paths), batch_size):
                batch_paths = image_paths[i:i + batch_size]
                batch_images = []
                valid_paths = []
                
                # Cargar imágenes válidas
                for path in batch_paths:
                    try:
                        if Path(path).exists():
                            img = Image.open(path).convert("RGB")
                            batch_images.append(img)
                            valid_paths.append(path)
                        else:
                            results.append((path, None))
                    except Exception as e:
                        logger.warning(f"Error cargando {path}: {e}")
                        results.append((path, None))
                
                if not batch_images:
                    continue
                
                # Procesar batch
                inputs = self.processor(images=batch_images, return_tensors="pt", padding=True)
                inputs = {k: v.to(self.device) for k, v in inputs.items()}
                
                with torch.no_grad():
                    output = self.model.get_image_features(**inputs)
                
                # Compatibilidad con diferentes versiones de transformers
                if isinstance(output, torch.Tensor):
                    image_features = output
                elif hasattr(output, 'pooler_output'):
                    image_features = output.pooler_output
                elif hasattr(output, 'image_embeds'):
                    image_features = output.image_embeds
                else:
                    image_features = output[0] if hasattr(output, '__getitem__') else output
                
                # Normalizar
                image_features = image_features / image_features.norm(dim=-1, keepdim=True)
                
                # Agregar resultados
                for j, path in enumerate(valid_paths):
                    embedding = image_features[j].cpu().numpy().tolist()
                    results.append((path, embedding))
            
            logger.info(f"Batch completado: {len(results)} embeddings generados")
            
        except Exception as e:
            logger.error(f"Error en batch processing: {e}")
            # Agregar None para paths no procesados
            processed_paths = {r[0] for r in results}
            for path in image_paths:
                if path not in processed_paths:
                    results.append((path, None))
        
        return results
    
    def compute_similarity(
        self,
        embedding1: List[float],
        embedding2: List[float],
    ) -> float:
        """
        Calcular similitud entre dos embeddings.
        
        Args:
            embedding1: Primer embedding
            embedding2: Segundo embedding
            
        Returns:
            Score de similitud (0-1)
        """
        try:
            import numpy as np
            
            vec1 = np.array(embedding1)
            vec2 = np.array(embedding2)
            
            # Producto interno (embeddings ya están normalizados)
            similarity = float(np.dot(vec1, vec2))
            
            # Clamp a [0, 1]
            return max(0.0, min(1.0, similarity))
            
        except Exception as e:
            logger.error(f"Error calculando similitud: {e}")
            return 0.0
    
    def get_embedding_dimension(self) -> int:
        """Obtener dimensión del embedding."""
        return self.embedding_dim


# ============================================================================
# SINGLETON PARA USO GLOBAL
# ============================================================================

_clip_service: Optional[CLIPService] = None


def get_clip_service() -> CLIPService:
    """
    Obtener instancia singleton del servicio CLIP.
    
    Returns:
        CLIPService: Instancia con modelo cargado
    """
    global _clip_service
    
    if _clip_service is None:
        _clip_service = CLIPService()
        _clip_service.load_model()
    
    return _clip_service


# ============================================================================
# FUNCIONES DE UTILIDAD
# ============================================================================

def generate_product_embedding(
    image_path: str,
    product_name: Optional[str] = None,
    use_text_enhancement: bool = False,
) -> Optional[List[float]]:
    """
    Generar embedding de producto, opcionalmente mejorado con texto.
    
    Args:
        image_path: Ruta a imagen del producto
        product_name: Nombre del producto (opcional)
        use_text_enhancement: Si combinar embedding de imagen con texto
        
    Returns:
        Embedding del producto
    """
    service = get_clip_service()
    
    # Embedding de imagen
    image_emb = service.get_image_embedding(image_path)
    
    if not image_emb:
        return None
    
    if not use_text_enhancement or not product_name:
        return image_emb
    
    # Combinar con embedding de texto (promedio ponderado)
    text_emb = service.get_text_embedding(product_name)
    
    if not text_emb:
        return image_emb
    
    try:
        import numpy as np
        
        # Promedio ponderado: 70% imagen, 30% texto
        combined = 0.7 * np.array(image_emb) + 0.3 * np.array(text_emb)
        
        # Re-normalizar
        combined = combined / np.linalg.norm(combined)
        
        return combined.tolist()
        
    except Exception as e:
        logger.warning(f"Error combinando embeddings: {e}")
        return image_emb


def check_clip_availability() -> Dict[str, Any]:
    """
    Verificar disponibilidad de CLIP y sus dependencias.
    
    Returns:
        Dict con estado de CLIP
    """
    status = {
        "available": False,
        "model": CLIP_MODEL,
        "device": None,
        "embedding_dim": None,
        "error": None,
    }
    
    try:
        import torch
        from transformers import CLIPProcessor, CLIPModel
        
        status["device"] = "cuda" if torch.cuda.is_available() else "cpu"
        status["embedding_dim"] = MODEL_DIMENSIONS.get(CLIP_MODEL, 512)
        status["available"] = True
        
    except ImportError as e:
        status["error"] = f"Dependencias no instaladas: {e}"
    except Exception as e:
        status["error"] = str(e)
    
    return status
