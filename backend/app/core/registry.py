from __future__ import annotations
import asyncio
import logging
from typing import Dict, Optional

from app.core.config import settings
from app.core.capability_registry import capability_registry, ServiceStatus

logger = logging.getLogger(__name__)


class ServiceRegistry:
    """
    Manages connector lifecycle: startup, discovery, health monitoring.
    Connectors register themselves here.
    Credentials live here — never in the capability registry.
    """

    def __init__(self):
        self._connectors: Dict[str, "BaseConnector"] = {}
        self._health_task: Optional[asyncio.Task] = None

    def register_connector(self, connector: "BaseConnector") -> None:
        self._connectors[connector.service_id] = connector

    async def startup(self) -> None:
        from app.connectors.lmstudio import LMStudioConnector
        from app.connectors.swarmui import SwarmUIConnector

        self.register_connector(LMStudioConnector(
            service_id="lmstudio",
            base_url=settings.lm_studio_url,
            token=settings.lm_studio_token,
        ))
        self.register_connector(SwarmUIConnector(
            service_id="swarmui",
            base_url=settings.swarmui_url,
            token=settings.swarmui_token,
        ))

        for connector in self._connectors.values():
            asyncio.create_task(connector.connect())

        self._health_task = asyncio.create_task(self._health_loop())

    async def shutdown(self) -> None:
        if self._health_task:
            self._health_task.cancel()
        for connector in self._connectors.values():
            await connector.disconnect()

    async def _health_loop(self) -> None:
        while True:
            await asyncio.sleep(30)
            for connector in self._connectors.values():
                asyncio.create_task(connector.health_check())

    def get_connector(self, service_id: str) -> Optional["BaseConnector"]:
        return self._connectors.get(service_id)


service_registry = ServiceRegistry()
