"""Persistent long-term memory vault for Elysium Master Agent with relevance recall."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "you", "your", "can", "will", "about",
    "into", "what", "when", "where", "who", "why", "how", "want", "need", "use",
    "make", "build", "give", "tell", "please", "could", "would", "should", "just",
}

_MEMORY_PATTERNS: tuple[tuple[str, str, int], ...] = (
    (r"\bremember (?:that )?(.+)", "fact", 9),
    (r"\bmy name is ([A-Za-z][A-Za-z0-9 _'-]{1,38})", "preference", 9),
    (r"\bcall me ([A-Za-z][A-Za-z0-9 _'-]{1,32})", "preference", 9),
    (r"\bi (?:prefer|like to use|always use|love using) (.+)", "preference", 8),
    (r"\balways (?:use|reply|respond|include|write) (.+)", "instruction", 8),
    (r"\bi(?:'m| am) (?:working on|building) (.+)", "project", 7),
    (r"\bmy (?:stack|tech stack|language|framework) is (.+)", "preference", 8),
)


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9_+#.-]{2,}", (text or "").lower())
    return {w for w in words if w not in _STOP_WORDS}


def _normalize_content(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip()).rstrip(".;")
    return clean[:320]


class NexusMemoryStore:
    """Stores, recalls, and persists long-term user/project/preference memories for Elysium."""

    MAX_MEMORIES = 200

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.memories: list[dict[str, Any]] = []
        self._counter = 1
        if self.path is not None and self.path.exists():
            self._load()

    def _next_id(self) -> str:
        mid = f"MEM-{self._counter:04d}"
        self._counter += 1
        return mid

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "counter": self._counter,
            "memories": self.memories[: self.MAX_MEMORIES],
        }
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)
        tmp.replace(self.path)

    def _load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        try:
            with open(self.path, "r", encoding="utf-8") as file:
                data = json.load(file)
            self._counter = max(1, int(data.get("counter", 1)))
            self.memories = list(data.get("memories", []))[: self.MAX_MEMORIES]
        except Exception:
            self.memories = []

    def add(
        self,
        content: str,
        category: str = "fact",
        importance: int = 6,
        session_id: str = "",
        world_time: datetime | str | None = None,
    ) -> dict[str, Any]:
        clean = _normalize_content(content)
        if not clean:
            raise ValueError("Memory content cannot be empty.")

        norm_key = clean.lower()
        for existing in self.memories:
            if existing.get("content", "").lower() == norm_key:
                existing["importance"] = max(int(existing.get("importance", 5)), int(importance))
                existing["updated_at"] = (
                    world_time.isoformat(timespec="seconds")
                    if isinstance(world_time, datetime)
                    else str(world_time or datetime.now().isoformat(timespec="seconds"))
                )
                self._save()
                return existing

        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time or datetime.now().isoformat(timespec="seconds"))
        )
        entry = {
            "memory_id": self._next_id(),
            "category": (category or "fact").lower().strip()[:24],
            "content": clean,
            "importance": max(1, min(10, int(importance))),
            "session_id": session_id,
            "timestamp": ts,
            "updated_at": ts,
        }
        self.memories.insert(0, entry)
        if len(self.memories) > self.MAX_MEMORIES:
            # Keep high-importance memories when pruning
            self.memories.sort(key=lambda m: (int(m.get("importance", 5)), m.get("updated_at", "")), reverse=True)
            self.memories = self.memories[: self.MAX_MEMORIES]
        self._save()
        return entry

    def delete(self, memory_id: str) -> bool:
        before = len(self.memories)
        self.memories = [m for m in self.memories if m.get("memory_id") != memory_id]
        if len(self.memories) != before:
            self._save()
            return True
        return False

    def clear(self) -> int:
        count = len(self.memories)
        self.memories = []
        self._save()
        return count

    def list_all(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self.memories[:limit])

    def extract_and_save(
        self,
        user_text: str,
        session_id: str = "",
        world_time: datetime | str | None = None,
    ) -> list[dict[str, Any]]:
        """Auto-extract preferences, facts, instructions, and project notes from user messages."""
        clean = (user_text or "").strip()
        if not clean:
            return []
        saved: list[dict[str, Any]] = []
        for pattern, category, importance in _MEMORY_PATTERNS:
            match = re.search(pattern, clean, flags=re.IGNORECASE)
            if not match:
                continue
            captured = match.group(1).strip(" .!?,")
            if len(captured) < 3 or len(captured) > 220:
                continue
            label = captured
            if category == "preference" and "my name is" in pattern:
                label = f"User's name is {captured}"
            elif category == "preference" and "call me" in pattern:
                label = f"User prefers to be called {captured}"
            elif category == "preference" and "my (?:stack" in pattern:
                label = f"User's preferred stack: {captured}"
            elif category == "instruction":
                label = f"Always {captured}"
            elif category == "project":
                label = f"User is building: {captured}"
            saved.append(
                self.add(
                    content=label,
                    category=category,
                    importance=importance,
                    session_id=session_id,
                    world_time=world_time,
                )
            )
            break
        return saved

    def extract_with_llm(
        self,
        user_text: str,
        llm_client: Any | None,
        session_id: str = "",
        world_time: datetime | str | None = None,
    ) -> list[dict[str, Any]]:
        """Use the live LLM to extract subtle, lasting user facts/preferences/rules."""
        clean = (user_text or "").strip()
        if (
            len(clean.split()) < 5
            or llm_client is None
            or not getattr(llm_client, "is_configured", False)
            or not hasattr(llm_client, "generate_json")
        ):
            return []
        # Skip pure command/question boilerplate to avoid noisy memories
        if clean.lower().startswith(("hi", "hello", "hey", "check ", "open ", "run ", "what is ", "who is ", "search ")):
            return []
        parsed, meta = llm_client.generate_json(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract up to 2 durable, reusable user facts, preferences, tech-stack choices, or standing rules "
                        "worth remembering across future chats. Ignore temporary questions or generic requests.\n"
                        'Respond ONLY with JSON: {"memories": [{"content": "...", "category": "preference|fact|instruction|project", "importance": 6-9}]}. '
                        'If nothing durable is present, return {"memories": []}.'
                    ),
                },
                {"role": "user", "content": clean[:600]},
            ],
            temperature=0.1,
            max_tokens=180,
        )
        if not isinstance(parsed, dict) or not meta:
            return []
        raw_items = parsed.get("memories")
        if not isinstance(raw_items, list):
            return []
        saved: list[dict[str, Any]] = []
        valid_cats = {"preference", "fact", "instruction", "project"}
        for item in raw_items[:2]:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content") or "").strip()
            if len(content) < 6 or len(content) > 220:
                continue
            cat = str(item.get("category") or "fact").lower().strip()
            if cat not in valid_cats:
                cat = "fact"
            try:
                imp = int(item.get("importance", 7))
            except (TypeError, ValueError):
                imp = 7
            saved.append(
                self.add(
                    content=content,
                    category=cat,
                    importance=max(5, min(10, imp)),
                    session_id=session_id,
                    world_time=world_time,
                )
            )
        return saved

    def recall(self, query: str, limit: int = 6) -> list[dict[str, Any]]:
        """Return top relevant memories ranked by keyword overlap, importance, and recency."""
        if not self.memories:
            return []
        q_tokens = _tokenize(query)
        scored: list[tuple[float, dict[str, Any]]] = []
        total = len(self.memories)
        for idx, mem in enumerate(self.memories):
            m_tokens = _tokenize(mem.get("content", "") + " " + mem.get("category", ""))
            overlap = len(q_tokens & m_tokens) if q_tokens else 0
            imp = float(mem.get("importance", 5))
            recency = (total - idx) / max(1, total)
            # Always keep high-importance preferences/instructions close to top
            sticky = 1.8 if mem.get("category") in {"preference", "instruction"} and imp >= 8 else 0.0
            score = overlap * 3.5 + imp * 0.45 + recency * 0.9 + sticky
            scored.append((score, mem))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:limit]]

    def format_for_prompt(self, query: str, limit: int = 6) -> str:
        recalled = self.recall(query, limit=limit)
        if not recalled:
            return ""
        lines = [f"- [{m.get('category', 'fact')}] {m.get('content', '')}" for m in recalled]
        return "\n".join(lines)
