"""High-level memory recording and reflection engine for Project Elysium."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from elysium.memory.memory_entry import MemoryEntry
from elysium.memory.memory_store import MemoryStore


class MemorySystem:
    """Observes citizen activities and life-state changes to record structured memories."""

    ACTIVITY_IMPORTANCE = {
        "work": 5,
        "socialize": 6,
        "eat": 4,
        "sleep": 4,
        "idle": 2,
    }

    LIFE_STATE_IMPORTANCE = {
        "healthy": 6,
        "strained": 7,
        "critical": 9,
        "deceased": 10,
    }

    def __init__(
        self,
        store: MemoryStore | None = None,
        enabled: bool = True,
        reflection_enabled: bool = False,
    ) -> None:
        self.store = store or MemoryStore()
        self.enabled = enabled
        self.reflection_enabled = reflection_enabled
        self._last_life_states: dict[str, str] = {}
        self._counter = self.store.next_sequence_number()

    def _next_id(self) -> str:
        memory_id = f"MEM-{self._counter:06d}"
        self._counter += 1
        return memory_id

    @staticmethod
    def _format_timestamp(world_time: datetime | str) -> str:
        if isinstance(world_time, datetime):
            return world_time.isoformat(timespec="seconds")
        return str(world_time)

    def record_event(
        self,
        citizen: Any,
        event_type: str,
        description: str,
        world_time: datetime | str,
        importance: int = 5,
        location: str | None = None,
        tags: list[str] | None = None,
    ) -> MemoryEntry | None:
        """Create and store a memory entry for a citizen if memory is enabled."""
        if not self.enabled:
            return None

        entry = MemoryEntry(
            memory_id=self._next_id(),
            citizen_id=citizen.citizen_id,
            timestamp=self._format_timestamp(world_time),
            event_type=event_type,
            location=location or citizen.location,
            description=description,
            importance=importance,
            tags=list(tags or []),
        )
        self.store.add(entry)
        return entry

    def ensure_arrival_memory(self, citizen: Any, world_time: datetime | str) -> None:
        """Record an initial arrival milestone if the citizen has no memories yet."""
        if not self.enabled or self.store.count(citizen.citizen_id) > 0:
            return

        self.record_event(
            citizen=citizen,
            event_type="milestone",
            description=(
                f"Arrived in Project Elysium as a {citizen.occupation} "
                f"at {citizen.location}."
            ),
            world_time=world_time,
            importance=8,
            tags=["origin", citizen.occupation.lower()],
        )
        self._last_life_states[citizen.citizen_id] = citizen.life_state

    def record_activity_completed(
        self,
        citizen: Any,
        activity: str,
        location: str,
        duration_hours: float,
        world_time: datetime | str,
    ) -> MemoryEntry | None:
        """Record completion of a meaningful citizen activity."""
        if not self.enabled or activity == "idle":
            return None

        importance = self.ACTIVITY_IMPORTANCE.get(activity, 4)
        description = (
            f"Completed {activity} at {location} "
            f"({duration_hours:.1f}h)."
        )
        entry = self.record_event(
            citizen=citizen,
            event_type="social" if activity == "socialize" else "activity",
            description=description,
            world_time=world_time,
            importance=importance,
            location=location,
            tags=[activity, location],
        )

        if self.reflection_enabled:
            self.maybe_reflect(citizen, world_time)

        return entry

    def record_state_transitions(
        self,
        citizen: Any,
        world_time: datetime | str,
    ) -> MemoryEntry | None:
        """Record changes in a citizen's life_state (e.g. healthy -> strained -> critical)."""
        if not self.enabled:
            return None

        current_state = citizen.life_state
        previous_state = self._last_life_states.get(citizen.citizen_id)
        self._last_life_states[citizen.citizen_id] = current_state

        if previous_state is None or previous_state == current_state:
            return None

        importance = self.LIFE_STATE_IMPORTANCE.get(current_state, 6)
        if current_state == "deceased":
            description = f"Collapsed at {citizen.location} and passed away."
        elif current_state == "critical":
            description = (
                f"Entered critical condition at {citizen.location} "
                f"(health {citizen.needs.health:.0f}, hunger {citizen.needs.hunger:.0f}, "
                f"energy {citizen.needs.energy:.0f})."
            )
        elif current_state == "strained":
            description = f"Started feeling strained while at {citizen.location}."
        else:
            description = f"Recovered to a healthy state at {citizen.location}."

        return self.record_event(
            citizen=citizen,
            event_type="life_state",
            description=description,
            world_time=world_time,
            importance=importance,
            tags=["life_state", current_state],
        )

    def maybe_reflect(
        self,
        citizen: Any,
        world_time: datetime | str,
        batch_size: int = 5,
    ) -> MemoryEntry | None:
        """Synthesize a reflection into long-term memory every batch_size short-term entries."""
        if not self.enabled or not self.reflection_enabled:
            return None

        recent = self.store.get_short_term(citizen.citizen_id, limit=batch_size)
        if len(recent) < batch_size:
            return None

        # Avoid reflecting on every single event after reaching batch_size.
        total_st = len(self.store.short_term.get(citizen.citizen_id, []))
        if total_st % batch_size != 0:
            return None

        locations = sorted({m.location for m in recent})
        types = sorted({m.event_type for m in recent})
        reflection = MemoryEntry(
            memory_id=self._next_id(),
            citizen_id=citizen.citizen_id,
            timestamp=self._format_timestamp(world_time),
            event_type="reflection",
            location=citizen.location,
            description=(
                f"Reflected on recent {', '.join(types)} experiences "
                f"across {', '.join(locations)}."
            ),
            importance=8,
            tags=["reflection", *locations],
        )
        self.store.add_long_term(reflection)
        return reflection

    def record_learned_memory(
        self,
        citizen: Any,
        topic: str,
        summary: str,
        world_time: datetime | str,
        source: str = "internet",
        importance: int = 8,
        tags: list[str] | None = None,
    ) -> MemoryEntry | None:
        """Store a newly learned fact or policy insight in both short-term and long-term memory."""
        if not self.enabled:
            return None

        clean_topic = topic.strip() or "New insight"
        description = f"Learned ({source}) [{clean_topic}]: {summary.strip()}"
        entry = MemoryEntry(
            memory_id=self._next_id(),
            citizen_id=citizen.citizen_id,
            timestamp=self._format_timestamp(world_time),
            event_type="learning",
            location=citizen.location,
            description=description,
            importance=max(1, min(10, int(importance))),
            tags=list({*(tags or []), "learning", source.lower(), clean_topic.lower()}),
        )
        self.store.add(entry)
        self.store.add_long_term(entry)
        return entry

    def recall_relevant(
        self,
        citizen_id: str,
        context_tags: list[str] | None = None,
        limit: int = 6,
    ) -> list[MemoryEntry]:
        """Recall memories ranked by importance, tag overlap, and learned knowledge."""
        candidates = self.store.get_recent(citizen_id, limit=50)
        if not candidates:
            return []

        tag_set = {t.lower() for t in (context_tags or []) if t}

        def _score(idx_entry: tuple[int, MemoryEntry]) -> float:
            idx, entry = idx_entry
            recency_bonus = max(0.0, (20 - idx) * 0.25)
            learning_bonus = 3.0 if entry.event_type in {"learning", "reflection"} else 0.0
            entry_tags = {t.lower() for t in entry.tags}
            overlap_bonus = len(tag_set & entry_tags) * 2.5
            return entry.importance + recency_bonus + learning_bonus + overlap_bonus

        ranked = sorted(enumerate(candidates), key=_score, reverse=True)
        return [entry for _, entry in ranked[:limit]]

    def get_recent_memories(self, citizen_id: str, limit: int = 10) -> list[MemoryEntry]:
        return self.store.get_recent(citizen_id, limit=limit)

    def save(self, file_path: Path) -> None:
        self.store.save(file_path)

    @classmethod
    def load(
        cls,
        file_path: Path,
        enabled: bool = True,
        short_term_limit: int = 20,
        reflection_enabled: bool = False,
    ) -> MemorySystem:
        store = MemoryStore.load(
            file_path=file_path,
            short_term_limit=short_term_limit,
        )
        return cls(
            store=store,
            enabled=enabled,
            reflection_enabled=reflection_enabled,
        )
