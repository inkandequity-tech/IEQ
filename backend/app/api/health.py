from fastapi import APIRouter
from app.core.capability_registry import capability_registry

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    services = {
        e.service_id: e.status.value
        for e in capability_registry.all()
    }
    return {"status": "ok", "services": services}
