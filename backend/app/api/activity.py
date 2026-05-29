from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.db.database import get_db
from app.db.models import ActivityEvent

router = APIRouter(tags=["activity"])


@router.get("/activity")
async def get_activity(limit: int = 50, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ActivityEvent)
        .order_by(desc(ActivityEvent.created_at))
        .limit(limit)
    )
    events = result.scalars().all()
    return {
        "events": [
            {
                "id":           e.id,
                "event_type":   e.event_type,
                "service_id":   e.service_id,
                "title":        e.title,
                "detail":       e.detail,
                "ref_id":       e.ref_id,
                "ref_type":     e.ref_type,
                "created_at":   e.created_at.isoformat(),
            }
            for e in events
        ]
    }


async def log_event(
    db: AsyncSession,
    event_type: str,
    title: str,
    service_id: str = None,
    detail: str = None,
    ref_id: int = None,
    ref_type: str = None,
) -> ActivityEvent:
    event = ActivityEvent(
        event_type=event_type,
        service_id=service_id,
        title=title,
        detail=detail,
        ref_id=ref_id,
        ref_type=ref_type,
    )
    db.add(event)
    await db.commit()
    return event
