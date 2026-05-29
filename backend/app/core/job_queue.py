"""
Job Queue Service — abstraction over RQ + database.
Decouples job submission from execution.
"""

import json
import logging
from typing import Any, Dict, Optional
from redis import Redis
from rq import Queue, Job as RQJob
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Job, JobRun, JobResult, JobType, JobStatus
from app.db.database import AsyncSessionLocal

logger = logging.getLogger(__name__)


class JobQueueService:
    def __init__(self):
        self.redis = Redis.from_url(settings.redis_url)
        self.queue = Queue(connection=self.redis, default_timeout="10m")

    async def submit_job(
        self,
        job_type: JobType,
        input_params: Dict[str, Any],
    ) -> int:
        """
        Submit a job to the queue.
        Returns immediately with job ID.
        Worker will execute asynchronously.
        """
        # Create job record
        async with AsyncSessionLocal() as db:
            db_job = Job(
                job_type=job_type.value,
                status=JobStatus.QUEUED.value,
                input_params=json.dumps(input_params),
            )
            db.add(db_job)
            await db.commit()
            await db.refresh(db_job)
            job_id = db_job.id

        # Queue for background execution
        # Worker will read from DB and execute
        self.queue.enqueue(
            "app.workers.execute_job",
            job_id,
            job_type=job_type.value,
        )

        logger.info(f"Job {job_id} ({job_type.value}) queued")
        return job_id

    async def get_job_status(self, job_id: int) -> Optional[Dict[str, Any]]:
        """Get current status of a job."""
        async with AsyncSessionLocal() as db:
            job = await db.get(Job, job_id)
            if not job:
                return None

            return {
                "id": job.id,
                "job_type": job.job_type,
                "status": job.status,
                "created_at": job.created_at.isoformat(),
                "started_at": job.started_at.isoformat() if job.started_at else None,
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                "result": None,
            }

    async def get_job_result(self, job_id: int) -> Optional[Dict[str, Any]]:
        """Get result of a completed job."""
        async with AsyncSessionLocal() as db:
            result = await db.get(JobResult, job_id)
            if not result:
                return None
            return json.loads(result.output_data)

    async def cancel_job(self, job_id: int) -> bool:
        """Cancel a queued or running job."""
        async with AsyncSessionLocal() as db:
            job = await db.get(Job, job_id)
            if not job:
                return False
            if job.status not in (JobStatus.QUEUED.value, JobStatus.RUNNING.value):
                return False

            job.status = JobStatus.CANCELLED.value
            await db.commit()
            logger.info(f"Job {job_id} cancelled")
            return True


job_queue = JobQueueService()
