from fastapi import APIRouter
from app.core.capability_registry import capability_registry

router = APIRouter(tags=["capabilities"])


@router.get("/capabilities")
async def get_capabilities():
    """Full capability registry snapshot for the client."""
    return {
        "services": [e.to_client_dict() for e in capability_registry.all()]
    }


@router.get("/capabilities/copilot-context")
async def copilot_context():
    """Structured context for the orchestration layer. Internal use."""
    return capability_registry.to_copilot_context()
