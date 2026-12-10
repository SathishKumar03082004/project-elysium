"""Autonomous citizen decision engine combining LLM reasoning and personality heuristics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from elysium.intelligence.llm_client import LLMClient


@dataclass
class CitizenDecision:
    activity: str
    location: str
    goal: str
    thought: str
    source: str = "heuristic"


class DecisionEngine:
    """Selects self-directed daily activities, destinations, goals, and thoughts."""

    EXPLORATION_SPOTS = {
        "Researcher": ["library", "observatory", "plaza"],
        "Engineer": ["workshop", "construction_site", "plaza"],
        "Farmer": ["farm", "market", "plaza"],
        "Teacher": ["library", "school", "plaza"],
        "Builder": ["construction_site", "market", "plaza"],
        "Doctor": ["clinic", "dining_hall", "plaza"],
        "Artist": ["studio", "plaza", "library"],
        "Scientist": ["observatory", "research_lab", "library"],
        "Merchant": ["market", "plaza", "dining_hall"],
        "Writer": ["library", "dining_hall", "plaza"],
    }

    ALL_LOCATIONS = [
        "home",
        "dining_hall",
        "plaza",
        "market",
        "research_lab",
        "observatory",
        "workshop",
        "construction_site",
        "school",
        "clinic",
        "studio",
        "library",
        "farm",
    ]

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        autonomous: bool = True,
        use_llm: bool = True,
    ) -> None:
        self.llm_client = llm_client
        self.autonomous = autonomous
        self.use_llm = use_llm

    def decide(
        self,
        citizen: Any,
        world_time: datetime,
        activity_system: Any,
        memory_system: Any | None = None,
        allow_llm: bool = False,
    ) -> CitizenDecision:
        """Choose the next validated activity, location, goal, and thought for a citizen."""
        if not self.autonomous:
            return CitizenDecision(
                activity="idle",
                location=citizen.location,
                goal="Await instructions",
                thought="Waiting quietly for the next instruction.",
                source="heuristic",
            )

        recent_memories = (
            [m.description for m in memory_system.get_recent_memories(citizen.citizen_id, limit=5)]
            if memory_system is not None
            else []
        )

        if (
            allow_llm
            and self.use_llm
            and self.llm_client is not None
            and self.llm_client.is_configured
        ):
            llm_decision = self._try_llm_decide(
                citizen,
                world_time,
                activity_system,
                recent_memories,
            )
            if llm_decision is not None:
                return llm_decision

        return self._heuristic_decide(
            citizen,
            world_time,
            activity_system,
            recent_memories,
        )

    def _try_llm_decide(
        self,
        citizen: Any,
        world_time: datetime,
        activity_system: Any,
        recent_memories: list[str],
    ) -> CitizenDecision | None:
        allowed_activities = [
            act
            for act in activity_system.ACTIVITIES
            if activity_system.can_perform(citizen, act)
        ]
        if not allowed_activities:
            return None

        payload = {
            "name": citizen.name,
            "occupation": citizen.occupation,
            "biography": citizen.biography,
            "world_time": world_time.strftime("%Y-%m-%d %H:%M"),
            "current_location": citizen.location,
            "life_state": citizen.life_state,
            "personality": {
                "curiosity": citizen.personality.curiosity,
                "creativity": citizen.personality.creativity,
                "sociability": citizen.personality.sociability,
                "discipline": citizen.personality.discipline,
                "confidence": citizen.personality.confidence,
                "empathy": citizen.personality.empathy,
            },
            "needs": {
                "energy": round(citizen.needs.energy, 1),
                "hunger": round(citizen.needs.hunger, 1),
                "happiness": round(citizen.needs.happiness, 1),
                "health": round(citizen.needs.health, 1),
                "social": round(citizen.needs.social, 1),
                "comfort": round(citizen.needs.comfort, 1),
            },
            "recent_memories": recent_memories,
            "allowed_activities": allowed_activities,
            "allowed_locations": self.ALL_LOCATIONS,
        }

        raw = self.llm_client.choose_action(payload)
        if not isinstance(raw, dict):
            return None

        activity = str(raw.get("activity", "")).lower().strip()
        if activity not in allowed_activities:
            return None

        location = str(raw.get("location", "")).lower().strip()
        if location not in self.ALL_LOCATIONS:
            location = activity_system.get_location_for_activity(citizen, activity)

        goal = str(raw.get("goal", "")).strip() or f"Do {activity}"
        thought = str(raw.get("thought", "")).strip() or f"Time to {activity} at {location}."

        return CitizenDecision(
            activity=activity,
            location=location,
            goal=goal[:48],
            thought=thought[:140],
            source="llm",
        )

    def _heuristic_decide(
        self,
        citizen: Any,
        world_time: datetime,
        activity_system: Any,
        recent_memories: list[str],
    ) -> CitizenDecision:
        needs = citizen.needs
        pers = citizen.personality
        hour = world_time.hour

        # 1. Urgent physiological needs take top priority
        if needs.hunger >= 65 and activity_system.can_perform(citizen, "eat"):
            return CitizenDecision(
                activity="eat",
                location="dining_hall",
                goal="Satisfy hunger",
                thought="My stomach is growling—heading to the Dining Hall for a meal.",
            )

        if needs.energy <= 30 and activity_system.can_perform(citizen, "sleep"):
            return CitizenDecision(
                activity="sleep",
                location="home",
                goal="Recover energy",
                thought="I'm running low on energy. Time to walk home and rest.",
            )

        # 2. Social need (extroverts seek company sooner)
        social_threshold = 55 if pers.sociability >= 75 else 70
        if needs.social >= social_threshold and activity_system.can_perform(citizen, "socialize"):
            spot = "market" if citizen.occupation == "Merchant" else "plaza"
            return CitizenDecision(
                activity="socialize",
                location=spot,
                goal="Connect with citizens",
                thought=f"I'd love some company—heading over to the {spot.replace('_', ' ')}.",
            )

        # 3. Nighttime sleep routine (22:00 - 06:00)
        if (hour >= 22 or hour < 6) and needs.energy < 90 and activity_system.can_perform(citizen, "sleep"):
            return CitizenDecision(
                activity="sleep",
                location="home",
                goal="Nighttime rest",
                thought="It's late in Elysium. Turning in for a good night's sleep.",
            )

        # 4. Midday lunch or walk break if citizen recently completed work
        worked_recently = any("Completed work" in m for m in recent_memories[:2])
        if (
            12 <= hour <= 13
            and needs.hunger >= 35
            and activity_system.can_perform(citizen, "eat")
        ):
            return CitizenDecision(
                activity="eat",
                location="dining_hall",
                goal="Midday lunch break",
                thought="Taking a lunch break at the Dining Hall to recharge.",
            )

        if (
            8 <= hour < 17
            and worked_recently
            and pers.discipline < 85
            and activity_system.can_perform(citizen, "walk")
        ):
            spot = self._pick_exploration_spot(citizen, hour)
            return CitizenDecision(
                activity="walk",
                location=spot,
                goal="Stretch and explore",
                thought=f"Stepping away from work for a refreshing walk to {spot.replace('_', ' ')}.",
            )

        # 5. Daytime work routine (08:00 - 17:00)
        if 8 <= hour < 17 and activity_system.can_perform(citizen, "work"):
            workplace = activity_system.get_location_for_activity(citizen, "work")
            return CitizenDecision(
                activity="work",
                location=workplace,
                goal=f"{citizen.occupation} duties",
                thought=f"Heading to the {workplace.replace('_', ' ')} for my {citizen.occupation.lower()} shift.",
            )

        # 6. Evening leisure (17:00 - 22:00): walk, socialize, or explore based on personality
        if 17 <= hour < 22:
            if pers.sociability >= 70 and activity_system.can_perform(citizen, "socialize"):
                return CitizenDecision(
                    activity="socialize",
                    location="plaza",
                    goal="Evening socializing",
                    thought="Great evening to catch up with neighbors at the Central Plaza.",
                )
            if (pers.curiosity >= 65 or pers.creativity >= 75) and activity_system.can_perform(citizen, "walk"):
                spot = self._pick_exploration_spot(citizen, hour)
                return CitizenDecision(
                    activity="walk",
                    location=spot,
                    goal=f"Explore {spot.replace('_', ' ')}",
                    thought=f"Going for an evening stroll toward the {spot.replace('_', ' ')}.",
                )

        # 7. Morning stroll or quiet home rest
        if 6 <= hour < 8 and activity_system.can_perform(citizen, "walk"):
            spot = self._pick_exploration_spot(citizen, hour)
            return CitizenDecision(
                activity="walk",
                location=spot,
                goal="Morning walk",
                thought=f"Starting the morning with a walk through {spot.replace('_', ' ')}.",
            )

        return CitizenDecision(
            activity="idle",
            location="home",
            goal="Relax at home",
            thought="Taking a quiet moment to unwind at home.",
        )

    def _pick_exploration_spot(self, citizen: Any, hour: int) -> str:
        spots = self.EXPLORATION_SPOTS.get(citizen.occupation, ["plaza", "library", "market"])
        return spots[hour % len(spots)]
