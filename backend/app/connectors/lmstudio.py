from __future__ import annotations
import logging
from datetime import datetime, timezone

from app.connectors.base import BaseConnector
from app.core.capability_registry import (
    capability_registry,
    ServiceCapabilityEntry,
    ServiceCapabilities,
    ModelResource,
    ServiceStatus,
)

logger = logging.getLogger(__name__)


class LMStudioConnector(BaseConnector):

    def _auth_headers(self) -> dict:
        if self._token:
            return {"Authorization": f"Bearer {self._token}"}
        return {}

    async def _ping(self) -> None:
        await self._get("/api/v1/models")

    async def discover(self) -> None:
        r = await self._get("/api/v1/models")
        data = r.json()

        models: list[ModelResource] = []
        embeddings: list[ModelResource] = []
        has_vision = False
        has_tools  = False
        has_reason = False

        for m in data.get("models", []):
            caps_raw = m.get("capabilities") or {}
            cap_dict = {}

            if m.get("type") == "embedding":
                embeddings.append(ModelResource(
                    key=m["key"],
                    display_name=m.get("display_name", m["key"]),
                    loaded=bool(m.get("loaded_instances")),
                ))
                continue

            # Parse per-model capabilities
            if caps_raw.get("vision"):
                cap_dict["vision"] = True
                has_vision = True
            if caps_raw.get("trained_for_tool_use"):
                cap_dict["tool_use"] = True
                has_tools = True
            if caps_raw.get("reasoning"):
                cap_dict["reasoning"] = True
                has_reason = True
            if m.get("max_context_length"):
                cap_dict["max_context"] = m["max_context_length"]

            models.append(ModelResource(
                key=m["key"],
                display_name=m.get("display_name", m["key"]),
                loaded=bool(m.get("loaded_instances")),
                architecture=m.get("architecture"),
                capabilities=cap_dict,
            ))

        entry = ServiceCapabilityEntry(
            service_id="lmstudio",
            service_type="lmstudio",
            base_url=self.base_url,
            display_name="LM Studio",
            status=ServiceStatus.ONLINE,
            discovered_at=datetime.now(timezone.utc),
            capabilities=ServiceCapabilities(
                chat=True,
                streaming=True,
                stateful_chat=True,
                embeddings=bool(embeddings),
                function_calling=has_tools,
                vision_chat=has_vision,
                reasoning=has_reason,
            ),
            models=models,
            embedding_models=embeddings,
        )

        capability_registry.register(entry)
        logger.info(
            f"[lmstudio] discovered {len(models)} models, "
            f"{len(embeddings)} embedding models"
        )

    # ── Proxy helpers (called by gateway) ─────────────────────────

    async def chat_stream(self, payload: dict):
        """Yields SSE chunks from /api/v1/chat with stream=True."""
        assert self._client
        payload["stream"] = True
        async with self._client.stream("POST", "/api/v1/chat", json=payload) as r:
            r.raise_for_status()
            async for chunk in r.aiter_bytes():
                yield chunk

    async def chat(self, payload: dict) -> dict:
        r = await self._post("/api/v1/chat", json=payload)
        return r.json()
