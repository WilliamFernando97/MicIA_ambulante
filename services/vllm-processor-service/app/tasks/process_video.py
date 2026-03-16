"""
Main Video Processing Celery Task for VLLM Processor Service.
Orchestrates the complete video processing pipeline.
"""

import logging
import os
import tempfile
import json
from typing import Dict, Any, Optional
from datetime import datetime

from ..celery_app import celery_app
from ..database import update_video_status, create_processing_log, get_video_info
from ..config import settings
from .extract_frames import extract_frames, cleanup_output_directory
from .vllm_inference import run_vllm_inference
from ..services.confidence_filter import filter_by_confidence, validate_all_entities_have_confidence

logger = logging.getLogger(__name__)


class VideoProcessingError(Exception):
    """Exception raised when video processing fails."""
    pass


@celery_app.task(
    name="process_video.process_video",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    time_limit=1800,  # 30 minutes
    soft_time_limit=1680  # 28 minutes
)
def process_video(self, video_id: str, storage_path: str) -> Dict[str, Any]:
    """
    Main video processing task - orchestrates the complete pipeline.
    
    Pipeline stages:
    1. Download video from S3
    2. Extract frames at configured FPS
    3. Run VLLM inference on each frame (with certified prompts)
    4. Apply confidence filtering
    5. Aggregate results
    6. Publish to graph-population queue
    7. Update PostgreSQL processing status
    8. Clean up temporary files
    
    Args:
        video_id: UUID of the video
        storage_path: S3 storage path of the video
    
    Returns:
        Dictionary with processing results:
        {
            "video_id": str,
            "status": "completed" | "failed",
            "frames_processed": int,
            "entities_detected": {...},
            "processing_time_seconds": float,
            "error": str (if failed)
        }
    
    Raises:
        VideoProcessingError: If processing fails
    """
    
    start_time = datetime.utcnow()
    logger.info(f"Starting video processing for video {video_id}: {storage_path}")
    
    # Update status to PROCESSING
    update_video_status(video_id, "PROCESSING")
    create_processing_log(
        video_id=video_id,
        stage="process_video_start",
        status="info",
        message=f"Started processing video {video_id}"
    )
    
    local_video_path = None
    output_dir = None
    
    try:
        # Stage 1: Download video from S3
        logger.info(f"Stage 1: Downloading video {video_id} from S3")
        local_video_path = _download_video_from_s3(video_id, storage_path)
        
        create_processing_log(
            video_id=video_id,
            stage="download_video",
            status="success",
            message=f"Downloaded video from S3: {storage_path}"
        )
        
        # Stage 2: Extract frames
        logger.info(f"Stage 2: Extracting frames from video {video_id}")
        extraction_result = extract_frames.apply(
            args=[local_video_path, video_id],
            kwargs={}
        ).get()
        
        frame_metadata = extraction_result["frame_metadata"]
        frame_count = extraction_result["frame_count"]
        output_dir = extraction_result["output_dir"]
        
        logger.info(f"Extracted {frame_count} frames from video {video_id}")
        
        create_processing_log(
            video_id=video_id,
            stage="extract_frames",
            status="success",
            message=f"Extracted {frame_count} frames",
            error_details={"frame_count": frame_count}
        )
        
        # Stage 3: Run VLLM inference on frames
        logger.info(f"Stage 3: Running VLLM inference on {frame_count} frames for video {video_id}")
        inference_results = run_vllm_inference.apply(
            args=[frame_metadata, video_id],
            kwargs={}
        ).get()
        
        logger.info(f"VLLM inference completed for video {video_id}: processed {len(inference_results)} frames")
        
        create_processing_log(
            video_id=video_id,
            stage="vllm_inference",
            status="success",
            message=f"Completed VLLM inference on {len(inference_results)} frames"
        )
        
        # Stage 4: Aggregate and filter results
        logger.info(f"Stage 4: Aggregating results for video {video_id}")
        aggregated_results = _aggregate_inference_results(video_id, inference_results)
        
        # Validate all entities have confidence scores
        validate_all_entities_have_confidence(
            aggregated_results["entities"],
            aggregated_results["relationships"]
        )
        
        logger.info(
            f"Aggregated results for video {video_id}: "
            f"{aggregated_results['total_entities']} entities, "
            f"{aggregated_results['total_relationships']} relationships"
        )
        
        create_processing_log(
            video_id=video_id,
            stage="aggregate_results",
            status="success",
            message=f"Aggregated {aggregated_results['total_entities']} entities and {aggregated_results['total_relationships']} relationships",
            error_details={
                "total_entities": aggregated_results["total_entities"],
                "total_relationships": aggregated_results["total_relationships"]
            }
        )
        
        # Stage 5: Publish to graph-population queue
        logger.info(f"Stage 5: Publishing results to graph-population queue for video {video_id}")
        _publish_to_graph_queue(video_id, aggregated_results)
        
        create_processing_log(
            video_id=video_id,
            stage="publish_to_queue",
            status="success",
            message="Published results to graph-population queue"
        )
        
        # Stage 6: Update status to COMPLETED
        update_video_status(video_id, "COMPLETED")
        
        # Calculate processing time
        end_time = datetime.utcnow()
        processing_time = (end_time - start_time).total_seconds()
        
        logger.info(
            f"Video processing completed for {video_id}: "
            f"processed {frame_count} frames in {processing_time:.2f}s"
        )
        
        create_processing_log(
            video_id=video_id,
            stage="process_video_complete",
            status="success",
            message=f"Completed video processing in {processing_time:.2f}s",
            execution_time_ms=int(processing_time * 1000)
        )
        
        return {
            "video_id": video_id,
            "status": "completed",
            "frames_processed": frame_count,
            "entities_detected": aggregated_results["entity_counts"],
            "relationships_detected": aggregated_results["total_relationships"],
            "processing_time_seconds": processing_time
        }
    
    except Exception as e:
        logger.error(f"Video processing failed for {video_id}: {e}", exc_info=True)
        
        # Update status to FAILED
        update_video_status(video_id, "FAILED", error_message=str(e))
        
        create_processing_log(
            video_id=video_id,
            stage="process_video_error",
            status="error",
            message=f"Video processing failed: {str(e)}",
            error_details={"error": str(e), "error_type": type(e).__name__}
        )
        
        # Retry task
        try:
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for video {video_id}")
            raise VideoProcessingError(f"Video processing failed after max retries: {e}")
    
    finally:
        # Clean up temporary files
        if output_dir:
            cleanup_output_directory(output_dir)
        
        if local_video_path and os.path.exists(local_video_path):
            try:
                os.remove(local_video_path)
                logger.debug(f"Removed temporary video file: {local_video_path}")
            except Exception as e:
                logger.warning(f"Failed to remove temporary video file: {e}")


