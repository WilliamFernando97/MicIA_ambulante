"""
VLLM Model Loader for LLaVA 1.6 7B model.
Handles model loading, GPU memory management, and inference.
"""

import torch
from transformers import AutoProcessor, LlavaForConditionalGeneration
from typing import Optional, Dict, Any
import logging
import os
from PIL import Image

from ..config import settings

logger = logging.getLogger(__name__)


class ModelLoadError(Exception):
    """Exception raised when model loading fails."""
    pass


class CUDAOutOfMemoryError(ModelLoadError):
    """Exception raised when CUDA runs out of memory."""
    pass


class VLLMModelLoader:
    """
    VLLM Model Loader for LLaVA 1.6 7B model.
    Handles model loading, GPU memory management, and inference.
    """
    
    def __init__(self):
        """
        Initialize VLLM Model Loader.
        """
        self.model: Optional[LlavaForConditionalGeneration] = None
        self.processor: Optional[AutoProcessor] = None
        self.device: str = settings.VLLM_DEVICE
        self.model_loaded: bool = False
        
        logger.info(f"VLLMModelLoader initialized: device={self.device}")
    
    def load_model(self) -> None:
        """
        Load LLaVA 1.6 7B model and processor.
        
        Raises:
            ModelLoadError: If model loading fails
            CUDAOutOfMemoryError: If CUDA runs out of memory
        """
        try:
            logger.info(f"Loading VLLM model: {settings.VLLM_MODEL_NAME}")
            logger.info(f"Model path: {settings.VLLM_MODEL_PATH}")
            logger.info(f"Device: {self.device}")
            
            # Set CUDA device
            if self.device == "cuda":
                if not torch.cuda.is_available():
                    logger.warning("CUDA not available, falling back to CPU")
                    self.device = "cpu"
                else:
                    os.environ["CUDA_VISIBLE_DEVICES"] = settings.CUDA_VISIBLE_DEVICES
                    logger.info(f"CUDA available: {torch.cuda.get_device_name(0)}")
                    logger.info(f"CUDA memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
            
            # Load processor
            logger.info("Loading processor...")
            self.processor = AutoProcessor.from_pretrained(
                settings.VLLM_MODEL_NAME,
                cache_dir=settings.VLLM_MODEL_PATH
            )
            logger.info("Processor loaded successfully")
            
            # Load model
            logger.info("Loading model...")
            self.model = LlavaForConditionalGeneration.from_pretrained(
                settings.VLLM_MODEL_NAME,
                cache_dir=settings.VLLM_MODEL_PATH,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map=settings.VLLM_DEVICE_MAP if self.device == "cuda" else None,
                low_cpu_mem_usage=True
            )
            
            # Move model to device if not using device_map
            if self.device == "cpu" or settings.VLLM_DEVICE_MAP == "none":
                self.model = self.model.to(self.device)
            
            logger.info("Model loaded successfully")
            
            # Set model to evaluation mode
            self.model.eval()
            
            self.model_loaded = True
            
            # Log memory usage
            if self.device == "cuda":
                allocated = torch.cuda.memory_allocated(0) / 1e9
                reserved = torch.cuda.memory_reserved(0) / 1e9
                logger.info(f"GPU memory allocated: {allocated:.2f} GB")
                logger.info(f"GPU memory reserved: {reserved:.2f} GB")
        
        except torch.cuda.OutOfMemoryError as e:
            logger.error(f"CUDA out of memory: {e}")
            raise CUDAOutOfMemoryError(f"CUDA out of memory: {e}")
        
        except Exception as e:
            logger.error(f"Failed to load model: {e}", exc_info=True)
            raise ModelLoadError(f"Failed to load model: {e}")
    
    def generate(
        self,
        image: Image.Image,
        prompt: str,
        max_new_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None
    ) -> str:
        """
        Generate text from image and prompt using VLLM model.
        
        Args:
            image: PIL Image object
            prompt: Text prompt for the model
            max_new_tokens: Maximum number of tokens to generate
            temperature: Sampling temperature
            top_p: Top-p sampling parameter
        
        Returns:
            Generated text response
        
        Raises:
            ModelLoadError: If model is not loaded
            CUDAOutOfMemoryError: If CUDA runs out of memory during inference
        """
        if not self.model_loaded or self.model is None or self.processor is None:
            raise ModelLoadError("Model not loaded. Call load_model() first.")
        
        try:
            # Set generation parameters
            max_new_tokens = max_new_tokens or settings.VLLM_MAX_NEW_TOKENS
            temperature = temperature or settings.VLLM_TEMPERATURE
            top_p = top_p or settings.VLLM_TOP_P
            
            logger.debug(f"Generating with: max_tokens={max_new_tokens}, temp={temperature}, top_p={top_p}")
            
            # Prepare inputs
            inputs = self.processor(
                text=prompt,
                images=image,
                return_tensors="pt"
            )
            
            # Move inputs to device
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Generate
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    do_sample=True if temperature > 0 else False
                )
            
            # Decode output
            generated_text = self.processor.decode(outputs[0], skip_special_tokens=True)
            
            # Extract only the generated part (remove prompt)
            if prompt in generated_text:
                generated_text = generated_text.split(prompt)[-1].strip()
            
            logger.debug(f"Generated text length: {len(generated_text)} characters")
            
            return generated_text
        
        except torch.cuda.OutOfMemoryError as e:
            logger.error(f"CUDA out of memory during inference: {e}")
            # Clear cache
            if self.device == "cuda":
                torch.cuda.empty_cache()
            raise CUDAOutOfMemoryError(f"CUDA out of memory during inference: {e}")
        
        except Exception as e:
            logger.error(f"Error during generation: {e}", exc_info=True)
            raise ModelLoadError(f"Error during generation: {e}")
    
    def unload_model(self) -> None:
        """
        Unload model from memory and clear CUDA cache.
        """
        try:
            logger.info("Unloading model...")
            
            if self.model is not None:
                del self.model
                self.model = None
            
            if self.processor is not None:
                del self.processor
                self.processor = None
            
            # Clear CUDA cache
            if self.device == "cuda" and torch.cuda.is_available():
                torch.cuda.empty_cache()
                logger.info("CUDA cache cleared")
            
            self.model_loaded = False
            logger.info("Model unloaded successfully")
        
        except Exception as e:
            logger.error(f"Error unloading model: {e}", exc_info=True)
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about the loaded model.
        
        Returns:
            Dictionary with model information
        """
        info = {
            "model_name": settings.VLLM_MODEL_NAME,
            "model_path": settings.VLLM_MODEL_PATH,
            "device": self.device,
            "model_loaded": self.model_loaded
        }
        
        if self.device == "cuda" and torch.cuda.is_available():
            info["cuda_available"] = True
            info["cuda_device_name"] = torch.cuda.get_device_name(0)
            info["cuda_memory_allocated_gb"] = torch.cuda.memory_allocated(0) / 1e9
            info["cuda_memory_reserved_gb"] = torch.cuda.memory_reserved(0) / 1e9
            info["cuda_memory_total_gb"] = torch.cuda.get_device_properties(0).total_memory / 1e9
        else:
            info["cuda_available"] = False
        
        return info
    
    def check_gpu_availability(self) -> Dict[str, Any]:
        """
        Check GPU availability and memory.
        
        Returns:
            Dictionary with GPU information
        """
        gpu_info = {
            "cuda_available": torch.cuda.is_available(),
            "device": self.device
        }
        
        if torch.cuda.is_available():
            try:
                gpu_info["cuda_version"] = torch.version.cuda
                gpu_info["device_count"] = torch.cuda.device_count()
                gpu_info["current_device"] = torch.cuda.current_device()
                gpu_info["device_name"] = torch.cuda.get_device_name(0)
                
                props = torch.cuda.get_device_properties(0)
                gpu_info["total_memory_gb"] = props.total_memory / 1e9
                gpu_info["memory_allocated_gb"] = torch.cuda.memory_allocated(0) / 1e9
                gpu_info["memory_reserved_gb"] = torch.cuda.memory_reserved(0) / 1e9
                gpu_info["memory_free_gb"] = (props.total_memory - torch.cuda.memory_reserved(0)) / 1e9
            except Exception as e:
                logger.error(f"Error getting GPU info: {e}")
                gpu_info["error"] = str(e)
        
        return gpu_info


# Global model loader instance
model_loader = VLLMModelLoader()


def get_model_loader() -> VLLMModelLoader:
    """
    Get the global model loader instance.
    
    Returns:
        VLLMModelLoader instance
    """
    return model_loader

