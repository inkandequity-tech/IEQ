"""
Models API — Model selection + routing.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.core.model_router import router
from app.core.registry import service_registry

router_api = APIRouter(tags=["models"])


class ModelSelectRequest(BaseModel):
    task: str  # chat_general, chat_coding, chat_vision, image_generation, research, document_analysis
    preferences: Optional[dict] = None


@router_api.post("/models/select")
async def select_model(req: ModelSelectRequest):
    """
    Intelligent model selection.
    Router matches task requirements to available models.
    """
    selected = await router.select_model(req.task, req.preferences)
    if not selected:
        raise HTTPException(
            400,
            f"No model available for task: {req.task}"
        )
    return {
        "model_key": selected,
        "task": req.task,
    }


@router_api.get("/models")
async def list_models():
    """List all available models with capabilities."""
    caps = service_registry.capability_registry
    if not caps:
        raise HTTPException(503, "Capability registry not ready")

    models_list = []
    for service in caps.services.values():
        for model in service.get("models", []):
            models_list.append({
                "key": model.get("key"),
                "display_name": model.get("display_name"),
                "connector": service.get("service_id"),
                "capabilities": model.get("capabilities", {}),
                "loaded": model.get("loaded", False),
            })

    return {"models": models_list}
