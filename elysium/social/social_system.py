"""Citizen relationship graph, conversations, and social awareness."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Relationship:
    citizen_a: str
    citizen_b: str
    affinity: float = 10.0
    interactions: int = 0
    last_topic: str = ""
    last_interaction_time: str = ""

    def __post_init__(self) -> None:
        if self.citizen_a > self.citizen_b:
            self.citizen_a, self.citizen_b = self.citizen_b, self.citizen_a
        self.affinity = max(-100.0, min(100.0, float(self.affinity)))

    @property
    def label(self) -> str:
        if self.affinity >= 65:
            return "close friend"
        if self.affinity >= 30:
            return "friend"
        if self.affinity >= 10:
            return "acquaintance"
        if self.affinity <= -25:
            return "strained"
        return "neutral"

    def other_id(self, citizen_id: str) -> str:
        return self.citizen_b if self.citizen_a == citizen_id else self.citizen_a

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Relationship:
        return cls(
            citizen_a=data["citizen_a"],
            citizen_b=data["citizen_b"],
            affinity=float(data.get("affinity", 10.0)),
            interactions=int(data.get("interactions", 0)),
            last_topic=data.get("last_topic", ""),
            last_interaction_time=data.get("last_interaction_time", ""),
        )


class SocialSystem:
    """Manages citizen-to-citizen conversations, affinity scores, and social feeds."""

    OCCUPATION_TOPICS = {
        # Tech AI Agent collaborations
        ("Software Architect", "Software Developer"): "reviewing microservices boundaries and clean code patterns",
        ("Software Developer", "QA Tester"): "triaging edge-case bugs and automated regression tests",
        ("Requirements Analyst", "Software Architect"): "translating user stories into system design specs",
        ("DevOps Engineer", "Backend Engineer"): "tuning CI/CD pipelines, containers, and database scaling",
        ("Cybersecurity Engineer", "AI/ML Engineer"): "securing AI agents, prompt pipelines, and API tokens",
        ("Game Developer", "Frontend Developer"): "polishing 3D WebGL shaders, animations, and responsive UI",
        ("Software Architect", "AI/ML Engineer"): "planning memory, RAG, and PPO agent orchestration",
        ("QA Tester", "Requirements Analyst"): "aligning acceptance criteria with automated test suites",
        # Legacy pairs
        ("Researcher", "Scientist"): "comparing field notes on Elysium's natural patterns",
        ("Artist", "Writer"): "brainstorming a story and mural for the Central Plaza",
        ("Engineer", "Builder"): "sketching upgrades for the city's workshops and homes",
        ("Farmer", "Merchant"): "planning fresh harvest deliveries for the Market",
        ("Doctor", "Teacher"): "discussing citizen wellness and community learning",
    }

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.relationships: dict[tuple[str, str], Relationship] = {}
        self.recent_conversations: list[dict[str, Any]] = []
        self.known_names: dict[str, str] = {}

    def register_names(self, names_by_id: dict[str, str]) -> None:
        self.known_names.update(names_by_id)

    @staticmethod
    def _pair_key(id_a: str, id_b: str) -> tuple[str, str]:
        return (id_a, id_b) if id_a <= id_b else (id_b, id_a)

    def get_relationship(self, id_a: str, id_b: str) -> Relationship:
        key = self._pair_key(id_a, id_b)
        if key not in self.relationships:
            self.relationships[key] = Relationship(citizen_a=key[0], citizen_b=key[1])
        return self.relationships[key]

    def get_relationships_for(
        self,
        citizen_id: str,
        registry: Any | None = None,
        limit: int = 5,
        citizen_names: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """Return a citizen's top relationships sorted by affinity."""
        entries: list[dict[str, Any]] = []
        for rel in self.relationships.values():
            if citizen_id not in (rel.citizen_a, rel.citizen_b):
                continue
            other_id = rel.other_id(citizen_id)
            other = registry.get(other_id) if registry is not None else None
            resolved_name = (
                other.name
                if other is not None
                else (citizen_names or {}).get(other_id) or self.known_names.get(other_id, other_id)
            )
            entries.append({
                "citizen_id": other_id,
                "name": resolved_name,
                "occupation": other.occupation if other is not None else "",
                "affinity": round(rel.affinity, 1),
                "label": rel.label,
                "interactions": rel.interactions,
                "last_topic": rel.last_topic,
            })
        entries.sort(key=lambda item: (item["affinity"], item["interactions"]), reverse=True)
        return entries[:limit]

    def best_companion_for(
        self,
        citizen: Any,
        candidates: list[Any],
    ) -> Any | None:
        """Pick the highest-affinity or most compatible companion from candidates."""
        best_citizen = None
        best_score = -1e9
        for other in candidates:
            if other.citizen_id == citizen.citizen_id or other.status != "alive":
                continue
            rel = self.get_relationship(citizen.citizen_id, other.citizen_id)
            empathy_bonus = (other.personality.empathy + other.personality.sociability) * 0.1
            score = rel.affinity + empathy_bonus
            if score > best_score:
                best_score = score
                best_citizen = other
        return best_citizen

    def interact(
        self,
        citizen_a: Any,
        citizen_b: Any,
        location: str,
        world_time: datetime | str,
        memory_system: Any | None = None,
        llm_client: Any | None = None,
        allow_llm: bool = False,
        learning_system: Any | None = None,
    ) -> dict[str, Any] | None:
        """Execute a social exchange between two citizens, updating affinity & memories."""
        if not self.enabled:
            return None
        if citizen_a.citizen_id == citizen_b.citizen_id:
            return None
        if citizen_a.status != "alive" or citizen_b.status != "alive":
            return None

        rel = self.get_relationship(citizen_a.citizen_id, citizen_b.citizen_id)
        ts = world_time.isoformat(timespec="seconds") if isinstance(world_time, datetime) else str(world_time)

        topic, line_a, line_b, source = self._generate_dialogue(
            citizen_a,
            citizen_b,
            location,
            rel,
            llm_client=llm_client,
            allow_llm=allow_llm,
        )

        # Compatibility-weighted affinity delta
        avg_empathy = (citizen_a.personality.empathy + citizen_b.personality.empathy) / 200.0
        avg_soc = (citizen_a.personality.sociability + citizen_b.personality.sociability) / 200.0
        delta = round(2.5 + avg_empathy * 3.5 + avg_soc * 2.5, 1)

        rel.affinity = max(-100.0, min(100.0, rel.affinity + delta))
        rel.interactions += 1
        rel.last_topic = topic
        rel.last_interaction_time = ts

        # Boost both citizens' happiness & ease social need
        for c in (citizen_a, citizen_b):
            c.needs.happiness = min(100.0, c.needs.happiness + 2.0)
            c.needs.social = max(0.0, c.needs.social - 8.0)

        citizen_a.current_thought = f'Told {citizen_b.name}: "{line_a}"'[:140]
        citizen_b.current_thought = f'Replied to {citizen_a.name}: "{line_b}"'[:140]

        if memory_system is not None:
            memory_system.record_event(
                citizen=citizen_a,
                event_type="social",
                description=f"Talked with {citizen_b.name} at {location} about {topic}.",
                world_time=world_time,
                importance=6,
                location=location,
                tags=["conversation", citizen_b.name.lower(), location],
            )
            memory_system.record_event(
                citizen=citizen_b,
                event_type="social",
                description=f"Talked with {citizen_a.name} at {location} about {topic}.",
                world_time=world_time,
                importance=6,
                location=location,
                tags=["conversation", citizen_a.name.lower(), location],
            )

        shared = None
        if learning_system is not None:
            shared = learning_system.share_knowledge(
                citizen_a,
                citizen_b,
                world_time=world_time,
                memory_system=memory_system,
            ) or learning_system.share_knowledge(
                citizen_b,
                citizen_a,
                world_time=world_time,
                memory_system=memory_system,
            )

        convo = {
            "timestamp": ts,
            "location": location,
            "speaker_a": citizen_a.name,
            "speaker_b": citizen_b.name,
            "topic": topic,
            "line_a": line_a,
            "line_b": line_b,
            "affinity": round(rel.affinity, 1),
            "label": rel.label,
            "source": source,
            "shared_knowledge": shared["topic"] if shared else None,
        }
        self.recent_conversations.insert(0, convo)
        self.recent_conversations = self.recent_conversations[:20]
        return convo

    def _generate_dialogue(
        self,
        a: Any,
        b: Any,
        location: str,
        rel: Relationship,
        llm_client: Any | None = None,
        allow_llm: bool = False,
    ) -> tuple[str, str, str, str]:
        if allow_llm and llm_client is not None and getattr(llm_client, "is_configured", False):
            dialogue = self._try_llm_dialogue(a, b, location, rel, llm_client)
            if dialogue is not None:
                return dialogue

        occ_pair = (a.occupation, b.occupation)
        rev_pair = (b.occupation, a.occupation)
        topic = (
            self.OCCUPATION_TOPICS.get(occ_pair)
            or self.OCCUPATION_TOPICS.get(rev_pair)
            or f"life around the {location.replace('_', ' ')}"
        )
        line_a = f"How has your {b.occupation.lower()} work been going today?"
        line_b = f"Busy as ever! Glad we could catch up about {topic}."
        return topic, line_a[:100], line_b[:100], "heuristic"

    @staticmethod
    def _try_llm_dialogue(
        a: Any,
        b: Any,
        location: str,
        rel: Relationship,
        llm_client: Any,
    ) -> tuple[str, str, str, str] | None:
        payload = {
            "location": location,
            "relationship": rel.label,
            "affinity": round(rel.affinity, 1),
            "citizen_a": {"name": a.name, "occupation": a.occupation, "mood_happiness": round(a.needs.happiness, 1)},
            "citizen_b": {"name": b.name, "occupation": b.occupation, "mood_happiness": round(b.needs.happiness, 1)},
        }
        try:
            client = llm_client._get_client()
            resp = client.chat.completions.create(
                model=llm_client.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Write a short natural 2-line conversation between two AI citizens "
                            "meeting in Project Elysium. Respond ONLY with JSON keys: "
                            '"topic" (3-7 words), "line_a" (<=90 chars), "line_b" (<=90 chars).'
                        ),
                    },
                    {"role": "user", "content": json.dumps(payload)},
                ],
                response_format={"type": "json_object"},
                temperature=0.8,
                max_tokens=140,
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            topic = str(data.get("topic", "")).strip()
            line_a = str(data.get("line_a", "")).strip()
            line_b = str(data.get("line_b", "")).strip()
            if topic and line_a and line_b:
                return topic[:60], line_a[:100], line_b[:100], "llm"
        except Exception as exc:
            logger.debug("LLM dialogue fallback triggered: %s", exc)
        return None

    def save(self, file_path: Path) -> None:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "relationships": [rel.to_dict() for rel in self.relationships.values()],
            "recent_conversations": self.recent_conversations[:20],
        }
        tmp = file_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=4, ensure_ascii=False)
        tmp.replace(file_path)

    @classmethod
    def load(cls, file_path: Path, enabled: bool = True) -> SocialSystem:
        system = cls(enabled=enabled)
        file_path = Path(file_path)
        if not file_path.exists():
            return system
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        for item in data.get("relationships", []):
            rel = Relationship.from_dict(item)
            system.relationships[(rel.citizen_a, rel.citizen_b)] = rel
        system.recent_conversations = list(data.get("recent_conversations", []))[:20]
        return system
