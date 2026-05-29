from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.connectors.base import BaseConnector
from app.core.capability_registry import (
    capability_registry,
    ServiceCapabilityEntry,
    ServiceCapabilities,
    ModelResource,
    LoRAResource,
    ServiceStatus,
)

logger = logging.getLogger(__name__)


class SwarmUIConnector(BaseConnector):
    """
    SwarmUI requires a session_id for every request.
    Session renewal is handled transparently here.
    Credentials never leave this connector.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._session_id: Optional[str] = None

    def _auth_headers(self) -> dict:
        # swarm_token sent as cookie when accounts are enabled
        if self._token:
            return {"Cookie": f"swarm_token={self._token}"}
        return {}

    async def _ping(self) -> None:
        await self._swarm_post("/API/GetCurrentStatus", {})

    async def _get_new_session(self) -> str:
        assert self._client
        r = await self._client.post("/API/GetNewSession", json={})
        r.raise_for_status()
        self._session_id = r.json()["session_id"]
        return self._session_id

    async def _swarm_post(self, path: str, body: dict) -> dict:
        """Post with automatic session renewal on invalid_session_id."""
        if not self._session_id:
            await self._get_new_session()

        body["session_id"] = self._session_id
        r = await self._post(path, json=body)
        data = r.json()

        if data.get("error_id") == "invalid_session_id":
            await self._get_new_session()
            body["session_id"] = self._session_id
            r = await self._post(path, json=body)
            data = r.json()

        return data

    async def discover(self) -> None:
        await self._get_new_session()

        # Parallel discovery
        sd_data    = await self._swarm_post("/API/ListModels", {"path": "", "depth": 2, "subtype": "Stable-Diffusion"})
        lora_data  = await self._swarm_post("/API/ListModels", {"path": "", "depth": 2, "subtype": "LoRA"})
        loaded_data = await self._swarm_post("/API/ListLoadedModels", {})

        loaded_keys = {
            m.get("name", "") for m in loaded_data.get("models", [])
        }

        models: list[ModelResource] = []
        for m in sd_data.get("files", []):
            name = m.get("name", "")
            models.append(ModelResource(
                key=name,
                display_name=m.get("title") or name.split("/")[-1],
                loaded=(name in loaded_keys),
                architecture=m.get("architecture"),
            ))

        loras: list[LoRAResource] = []
        for l in lora_data.get("files", []):
            name = l.get("name", "")
            loras.append(LoRAResource(
                key=name,
                display_name=l.get("title") or name.split("/")[-1],
                default_weight=float(l.get("lora_default_weight", 1.0)),
            ))

        entry = ServiceCapabilityEntry(
            service_id="swarmui",
            service_type="swarmui",
            base_url=self.base_url,
            display_name="SwarmUI",
            status=ServiceStatus.ONLINE,
            discovered_at=datetime.now(timezone.utc),
            capabilities=ServiceCapabilities(
                txt2img=True,
                img2img=True,
                inpainting=True,
                lora=bool(loras),
                queue_monitoring=True,
                generation_history=True,
            ),
            models=models,
            loras=loras,
        )

        capability_registry.register(entry)
        logger.info(
            f"[swarmui] discovered {len(models)} models, {len(loras)} LoRAs"
        )

    # ── Proxy helpers (called by gateway) ─────────────────────────

    async def generate(self, payload: dict) -> dict:
        return await self._swarm_post("/API/GenerateText2Image", payload)

    async def get_status(self) -> dict:
        return await self._swarm_post("/API/GetCurrentStatus", {})

    async def list_images(self, path: str = "raw") -> dict:
        return await self._swarm_post("/API/ListImages", {"path": path, "depth": 1, "sortBy": "Date", "sortReverse": True})

    async def get_image_url(self, image_path: str) -> str:
        """Construct full image URL — never returned to client raw."""
        return f"{self.base_url}/{image_path}"
