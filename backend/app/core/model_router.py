"""
Model Router — Intelligent model selection based on task.
Uses capability registry to match models to tasks.
"""

from typing import Optional, Dict, Any
from app.core.registry import service_registry
from app.db.models import JobType

logger = __import__("logging").getLogger(__name__)


class ModelRouter:
    """
    Routes tasks to optimal models based on capabilities.
    Extends Capability Registry.
    """

    TASK_REQUIREMENTS = {
        "chat_general": {
            "required": ["chat"],
            "prefer": ["reasoning"],
        },
        "chat_coding": {
            "required": ["chat", "tool_use"],
            "prefer": ["reasoning"],
        },
        "chat_vision": {
            "required": ["chat", "vision"],
            "prefer": [],
        },
        "image_generation": {
            "required": ["image_generation"],
            "prefer": [],
        },
        "research": {
            "required": ["chat", "reasoning"],
            "prefer": ["vision"],
        },
        "document_analysis": {
            "required": ["chat"],
            "prefer": ["vision"],
        },
    }

    async def select_model(
        self, task_type: str, preferences: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """
        Select best model for task.
        Returns model_key or None if no suitable model found.
        """
        prefs = preferences or {}
        task_reqs = self.TASK_REQUIREMENTS.get(task_type, {})

        # Get capability registry
        caps = service_registry.capability_registry
        if not caps:
            logger.warning("Capability registry not available")
            return None

        # Collect all models with required capabilities
        candidates = []
        for service in caps.services.values():
            for model in service.get("models", []):
                model_key = model.get("key")
                model_caps = model.get("capabilities", {})

                # Check required capabilities
                has_all_required = all(
                    model_caps.get(cap, False) for cap in task_reqs.get("required", [])
                )

                if not has_all_required:
                    continue

                # Count preferred capabilities
                preferred_score = sum(
                    model_caps.get(cap, False) for cap in task_reqs.get("prefer", [])
                )

                # Prefer loaded models
                is_loaded = model.get("loaded", False)
                load_score = 10 if is_loaded else 0

                candidates.append(
                    {
                        "model_key": model_key,
                        "score": preferred_score + load_score,
                        "loaded": is_loaded,
                    }
                )

        if not candidates:
            logger.warning(f"No model available for task: {task_type}")
            return None

        # Sort by score (loaded + preferred capabilities)
        candidates.sort(key=lambda x: x["score"], reverse=True)
        selected = candidates[0]["model_key"]

        logger.info(f"Router selected {selected} for {task_type}")
        return selected

    async def select_image_model(self, preferences: Optional[Dict] = None) -> Optional[str]:
        """Select image generation model."""
        return await self.select_model("image_generation", preferences)

    async def select_chat_model(
        self, task: str = "general", preferences: Optional[Dict] = None
    ) -> Optional[str]:
        """Select chat model based on task (general, coding, vision, etc)."""
        task_type = f"chat_{task}"
        return await self.select_model(task_type, preferences)


router = ModelRouter()
