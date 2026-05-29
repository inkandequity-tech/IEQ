from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from typing import Optional

import httpx

from app.core.capability_registry import (
    capability_registry, ServiceCapabilityEntry, ServiceStatus
)

logger = logging.getLogger(__name__)


class BaseConnector(ABC):
    """
    All service connectors implement this interface.
    Connectors own credentials. The capability registry never sees them.
    """

    def __init__(self, service_id: str, base_url: str, token: str = ""):
        self.service_id = service_id
        self.base_url   = base_url.rstrip("/")
        self._token     = token          # credential — stays in connector
        self._client: Optional[httpx.AsyncClient] = None

    # ── Lifecycle ──────────────────────────────────────────────────

    async def connect(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(30.0, connect=5.0),
            headers=self._auth_headers(),
        )
        try:
            await self.discover()
            capability_registry.update_status(self.service_id, ServiceStatus.ONLINE)
            logger.info(f"[{self.service_id}] connected and discovered")
        except Exception as exc:
            capability_registry.update_status(self.service_id, ServiceStatus.OFFLINE)
            logger.warning(f"[{self.service_id}] connection failed: {exc}")

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()
        capability_registry.update_status(self.service_id, ServiceStatus.OFFLINE)

    async def health_check(self) -> bool:
        try:
            await self._ping()
            capability_registry.update_status(self.service_id, ServiceStatus.ONLINE)
            return True
        except Exception:
            capability_registry.update_status(self.service_id, ServiceStatus.OFFLINE)
            return False

    # ── Abstract interface ─────────────────────────────────────────

    @abstractmethod
    async def discover(self) -> None:
        """
        Query the service, build a ServiceCapabilityEntry,
        and register it in the capability registry.
        """

    @abstractmethod
    async def _ping(self) -> None:
        """Lightweight liveness check."""

    @abstractmethod
    def _auth_headers(self) -> dict:
        """Return auth headers for outbound requests."""

    # ── Shared helpers ─────────────────────────────────────────────

    async def _get(self, path: str, **kwargs) -> httpx.Response:
        assert self._client
        r = await self._client.get(path, **kwargs)
        r.raise_for_status()
        return r

    async def _post(self, path: str, **kwargs) -> httpx.Response:
        assert self._client
        r = await self._client.post(path, **kwargs)
        r.raise_for_status()
        return r
