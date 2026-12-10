"""Persistent short-term and long-term memory storage for citizens."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from elysium.memory.memory_entry import MemoryEntry


class MemoryStore:
    """Stores per-citizen short-term and long-term memories with JSON persistence."""

    def __init__(
        self,
        short_term_limit: int = 20,
        promotion_threshold: int = 7,
    ) -> None:
        if short_term_limit <= 0:
            raise ValueError("short_term_limit must be greater than zero")
        if not 1 <= promotion_threshold <= 10:
            raise ValueError("promotion_threshold must be between 1 and 10")

        self.short_term_limit = short_term_limit
        self.promotion_threshold = promotion_threshold
        self.short_term: dict[str, list[MemoryEntry]] = {}
        self.long_term: dict[str, list[MemoryEntry]] = {}

    def add(self, entry: MemoryEntry) -> None:
        """Append a memory to short-term storage and prune overflow."""
        bucket = self.short_term.setdefault(entry.citizen_id, [])
        bucket.append(entry)

        while len(bucket) > self.short_term_limit:
            evicted = bucket.pop(0)
            if evicted.importance >= self.promotion_threshold:
                self._promote_long_term(evicted)

    def _promote_long_term(self, entry: MemoryEntry) -> None:
        lt_bucket = self.long_term.setdefault(entry.citizen_id, [])
        if all(existing.memory_id != entry.memory_id for existing in lt_bucket):
            lt_bucket.append(entry)

    def add_long_term(self, entry: MemoryEntry) -> None:
        """Directly store a high-level reflection or milestone in long-term memory."""
        self._promote_long_term(entry)

    def get_short_term(self, citizen_id: str, limit: int | None = None) -> list[MemoryEntry]:
        entries = list(reversed(self.short_term.get(citizen_id, [])))
        return entries[:limit] if limit is not None else entries

    def get_long_term(self, citizen_id: str, limit: int | None = None) -> list[MemoryEntry]:
        entries = list(reversed(self.long_term.get(citizen_id, [])))
        return entries[:limit] if limit is not None else entries

    def get_recent(self, citizen_id: str, limit: int = 10) -> list[MemoryEntry]:
        """Return newest memories combining short-term and long-term without duplicates."""
        seen: set[str] = set()
        combined: list[MemoryEntry] = []

        for entry in reversed(self.short_term.get(citizen_id, [])):
            if entry.memory_id not in seen:
                seen.add(entry.memory_id)
                combined.append(entry)

        for entry in reversed(self.long_term.get(citizen_id, [])):
            if entry.memory_id not in seen:
                seen.add(entry.memory_id)
                combined.append(entry)

        return combined[:limit]

    def get_important(
        self,
        citizen_id: str,
        min_importance: int = 7,
        limit: int = 10,
    ) -> list[MemoryEntry]:
        """Return memories meeting at least min_importance, sorted by importance then recency."""
        all_entries = self.get_recent(citizen_id, limit=1000)
        filtered = [e for e in all_entries if e.importance >= min_importance]
        filtered.sort(key=lambda e: e.importance, reverse=True)
        return filtered[:limit]

    def search(
        self,
        citizen_id: str,
        query: str = "",
        event_type: str | None = None,
        location: str | None = None,
        limit: int = 20,
    ) -> list[MemoryEntry]:
        """Filter a citizen's memories by text query, event_type, or location."""
        q = query.strip().lower()
        results: list[MemoryEntry] = []

        for entry in self.get_recent(citizen_id, limit=1000):
            if event_type and entry.event_type != event_type:
                continue
            if location and entry.location != location:
                continue
            if q and (
                q not in entry.description.lower()
                and not any(q in t.lower() for t in entry.tags)
            ):
                continue
            results.append(entry)
            if len(results) >= limit:
                break

        return results

    def count(self, citizen_id: str) -> int:
        return len(self.get_recent(citizen_id, limit=10000))

    def next_sequence_number(self) -> int:
        total = sum(len(v) for v in self.short_term.values()) + sum(
            len(v) for v in self.long_term.values()
        )
        return total + 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "short_term_limit": self.short_term_limit,
            "promotion_threshold": self.promotion_threshold,
            "short_term": {
                cid: [entry.to_dict() for entry in entries]
                for cid, entries in self.short_term.items()
            },
            "long_term": {
                cid: [entry.to_dict() for entry in entries]
                for cid, entries in self.long_term.items()
            },
        }

    def save(self, file_path: Path) -> None:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = file_path.with_suffix(".tmp")
        with open(temporary_path, "w", encoding="utf-8") as file:
            json.dump(self.to_dict(), file, indent=4, ensure_ascii=False)
        temporary_path.replace(file_path)

    @classmethod
    def load(
        cls,
        file_path: Path,
        short_term_limit: int = 20,
        promotion_threshold: int = 7,
    ) -> MemoryStore:
        file_path = Path(file_path)
        store = cls(
            short_term_limit=short_term_limit,
            promotion_threshold=promotion_threshold,
        )
        if not file_path.exists():
            return store

        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        for cid, entries in data.get("short_term", {}).items():
            store.short_term[cid] = [
                MemoryEntry.from_dict(item) for item in entries
            ][-short_term_limit:]

        for cid, entries in data.get("long_term", {}).items():
            store.long_term[cid] = [
                MemoryEntry.from_dict(item) for item in entries
            ]

        return store
