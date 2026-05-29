from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
from enum import Enum


class ServiceStatus(str, Enum):
    ONLINE   = "online"
    OFFLINE  = "offline"
    DEGRADED = "degraded"


@dataclass
class ModelResource:
    key: str
    display_name: str
    loaded: bool = False
    architecture: Optional[str] = None
    capabilities: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LoRAResource:
    key: str
    display_name: str
    default_weight: float = 1.0


@dataclass
class ServiceCapabilities:
    # LM Studio
    chat: bool = False
    streaming: bool = False
    stateful_chat: bool = False
    embeddings: bool = False
    function_calling: bool = False
    vision_chat: bool = False
    reasoning: bool = False

    # SwarmUI
    txt2img: bool = False
    img2img: bool = False
    inpainting: bool = False
    controlnet: bool = False
    lora: bool = False
    queue_monitoring: bool = False
    generation_history: bool = False


@dataclass
class ServiceCapabilityEntry:
    service_id: str
    service_type: str
    base_url: str
    display_name: str
    status: ServiceStatus = ServiceStatus.OFFLINE
    discovered_at: Optional[datetime] = None
    capabilities: ServiceCapabilities = field(default_factory=ServiceCapabilities)
    models: List[ModelResource] = field(default_factory=list)
    loras: List[LoRAResource] = field(default_factory=list)
    embedding_models: List[ModelResource] = field(default_factory=list)

    def to_client_dict(self) -> Dict[str, Any]:
        """Serialise for client consumption. Never includes credentials."""
        return {
            "service_id":    self.service_id,
            "service_type":  self.service_type,
            "display_name":  self.display_name,
            "status":        self.status.value,
            "discovered_at": self.discovered_at.isoformat() if self.discovered_at else None,
            "capabilities":  {
                k: v for k, v in self.capabilities.__dict__.items() if v
            },
            "models": [
                {"key": m.key, "display_name": m.display_name,
                 "loaded": m.loaded, "capabilities": m.capabilities}
                for m in self.models
            ],
            "loras": [
                {"key": l.key, "display_name": l.display_name,
                 "default_weight": l.default_weight}
                for l in self.loras
            ],
            "embedding_models": [
                {"key": m.key, "display_name": m.display_name, "loaded": m.loaded}
                for m in self.embedding_models
            ],
        }


class CapabilityRegistry:
    """
    Single source of truth for what connected services can do.
    Populated by connectors. Read by the API layer and Copilot Mode.
    Never holds credentials.
    """

    def __init__(self):
        self._services: Dict[str, ServiceCapabilityEntry] = {}

    def register(self, entry: ServiceCapabilityEntry) -> None:
        entry.discovered_at = datetime.now(timezone.utc)
        self._services[entry.service_id] = entry

    def update_status(self, service_id: str, status: ServiceStatus) -> None:
        if service_id in self._services:
            self._services[service_id].status = status

    def get(self, service_id: str) -> Optional[ServiceCapabilityEntry]:
        return self._services.get(service_id)

    def all(self) -> List[ServiceCapabilityEntry]:
        return list(self._services.values())

    def to_copilot_context(self) -> Dict[str, Any]:
        """
        Structured capability context for Copilot / orchestration layer.
        Compact JSON — not a free-text system prompt.
        """
        return {
            "available_services": {
                sid: {
                    "display_name": e.display_name,
                    "status": e.status.value,
                    "capabilities": [
                        k for k, v in e.capabilities.__dict__.items() if v
                    ],
                    "models": [
                        {
                            "key": m.key,
                            "display_name": m.display_name,
                            "loaded": m.loaded,
                            "capabilities": list(m.capabilities.keys()),
                        }
                        for m in e.models
                    ],
                    "loras": [
                        {"key": l.key, "display_name": l.display_name}
                        for l in e.loras
                    ],
                }
                for sid, e in self._services.items()
                if e.status == ServiceStatus.ONLINE
            }
        }


capability_registry = CapabilityRegistry()
