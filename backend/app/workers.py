"""
Background workers executed by RQ.
Each job type maps to a handler.
Workers are stateless — read job params from DB, execute, write results back.
"""

import json
import logging
import asyncio
from datetime import datetime, timezone
from typing import Any, Dict

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import AsyncSessionLocal
from app.db.models import Job, JobRun, JobResult, JobStatus
from app.core.registry import service_registry

logger = logging.getLogger(__name__)


async def execute_job(job_id: int, job_type: str) -> Dict[str, Any]:
    """
    Main job executor — called by RQ worker.
    Updates job status and persists results.
    """
    async with AsyncSessionLocal() as db:
        job = await db.get(Job, job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        try:
            # Mark as running
            job.status = JobStatus.RUNNING.value
            job.started_at = datetime.now(timezone.utc)
            await db.commit()

            # Parse input
            input_params = json.loads(job.input_params)

            # Dispatch to handler
            if job_type == "image_generation":
                result = await handle_image_generation(job_id, input_params)
            elif job_type == "chat":
                result = await handle_chat(job_id, input_params)
            elif job_type == "pdf_processing":
                result = await handle_pdf_processing(job_id, input_params)
            else:
                raise ValueError(f"Unknown job type: {job_type}")

            # Store result
            job.status = JobStatus.COMPLETED.value
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()

            job_result = JobResult(
                job_id=job_id,
                output_data=json.dumps(result),
            )
            db.add(job_result)
            await db.commit()

            logger.info(f"Job {job_id} completed")
            return result

        except Exception as e:
            logger.exception(f"Job {job_id} failed: {e}")
            job.status = JobStatus.FAILED.value
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
            raise


async def handle_image_generation(job_id: int, params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Image generation job.
    Calls SwarmUI connector.
    """
    connector = service_registry.get_connector("swarmui")
    if not connector:
        raise RuntimeError("SwarmUI not connected")

    payload = {
        "model": params["model_key"],
        "prompt": params["prompt"],
        "negativeprompt": params.get("negative_prompt", ""),
        "width": params.get("width", 1024),
        "height": params.get("height", 1024),
        "steps": params.get("steps", 20),
        "seed": params.get("seed", -1),
    }
    if params.get("loras"):
        payload["loras"] = params["loras"]

    result = await connector.generate(payload)
    if "error" in result:
        raise RuntimeError(result["error"])

    return {
        "images": result.get("images", []),
        "model": params["model_key"],
        "prompt": params["prompt"],
    }


async def handle_chat(job_id: int, params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Chat job — for async chat requests.
    Calls LM Studio connector.
    """
    connector = service_registry.get_connector("lmstudio")
    if not connector:
        raise RuntimeError("LM Studio not connected")

    payload = {
        "model": params["model_key"],
        "input": params["message"],
    }

    result = await connector.chat(payload)
    return {
        "response": result,
        "model": params["model_key"],
    }


async def handle_pdf_processing(job_id: int, params: Dict[str, Any]) -> Dict[str, Any]:
    """
    PDF processing job stub.
    To be implemented in Phase 6.
    """
    return {
        "status": "not_implemented",
        "message": "PDF processing available in Phase 6",
    }
