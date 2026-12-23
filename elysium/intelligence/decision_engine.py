"""Autonomous citizen decision engine combining LLM reasoning and utility-based cognition."""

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
    duration_hours: float | None = None
    social_target: str | None = None


class DecisionEngine:
    """Selects self-directed daily activities, destinations, durations, goals, and thoughts."""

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
        world_context: dict[str, Any] | None = None,
    ) -> CitizenDecision:
        """Choose the next validated activity, location, duration, goal, and thought."""
        if not self.autonomous:
            return CitizenDecision(
                activity="idle",
                location=citizen.location,
                goal="Await instructions",
                thought="Waiting quietly for the next instruction.",
                source="heuristic",
                duration_hours=1.0,
            )

        short_memories: list[str] = []
        long_memories: list[str] = []
        if memory_system is not None:
            short_memories = [
                m.description
                for m in memory_system.get_recent_memories(citizen.citizen_id, limit=6)
            ]
            long_memories = [
                m.description
                for m in memory_system.store.get_long_term(citizen.citizen_id, limit=3)
            ]

        context = world_context or {}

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
                short_memories,
                long_memories,
                context,
            )
            if llm_decision is not None:
                return llm_decision

        return self._utility_decide(
            citizen,
            world_time,
            activity_system,
            short_memories,
            context,
        )

    def _try_llm_decide(
        self,
        citizen: Any,
        world_time: datetime,
        activity_system: Any,
        recent_memories: list[str],
        long_term_memories: list[str],
        world_context: dict[str, Any],
    ) -> CitizenDecision | None:
        allowed_activities = [
            act
            for act in activity_system.ACTIVITIES
            if activity_system.can_perform(citizen, act)
        ]
        if not allowed_activities:
            return None

        nearby_by_loc = world_context.get("citizens_by_location", {})
        nearby_citizens = [
            name
            for name in nearby_by_loc.get(citizen.location, [])
            if name != citizen.name
        ]
        city_hotspots = {
            loc: names
            for loc, names in nearby_by_loc.items()
            if names and loc != citizen.location
        }

        payload = {
            "name": citizen.name,
            "occupation": citizen.occupation,
            "biography": citizen.biography,
            "world_time": world_time.strftime("%Y-%m-%d %H:%M"),
            "current_location": citizen.location,
            "previous_activity": citizen.current_activity,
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
            "nearby_citizens": nearby_citizens,
            "city_hotspots": city_hotspots,
            "recent_memories": recent_memories,
            "long_term_memories": long_term_memories,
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

        duration_hours: float | None = None
        if raw.get("duration_hours") is not None:
            try:
                parsed_dur = float(raw["duration_hours"])
                if parsed_dur > 0:
                    duration_hours = max(0.5, min(8.0, parsed_dur))
            except (TypeError, ValueError):
                duration_hours = None

        social_target = raw.get("social_target")
        if social_target is not None:
            social_target = str(social_target).strip() or None

        goal = str(raw.get("goal", "")).strip() or f"Do {activity}"
        thought = str(raw.get("thought", "")).strip() or f"Time to {activity} at {location}."

        return CitizenDecision(
            activity=activity,
            location=location,
            goal=goal[:48],
            thought=thought[:140],
            source="llm",
            duration_hours=duration_hours,
            social_target=social_target,
        )

    def _utility_decide(
        self,
        citizen: Any,
        world_time: datetime,
        activity_system: Any,
        recent_memories: list[str],
        world_context: dict[str, Any],
    ) -> CitizenDecision:
        """Score candidate actions across needs, personality, memories, time, and social context."""
        needs = citizen.needs
        pers = citizen.personality
        hour = world_time.hour

        # Critical physiological guardrails
        if needs.hunger >= 80 and activity_system.can_perform(citizen, "eat"):
            return CitizenDecision(
                activity="eat",
                location="dining_hall",
                goal="Urgent meal",
                thought="I'm starving—heading straight to the Dining Hall right now.",
                duration_hours=0.5,
            )

        if needs.energy <= 15 and activity_system.can_perform(citizen, "sleep"):
            return CitizenDecision(
                activity="sleep",
                location="home",
                goal="Deep recovery sleep",
                thought="I'm completely exhausted. I need to get home and sleep.",
                duration_hours=8.0,
            )

        citizens_by_loc: dict[str, list[str]] = world_context.get("citizens_by_location", {})
        candidates: list[tuple[float, CitizenDecision]] = []

        # 1. Eat candidate
        if activity_system.can_perform(citizen, "eat"):
            lunch_bonus = 28.0 if 11 <= hour <= 14 else (14.0 if 18 <= hour <= 20 else 0.0)
            hunger_score = (needs.hunger ** 1.15) * 1.15 + lunch_bonus
            if needs.hunger >= 65:
                hunger_score += 35.0
            dining_peers = [n for n in citizens_by_loc.get("dining_hall", []) if n != citizen.name]
            note = f" Maybe I'll see {dining_peers[0]} there." if dining_peers else ""
            candidates.append((
                hunger_score,
                CitizenDecision(
                    activity="eat",
                    location="dining_hall",
                    goal="Enjoy a meal",
                    thought=f"Heading to the Dining Hall to refuel.{note}"[:140],
                    duration_hours=0.5,
                ),
            ))

        # 2. Sleep candidate
        if activity_system.can_perform(citizen, "sleep"):
            night = hour >= 22 or hour < 6
            fatigue = max(0.0, 100.0 - needs.energy)
            sleep_score = fatigue * (1.25 if night else 0.75) + (48.0 if night and needs.energy < 90 else 0.0)
            if needs.energy <= 30:
                sleep_score += 40.0
            dur = 8.0 if (night or needs.energy <= 40) else 2.5
            goal = "Nighttime rest" if night else "Restorative nap"
            thought = (
                "It's late in Elysium—time to rest up for tomorrow."
                if night
                else "Taking a short rest at home to restore my energy."
            )
            candidates.append((
                sleep_score,
                CitizenDecision(
                    activity="sleep",
                    location="home",
                    goal=goal,
                    thought=thought,
                    duration_hours=dur,
                ),
            ))

        # 3. Socialize candidate (aware of where other citizens currently are)
        if activity_system.can_perform(citizen, "socialize"):
            best_spot, best_peers = self._best_social_spot(citizen, citizens_by_loc)
            extroversion = 0.75 + (pers.sociability / 100.0) * 0.65
            personality_social = (pers.sociability / 100.0) * 32.0
            evening_bonus = 26.0 if (17 <= hour <= 21 and pers.sociability >= 65) else (10.0 if 17 <= hour <= 21 else 0.0)
            crowd_bonus = min(18.0, len(best_peers) * 6.0)
            social_score = (needs.social * 1.1) * extroversion + personality_social + evening_bonus + crowd_bonus
            if needs.social >= (55 if pers.sociability >= 75 else 70):
                social_score += 30.0
            target = best_peers[0] if best_peers else None
            target_phrase = f" and catch up with {target}" if target else ""
            candidates.append((
                social_score,
                CitizenDecision(
                    activity="socialize",
                    location=best_spot,
                    goal=f"Meet at {best_spot.replace('_', ' ')}",
                    thought=f"Going to the {best_spot.replace('_', ' ')} to socialize{target_phrase}."[:140],
                    duration_hours=1.5 if pers.sociability >= 75 else 1.0,
                    social_target=target,
                ),
            ))

        # 4. Work candidate
        if activity_system.can_perform(citizen, "work"):
            workplace = activity_system.get_location_for_activity(citizen, "work")
            workday = 8 <= hour < 17
            discipline_factor = 0.7 + (pers.discipline / 100.0) * 0.65
            recent_work_count = sum(1 for m in recent_memories[:3] if "Completed work" in m)
            burnout_penalty = recent_work_count * (26.0 if pers.discipline < 85 else 12.0)
            work_score = (62.0 if workday else 14.0) * discipline_factor - burnout_penalty
            work_dur = 4.0 if pers.discipline >= 80 else 3.0
            candidates.append((
                work_score,
                CitizenDecision(
                    activity="work",
                    location=workplace,
                    goal=f"{citizen.occupation} duties",
                    thought=f"Focused on my {citizen.occupation.lower()} work at the {workplace.replace('_', ' ')}."[:140],
                    duration_hours=work_dur,
                ),
            ))

        # 5. Walk / Explore candidate (driven by curiosity, creativity, morning/evening)
        if activity_system.can_perform(citizen, "walk"):
            spot = self._pick_exploration_spot(citizen, hour, recent_memories)
            curiosity_bonus = ((pers.curiosity + pers.creativity) / 200.0) * 42.0
            stroll_time = 24.0 if (6 <= hour < 8 or 17 <= hour < 22) else 8.0
            happiness_need = max(0.0, 80.0 - needs.happiness) * 0.45
            recent_walk_penalty = 22.0 if any("Completed walk" in m for m in recent_memories[:2]) else 0.0
            walk_score = 18.0 + curiosity_bonus + stroll_time + happiness_need - recent_walk_penalty
            if 5 <= hour < 8:
                walk_thought = f"Watching the sunrise while walking toward the {spot.replace('_', ' ')}."
            elif 17 <= hour < 20:
                walk_thought = f"Enjoying the sunset glow on a stroll to the {spot.replace('_', ' ')}."
            else:
                walk_thought = f"Taking a refreshing walk toward the {spot.replace('_', ' ')}."
            candidates.append((
                walk_score,
                CitizenDecision(
                    activity="walk",
                    location=spot,
                    goal=f"Explore {spot.replace('_', ' ')}",
                    thought=walk_thought[:140],
                    duration_hours=0.5,
                ),
            ))

        # 6. Idle fallback candidate
        idle_score = 20.0 + (15.0 if needs.comfort < 50 else 0.0)
        candidates.append((
            idle_score,
            CitizenDecision(
                activity="idle",
                location="home",
                goal="Unwind at home",
                thought="Taking a quiet moment to reflect and unwind at home.",
                duration_hours=1.0,
            ),
        ))

        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    def _best_social_spot(
        self,
        citizen: Any,
        citizens_by_loc: dict[str, list[str]],
    ) -> tuple[str, list[str]]:
        preferred = ["plaza", "market", "dining_hall"]
        if citizen.occupation in {"Writer", "Teacher", "Researcher"}:
            preferred = ["plaza", "library", "dining_hall"]

        best_spot = preferred[0]
        best_peers: list[str] = []
        for spot in preferred:
            peers = [n for n in citizens_by_loc.get(spot, []) if n != citizen.name]
            if len(peers) > len(best_peers):
                best_spot = spot
                best_peers = peers
        return best_spot, best_peers

    def _pick_exploration_spot(
        self,
        citizen: Any,
        hour: int,
        recent_memories: list[str],
    ) -> str:
        spots = self.EXPLORATION_SPOTS.get(citizen.occupation, ["plaza", "library", "market"])
        # Prefer a spot not recently mentioned in memories
        for offset in range(len(spots)):
            candidate = spots[(hour + offset) % len(spots)]
            if not any(candidate in m for m in recent_memories[:2]):
                return candidate
        return spots[hour % len(spots)]
