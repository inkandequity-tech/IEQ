#!/usr/bin/env python
"""
RQ Worker startup script.
Runs in separate container: docker-compose up -d worker

Workers poll Redis queue and execute jobs.
Multiple workers can be scaled horizontally.
"""

import logging
from redis import Redis
from rq import Worker

from app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    redis = Redis.from_url(settings.redis_url)
    worker = Worker(
        ["default"],
        connection=redis,
        job_class="rq.job.Job",
        name="ieq-worker-1",
    )

    logger.info("RQ Worker starting...")
    worker.work()
