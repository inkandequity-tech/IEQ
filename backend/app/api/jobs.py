"""
Jobs API — submit, monitor, cancel background jobs.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.core.job_queue import job_queue
from app.db.models import JobType

router = APIRouter(tags=["jobs"])


class SubmitJobRequest(BaseModel):
    job_type: str  # "image_generation", "chat", "pdf_processing", etc
    input_params: dict


class JobStatusResponse(BaseModel):
    id: int
    job_type: str
    status: str
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]


@router.post("/jobs")
async def submit_job(req: SubmitJobRequest) -> dict:
    """
    Submit a background job.
    Returns immediately with job_id.
    Client polls /ieq/jobs/{id} to check status.
    """
    try:
        job_type = JobType[req.job_type.upper()]
    except KeyError:
        raise HTTPException(400, f"Unknown job type: {req.job_type}")

    job_id = await job_queue.submit_job(job_type, req.input_params)
    return {
        "job_id": job_id,
        "status": "queued",
    }


@router.get("/jobs/{job_id}")
async def get_job_status(job_id: int) -> dict:
    """Get job status."""
    status = await job_queue.get_job_status(job_id)
    if not status:
        raise HTTPException(404, "Job not found")
    return status


@router.get("/jobs/{job_id}/result")
async def get_job_result(job_id: int) -> dict:
    """Get job result (only if completed)."""
    result = await job_queue.get_job_result(job_id)
    if result is None:
        raise HTTPException(404, "Job result not found or job not completed")
    return {"result": result}


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: int) -> dict:
    """Cancel a queued or running job."""
    success = await job_queue.cancel_job(job_id)
    if not success:
        raise HTTPException(400, "Job cannot be cancelled (not in queued/running state)")
    return {"status": "cancelled"}