def _download_video_from_s3(video_id: str, storage_path: str) -> str:
    """
    Download video from S3 to local temporary file.
    
    Args:
        video_id: Video ID
        storage_path: S3 storage path
    
    Returns:
        Local file path
    
    Raises:
        VideoProcessingError: If download fails
    """
    
    try:
        from ..services.storage_service import download_video_from_s3
        
        # Create temporary file
        temp_file = tempfile.NamedTemporaryFile(
            delete=False,
            suffix=os.path.splitext(storage_path)[1],
            prefix=f"vllm_video_{video_id}_"
        )
        local_path = temp_file.name
        temp_file.close()
        
        # Download from S3
        logger.debug(f"Downloading video {video_id} from S3: {storage_path} -> {local_path}")
        download_video_from_s3(storage_path, local_path)
        
        logger.info(f"Downloaded video {video_id} to {local_path}")
        return local_path
    
    except Exception as e:
        logger.error(f"Failed to download video {video_id} from S3: {e}")
        raise VideoProcessingError(f"Failed to download video from S3: {e}")


def _aggregate_inference_results(
    video_id: str,
    inference_results: list
) -> Dict[str, Any]:
    """
    Aggregate inference results from all frames.
    
    Args:
        video_id: Video ID
        inference_results: List of inference results from each frame
    
    Returns:
        Aggregated results dictionary
    """
    
    # Aggregate entities and relationships across all frames
    all_persons = []
    all_vehicles = []
    all_objects = []
    all_text_detections = []
    all_relationships = []
    
    for frame_result in inference_results:
        entities = frame_result.get("entities", {})
        
        all_persons.extend(entities.get("persons", []))
        all_vehicles.extend(entities.get("vehicles", []))
        all_objects.extend(entities.get("objects", []))
        all_text_detections.extend(entities.get("text_detections", []))
        all_relationships.extend(frame_result.get("relationships", []))
    
    # Create aggregated result
    aggregated = {
        "video_id": video_id,
        "entities": {
            "persons": all_persons,
            "vehicles": all_vehicles,
            "objects": all_objects,
            "text_detections": all_text_detections
        },
        "relationships": all_relationships,
        "total_entities": len(all_persons) + len(all_vehicles) + len(all_objects) + len(all_text_detections),
        "total_relationships": len(all_relationships),
        "entity_counts": {
            "persons": len(all_persons),
            "vehicles": len(all_vehicles),
            "objects": len(all_objects),
            "text_detections": len(all_text_detections)
        },
        "frame_count": len(inference_results)
    }
    
    return aggregated


def _publish_to_graph_queue(video_id: str, results: Dict[str, Any]) -> None:
    """
    Publish processing results to graph-population queue.
    
    Args:
        video_id: Video ID
        results: Aggregated processing results
    
    Raises:
        VideoProcessingError: If publishing fails
    """
    
    try:
        import redis
        
        # Connect to Redis
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
            decode_responses=True
        )
        
        # Prepare message
        message = {
            "video_id": video_id,
            "results": results,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Publish to graph-population queue
        queue_name = "graph_population_queue"
        redis_client.rpush(queue_name, json.dumps(message))
        
        logger.info(f"Published results for video {video_id} to {queue_name}")
    
    except Exception as e:
        logger.error(f"Failed to publish results to graph queue: {e}")
        raise VideoProcessingError(f"Failed to publish to graph queue: {e}")

