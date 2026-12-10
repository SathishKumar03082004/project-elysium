"""Data model for individual citizen memories."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class MemoryEntry:
    memory_id: str
    citizen_id: str
    timestamp: str
    event_type: str
    location: str
    description: str
    importance: int = 5
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.memory_id.strip():
            raise ValueError("Memory ID cannot be empty")
        if not self.citizen_id.strip():
            raise ValueError("Citizen ID cannot be empty")
        if not self.event_type.strip():
            raise ValueError("Event type cannot be empty")
        if not self.location.strip():
            raise ValueError("Location cannot be empty")
        if not self.description.strip():
            raise ValueError("Memory description cannot be empty")
        if not 1 <= int(self.importance) <= 10:
            raise ValueError("Memory importance must be between 1 and 10")
        self.importance = int(self.importance)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemoryEntry:
        return cls(
            memory_id=data["memory_id"],
            citizen_id=data["citizen_id"],
            timestamp=data["timestamp"],
            event_type=data["event_type"],
            location=data.get("location", "home"),
            description=data["description"],
            importance=int(data.get("importance", 5)),
            tags=list(data.get("tags", [])),
        )
