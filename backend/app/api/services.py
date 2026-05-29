from fastapi import APIRouter
from app.core.capability_registry import capability_registry

router = APIRouter(tags=["services"])


@router.get("/services")
async def list_services():
    return {
        "services": [e.to_client_dict() for e in capability_registry.all()]
    }


@router.post("/services/{service_id}/rediscover")
async def rediscover(service_id: str):
    from app.core.registry import service_registry
    connector = service_registry.get_connector(service_id)
    if not connector:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Service not found")
    await connector.connect()
    return {"status": "ok"}
