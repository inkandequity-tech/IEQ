"""
Agents API — Submit multi-step AI tasks.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.core.job_queue import job_queue
from app.db.models import JobType

router = APIRouter(tags=["agents"])


class ResearchTaskRequest(BaseModel):
    query: str
    model_key: Optional[str] = None
    sources: Optional[list] = None


class DocumentAnalysisRequest(BaseModel):
    document_id: int
    analysis_type: str = "summary"
    model_key: Optional[str] = None


@router.post("/agents/research")
async def submit_research_task(req: ResearchTaskRequest):
    """Submit research task — search docs, synthesize, generate report."""
    job_id = await job_queue.submit_job(
        JobType.RESEARCH,
        {
            "agent_type": "research",
            "query": req.query,
            "model_key": req.model_key or "qwen3-35b",
            "sources": req.sources,
        },
    )
    return {
        "job_id": job_id,
        "status": "queued",
        "task_type": "research",
    }


@router.post("/agents/analyze-document")
async def submit_document_analysis(req: DocumentAnalysisRequest):
    """Submit document analysis task."""
    job_id = await job_queue.submit_job(
        JobType.DOCUMENT_SUMMARIZE,
        {
            "agent_type": "document_analysis",
            "document_id": req.document_id,
            "type": req.analysis_type,
            "model_key": req.model_key or "qwen3-35b",
        },
    )
    return {
        "job_id": job_id,
        "status": "queued",
        "task_type": "document_analysis",
    }


@router.get("/agents/task/{job_id}")
async def get_agent_task_status(job_id: int):
    """Get agent task status + result."""
    status = await job_queue.get_job_status(job_id)
    if not status:
        raise HTTPException(404, "Task not found")

    result = await job_queue.get_job_result(job_id)
    status["result"] = result

    return status
