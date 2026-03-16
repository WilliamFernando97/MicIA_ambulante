"""
Celery tasks for VLLM Processor Service.
"""

from .process_video import process_video
from .extract_frames import extract_frames
from .vllm_inference import run_vllm_inference

__all__ = [
    "process_video",
    "extract_frames",
    "run_vllm_inference",
]


