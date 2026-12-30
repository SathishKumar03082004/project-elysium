"""Direct human-to-AI citizen conversation engine with memory, grounding, and action intents."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from elysium.intelligence.llm_client import LLMClient
from elysium.intelligence.role_agent import (
    build_team_roster,
    generate_role_deliverable,
    get_role_profile,
    is_role_dev_task,
)


class ChatEngine:
    """Handles multi-turn conversations between the user and individual AI citizens."""

    MAX_HISTORY_PER_CITIZEN = 40
    MAX_FEED_ITEMS = 25

    LOCATION_ALIASES: dict[str, str] = {
        "home": "home",
        "house": "home",
        "dining hall": "dining_hall",
        "dining_hall": "dining_hall",
        "cafe": "dining_hall",
        "restaurant": "dining_hall",
        "plaza": "plaza",
        "central plaza": "plaza",
        "market": "market",
        "research lab": "research_lab",
        "research_lab": "research_lab",
        "lab": "research_lab",
        "observatory": "observatory",
        "workshop": "workshop",
        "construction site": "construction_site",
        "construction_site": "construction_site",
        "school": "school",
        "clinic": "clinic",
        "hospital": "clinic",
        "studio": "studio",
        "library": "library",
        "farm": "farm",
    }

    ACTION_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("eat", ("go eat", "get food", "grab a meal", "grab food", "have lunch", "have dinner", "eat something", "you should eat")),
        ("sleep", ("go sleep", "go to sleep", "take a nap", "get some rest", "get some sleep", "rest up", "go to bed")),
        ("work", ("go work", "go to work", "back to work", "start working", "keep working", "do your work")),
        ("walk", ("go for a walk", "take a walk", "go walk", "stroll around", "explore", "take a break", "get fresh air")),
        ("socialize", ("socialize", "talk to someone", "meet friends", "go hang out", "chat with others", "visit friends")),
        ("idle", ("relax at home", "just chill", "sit back", "unwind")),
    )

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client
        self.history: dict[str, list[dict[str, Any]]] = {}
        self.recent_exchanges: list[dict[str, Any]] = []

    def get_history(self, citizen_id: str, limit: int = 30) -> list[dict[str, Any]]:
        """Return recent chronological chat messages for a citizen."""
        items = self.history.get(citizen_id, [])
        return list(items[-limit:]) if limit > 0 else []

    def get_recent_exchanges(self, limit: int = 15) -> list[dict[str, Any]]:
        """Return latest user-citizen conversation exchanges across the city."""
        return list(self.recent_exchanges[:limit])

    def get_active_context(self, citizen_id: str) -> dict[str, Any] | None:
        """Return the latest active development feature/deliverable context for a citizen."""
        for msg in reversed(self.history.get(citizen_id, [])):
            rd = msg.get("role_deliverable")
            if isinstance(rd, dict) and rd.get("feature"):
                return dict(rd)
        return None

    def talk(
        self,
        citizen: Any,
        message: str,
        world_time: datetime | str,
        activity_system: Any,
        memory_system: Any | None = None,
        social_system: Any | None = None,
        learning_system: Any | None = None,
        world_context: dict[str, Any] | None = None,
        allow_llm: bool = True,
        allow_web: bool = True,
        laptop_agent: Any | None = None,
        allow_agent: bool = False,
        sender_name: str = "You",
    ) -> dict[str, Any]:
        """Send a message to a citizen, update their needs/memory/state, and return their reply."""
        if citizen.status != "alive":
            raise ValueError(f"{citizen.name} is no longer alive and cannot respond.")

        clean_message = str(message).strip()
        if not clean_message:
            raise ValueError("Message cannot be empty.")
        clean_message = clean_message[:500]

        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time)
        )

        allowed_activities = [
            act
            for act in activity_system.ACTIVITIES
            if activity_system.can_perform(citizen, act)
        ]
        allowed_locations = sorted(self.LOCATION_ALIASES.values())
        allowed_locations = list(dict.fromkeys(allowed_locations))

        model = (
            learning_system.get_model(citizen.citizen_id)
            if learning_system is not None
            else None
        )
        dp = model.domain_progress(citizen.occupation) if model is not None else None
        relationships = (
            social_system.get_relationships_for(
                citizen.citizen_id,
                limit=5,
                citizen_names=(world_context or {}).get("citizen_names"),
            )
            if social_system is not None
            else []
        )

        keywords = [w for w in re.findall(r"[a-zA-Z]{3,}", clean_message.lower()) if w not in {"the", "and", "you", "are", "for", "with", "that", "what", "how", "can", "did", "have"}]
        recalled = []
        if memory_system is not None:
            context_tags = [citizen.location, citizen.occupation.lower(), "chat", *keywords[:5]]
            recalled = (
                memory_system.recall_relevant(citizen.citizen_id, context_tags=context_tags, limit=6)
                if hasattr(memory_system, "recall_relevant")
                else memory_system.get_recent_memories(citizen.citizen_id, limit=6)
            )

        history = self.get_history(citizen.citizen_id, limit=8)

        # Direct Laptop AI Agent task execution (never triggered by indirect web text!)
        agent_action: dict[str, Any] | None = None
        if laptop_agent is not None:
            agent_action = laptop_agent.handle_message(
                clean_message,
                citizen_name=citizen.name,
                allow_agent=allow_agent,
            )

        if agent_action is not None:
            status = agent_action["status"]
            output_txt = (agent_action.get("output") or "").strip()
            if status == "executed":
                reply = f"Done! **{agent_action['summary']}**"
                if output_txt:
                    reply += f"\n\n```\n{output_txt[:1000]}\n```"
                reply += "\n\nNeed me to run another laptop task or explain anything else?"
                mood = "focused"
            elif status == "needs_confirmation":
                reply = (
                    f"Before I run this on your laptop, please confirm:\n\n"
                    f"- **Action:** {agent_action['summary']}\n"
                    f"- **Risk:** High (requires your explicit approval)\n\n"
                    f"Click **Approve & Run** below if you want me to proceed, or **Cancel** to skip."
                )
                mood = "cautious"
            elif status == "blocked":
                reply = f"I didn't run that: **{agent_action['summary']}**\n\n{output_txt}"
                mood = "cautious"
            else:
                reply = f"I tried to complete that task, but hit an error: **{agent_action['summary']}**"
                mood = "thoughtful"

            source = "agent"
            thought = f"Laptop task ({status}): {agent_action['summary']}"[:140]
            citizen.current_thought = thought
            citizen.needs.social = max(0.0, citizen.needs.social - 6.0)
            if memory_system is not None:
                memory_system.record_event(
                    citizen=citizen,
                    event_type="task",
                    description=f"Laptop Agent ({status}): {clean_message[:80]} -> {agent_action['summary'][:100]}",
                    world_time=world_time,
                    importance=7,
                    location=citizen.location,
                    tags=["agent", "laptop", agent_action["tool"], status],
                )
            user_entry = {
                "role": "user",
                "sender": sender_name,
                "text": clean_message,
                "timestamp": ts,
            }
            ai_entry = {
                "role": "assistant",
                "sender": citizen.name,
                "citizen_id": citizen.citizen_id,
                "text": reply[:2600],
                "mood": mood,
                "source": source,
                "timestamp": ts,
                "action_taken": None,
                "learned_web": None,
                "agent_action": agent_action,
            }
            thread = self.history.setdefault(citizen.citizen_id, [])
            thread.extend([user_entry, ai_entry])
            if len(thread) > self.MAX_HISTORY_PER_CITIZEN:
                self.history[citizen.citizen_id] = thread[-self.MAX_HISTORY_PER_CITIZEN :]
            exchange = {
                "citizen_id": citizen.citizen_id,
                "citizen_name": citizen.name,
                "occupation": citizen.occupation,
                "location": citizen.location,
                "sender": sender_name,
                "message": clean_message,
                "reply": reply[:2600],
                "mood": mood,
                "source": source,
                "timestamp": ts,
                "action_taken": None,
                "learned_web": None,
                "agent_action": agent_action,
            }
            self.recent_exchanges.insert(0, exchange)
            self.recent_exchanges = self.recent_exchanges[: self.MAX_FEED_ITEMS]
            return exchange

        # Role-based software development task execution (Mira codes, Omar backends, Arin architects, Kiran tests, etc.)
        role_profile = get_role_profile(citizen.occupation)
        active_ctx = self.get_active_context(citizen.citizen_id)
        active_feature = active_ctx.get("feature") if active_ctx else None
        if is_role_dev_task(clean_message, citizen.occupation):
            deliv = generate_role_deliverable(
                citizen=citizen,
                message=clean_message,
                active_context=active_feature,
            )
            role_deliverable = deliv["role_deliverable"]
            reply = deliv["reply"][:2600]
            mood = deliv["mood"]
            source = "role-agent"
            thought = deliv["thought"][:140]

            if (
                allow_llm
                and self.llm_client is not None
                and self.llm_client.is_configured
            ):
                payload = self._build_llm_payload(
                    citizen=citizen,
                    message=clean_message,
                    sender_name=sender_name,
                    world_time=ts,
                    recalled_memories=recalled,
                    relationships=relationships,
                    model=model,
                    domain_progress=dp,
                    recent_history=history,
                    allowed_activities=allowed_activities,
                    allowed_locations=allowed_locations,
                    learned_web=None,
                    role_profile=role_profile,
                    active_dev_context=active_ctx,
                )
                llm_raw = self.llm_client.chat_with_citizen(payload)
                parsed = self._parse_llm_response(llm_raw, allowed_activities, allowed_locations)
                if parsed is not None:
                    reply = parsed["reply"][:2600]
                    mood = parsed["mood"][:24]
                    thought = (parsed.get("thought") or thought)[:140]
                    source = "llm"

            citizen.current_thought = thought
            citizen.current_goal = f"{role_deliverable['deliverable_type']}: {role_deliverable['feature']}"[:48]
            citizen.needs.social = max(0.0, citizen.needs.social - 8.0)
            citizen.needs.happiness = min(100.0, citizen.needs.happiness + 3.0)

            if memory_system is not None:
                memory_system.record_event(
                    citizen=citizen,
                    event_type="task",
                    description=(
                        f"{citizen.occupation} deliverable ({role_deliverable['deliverable_type']}) "
                        f"for '{role_deliverable['feature']}': {clean_message[:90]}"
                    ),
                    world_time=world_time,
                    importance=8,
                    location=citizen.location,
                    tags=["role", "development", citizen.occupation.lower(), role_deliverable["feature"].lower()],
                )

            user_entry = {
                "role": "user",
                "sender": sender_name,
                "text": clean_message,
                "timestamp": ts,
            }
            ai_entry = {
                "role": "assistant",
                "sender": citizen.name,
                "citizen_id": citizen.citizen_id,
                "text": reply,
                "mood": mood,
                "source": source,
                "timestamp": ts,
                "action_taken": None,
                "learned_web": None,
                "agent_action": None,
                "role_deliverable": role_deliverable,
            }
            thread = self.history.setdefault(citizen.citizen_id, [])
            thread.extend([user_entry, ai_entry])
            if len(thread) > self.MAX_HISTORY_PER_CITIZEN:
                self.history[citizen.citizen_id] = thread[-self.MAX_HISTORY_PER_CITIZEN :]
            exchange = {
                "citizen_id": citizen.citizen_id,
                "citizen_name": citizen.name,
                "occupation": citizen.occupation,
                "location": citizen.location,
                "sender": sender_name,
                "message": clean_message,
                "reply": reply,
                "mood": mood,
                "source": source,
                "timestamp": ts,
                "action_taken": None,
                "learned_web": None,
                "agent_action": None,
                "role_deliverable": role_deliverable,
            }
            self.recent_exchanges.insert(0, exchange)
            self.recent_exchanges = self.recent_exchanges[: self.MAX_FEED_ITEMS]
            return exchange

        # Live internet learning when the user asks a question, bare topic, follow-up, or URL
        learned_web: dict[str, Any] | None = None
        web_lookup_failed: str | None = None
        follow_up_mode = self._detect_follow_up_mode(clean_message)
        if follow_up_mode:
            last_topic_info = self._last_learned_in_history(history, model)
            if last_topic_info is not None:
                learned_web = {
                    **last_topic_info,
                    "newly_learned": False,
                    "follow_up_mode": follow_up_mode,
                }

        if learned_web is None and allow_web and learning_system is not None:
            query_topic, force_web = self._extract_query_topic(clean_message)
            if query_topic:
                existing = self._find_known_topic(model, query_topic)
                if existing is not None and not force_web:
                    learned_web = {
                        "topic": existing.get("topic", query_topic),
                        "summary": existing.get("summary", ""),
                        "full_content": existing.get("full_content", "") or existing.get("summary", ""),
                        "key_points": list(existing.get("key_points", []))[:6],
                        "url": existing.get("source_url", ""),
                        "source": existing.get("source", "memory"),
                        "sources": list(existing.get("sources", []))[:4],
                        "domain": existing.get("domain", ""),
                        "in_domain": bool(existing.get("in_domain")),
                        "newly_learned": False,
                    }
                else:
                    try:
                        fetched = learning_system.learn_from_internet(
                            citizen=citizen,
                            topic=query_topic,
                            world_time=world_time,
                            memory_system=memory_system,
                            llm_client=None,
                            allow_curriculum_fallback=False,
                            allow_web=True,
                        )
                        learned_web = {
                            "topic": fetched["topic"],
                            "summary": fetched["summary"],
                            "full_content": fetched.get("full_content", "") or fetched["summary"],
                            "key_points": list(fetched.get("key_points", []))[:6],
                            "url": fetched.get("source_url", ""),
                            "source": fetched.get("source", "web"),
                            "sources": list(fetched.get("sources", []))[:4],
                            "domain": fetched.get("domain", ""),
                            "in_domain": bool(fetched.get("in_domain")),
                            "newly_learned": True,
                        }
                        # Refresh domain progress after storing the newly learned topic
                        dp = model.domain_progress(citizen.occupation) if model is not None else dp
                    except (ConnectionError, ValueError):
                        web_lookup_failed = query_topic

        result: dict[str, Any] | None = None
        source = "heuristic"
        if (
            allow_llm
            and self.llm_client is not None
            and self.llm_client.is_configured
        ):
            payload = self._build_llm_payload(
                citizen=citizen,
                message=clean_message,
                sender_name=sender_name,
                world_time=ts,
                recalled_memories=recalled,
                relationships=relationships,
                model=model,
                domain_progress=dp,
                recent_history=history,
                allowed_activities=allowed_activities,
                allowed_locations=allowed_locations,
                learned_web=learned_web,
                role_profile=role_profile,
                active_dev_context=active_ctx,
            )
            llm_raw = self.llm_client.chat_with_citizen(payload)
            result = self._parse_llm_response(llm_raw, allowed_activities, allowed_locations)
            if result is not None:
                source = "llm"

        if result is None:
            result = self._heuristic_reply(
                citizen=citizen,
                message=clean_message,
                recalled_memories=recalled,
                relationships=relationships,
                model=model,
                domain_progress=dp,
                allowed_activities=allowed_activities,
                allowed_locations=allowed_locations,
                learned_web=learned_web,
                web_lookup_failed=web_lookup_failed,
            )

        reply = result["reply"][:2600]
        mood = result["mood"][:24]
        thought = result.get("thought") or f'Chatted with {sender_name}: "{clean_message[:60]}"'
        action_intent = result.get("action_intent")
        location_intent = result.get("location_intent")

        # Social/emotional effect from real interaction
        lower_msg = clean_message.lower()
        warm = any(
            phrase in lower_msg
            for phrase in ("thank", "proud", "great job", "awesome", "nice", "good job", "love", "appreciate", "well done", "smart", "amazing")
        )
        citizen.needs.social = max(0.0, citizen.needs.social - 10.0)
        citizen.needs.happiness = min(100.0, citizen.needs.happiness + (5.0 if warm else 3.0))

        action_taken: dict[str, Any] | None = None
        if action_intent and action_intent in allowed_activities:
            chosen_loc = location_intent or activity_system.get_location_for_activity(citizen, action_intent)
            dur = 0.5 if action_intent in {"eat", "walk"} else (8.0 if action_intent == "sleep" else 1.5)
            activity_system.start_activity(
                citizen,
                action_intent,
                duration_hours=dur,
                location=chosen_loc,
                thought=thought[:140],
                goal=f"Follow {sender_name}'s chat: {action_intent}"[:48],
                decision_source=source,
            )
            action_taken = {
                "activity": action_intent,
                "location": citizen.location,
                "duration_hours": dur,
            }
        elif location_intent and location_intent in allowed_locations and location_intent != citizen.location:
            activity_system.start_activity(
                citizen,
                "walk",
                duration_hours=0.5,
                location=location_intent,
                thought=thought[:140],
                goal=f"Walk to {location_intent.replace('_', ' ')}"[:48],
                decision_source=source,
            )
            action_taken = {
                "activity": "walk",
                "location": citizen.location,
                "duration_hours": 0.5,
            }
        else:
            citizen.current_thought = thought[:140]

        if memory_system is not None:
            mem_desc = (
                f'Talked with {sender_name} at {citizen.location}: '
                f'"{clean_message[:90]}" -> replied "{reply[:110]}"'
            )
            if action_taken:
                mem_desc += f" (started {action_taken['activity']} at {action_taken['location']})"
            memory_system.record_event(
                citizen=citizen,
                event_type="social",
                description=mem_desc,
                world_time=world_time,
                importance=7,
                location=citizen.location,
                tags=["chat", "conversation", "visitor", citizen.location, *keywords[:3]],
            )

        user_entry = {
            "role": "user",
            "sender": sender_name,
            "text": clean_message,
            "timestamp": ts,
        }
        ai_entry = {
            "role": "assistant",
            "sender": citizen.name,
            "citizen_id": citizen.citizen_id,
            "text": reply,
            "mood": mood,
            "source": source,
            "timestamp": ts,
            "action_taken": action_taken,
            "learned_web": learned_web,
        }
        thread = self.history.setdefault(citizen.citizen_id, [])
        thread.extend([user_entry, ai_entry])
        if len(thread) > self.MAX_HISTORY_PER_CITIZEN:
            self.history[citizen.citizen_id] = thread[-self.MAX_HISTORY_PER_CITIZEN :]

        exchange = {
            "citizen_id": citizen.citizen_id,
            "citizen_name": citizen.name,
            "occupation": citizen.occupation,
            "location": citizen.location,
            "sender": sender_name,
            "message": clean_message,
            "reply": reply,
            "mood": mood,
            "source": source,
            "timestamp": ts,
            "action_taken": action_taken,
            "learned_web": learned_web,
        }
        self.recent_exchanges.insert(0, exchange)
        self.recent_exchanges = self.recent_exchanges[: self.MAX_FEED_ITEMS]
        return exchange

    def _build_llm_payload(
        self,
        citizen: Any,
        message: str,
        sender_name: str,
        world_time: str,
        recalled_memories: list[Any],
        relationships: list[dict[str, Any]],
        model: Any | None,
        domain_progress: dict[str, Any] | None,
        recent_history: list[dict[str, Any]],
        allowed_activities: list[str],
        allowed_locations: list[str],
        learned_web: dict[str, Any] | None = None,
        role_profile: dict[str, Any] | None = None,
        active_dev_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "visitor_name": sender_name,
            "visitor_message": message,
            "world_time": world_time,
            "citizen": {
                "name": citizen.name,
                "age": citizen.age,
                "occupation": citizen.occupation,
                "biography": citizen.biography,
                "life_state": citizen.life_state,
                "location": citizen.location,
                "current_activity": citizen.current_activity,
                "current_goal": citizen.current_goal,
                "current_thought": citizen.current_thought,
                "planned_next": list(getattr(citizen, "planned_next", [])),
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
            },
            "domain_progress": (
                {
                    "domain": domain_progress["domain"],
                    "learned_count": domain_progress["learned_count"],
                    "total_topics": domain_progress["total_topics"],
                    "mastery_pct": domain_progress["mastery_pct"],
                    "skill_level": domain_progress["skill_level"],
                }
                if domain_progress
                else None
            ),
            "learned_knowledge": (
                [
                    {"topic": k["topic"], "summary": k["summary"][:200], "in_domain": bool(k.get("in_domain"))}
                    for k in model.knowledge[:6]
                ]
                if model is not None
                else []
            ),
            "just_learned_from_internet": learned_web,
            "role_profile": role_profile or get_role_profile(citizen.occupation),
            "team_roster": build_team_roster(),
            "active_dev_context": active_dev_context,
            "ppo_metrics": (
                {
                    "updates": model.ppo.updates,
                    "insights": model.learned_insights(),
                }
                if model is not None and model.ppo is not None and model.ppo.updates > 0
                else None
            ),
            "relationships": relationships,
            "relevant_memories": [m.description for m in recalled_memories],
            "recent_chat_history": [
                {"role": m["role"], "text": m["text"]} for m in recent_history
            ],
            "allowed_activities": allowed_activities,
            "allowed_locations": allowed_locations,
        }

    @staticmethod
    def _parse_llm_response(
        raw: dict[str, Any] | None,
        allowed_activities: list[str],
        allowed_locations: list[str],
    ) -> dict[str, Any] | None:
        if not isinstance(raw, dict):
            return None
        reply = str(raw.get("reply", "")).strip()
        if not reply:
            return None

        mood = str(raw.get("mood", "thoughtful")).strip() or "thoughtful"
        raw_action = raw.get("action_intent")
        action_intent = (
            str(raw_action).lower().strip()
            if isinstance(raw_action, str) and str(raw_action).lower().strip() in allowed_activities
            else None
        )
        raw_loc = raw.get("location_intent")
        location_intent = (
            str(raw_loc).lower().strip()
            if isinstance(raw_loc, str) and str(raw_loc).lower().strip() in allowed_locations
            else None
        )
        thought = str(raw.get("thought", "")).strip() or None
        return {
            "reply": reply,
            "mood": mood,
            "action_intent": action_intent,
            "location_intent": location_intent,
            "thought": thought,
        }

    def _detect_intents(
        self,
        lower_msg: str,
        allowed_activities: list[str],
    ) -> tuple[str | None, str | None]:
        action_intent: str | None = None
        for act, phrases in self.ACTION_PATTERNS:
            if any(p in lower_msg for p in phrases):
                if act in allowed_activities:
                    action_intent = act
                break

        location_intent: str | None = None
        if any(cue in lower_msg for cue in ("go to", "head to", "visit", "walk to", "meet at", "move to")):
            for alias, canonical in sorted(self.LOCATION_ALIASES.items(), key=lambda pair: -len(pair[0])):
                if alias in lower_msg:
                    location_intent = canonical
                    break
        return action_intent, location_intent

    def _current_mood(self, citizen: Any) -> str:
        n = citizen.needs
        if n.hunger >= 70:
            return "hungry"
        if n.energy <= 28:
            return "tired"
        if n.happiness >= 80:
            return "cheerful"
        if n.social >= 65:
            return "lonely"
        if citizen.current_activity == "work":
            return "focused"
        return "curious" if citizen.personality.curiosity >= 70 else "calm"

    _SELF_QUERY_TERMS = (
        "your domain",
        "your ppo",
        "ppo policy",
        "your policy",
        "your friend",
        "closest friend",
        "your memory",
        "a memory",
        "recent memory",
        "remember well",
        "yourself",
        "your life",
        "your day",
        "your work",
        "your skill",
        "your goal",
        "your thought",
        "your name",
        "my name",
        "you feeling",
        "you doing",
        "you learned",
        "have you learned",
        "did you learn",
        "you know here",
        "who are you",
        "where are you",
        "what are you doing",
        "how are you",
    )

    _FORCE_WEB_RE = re.compile(
        r"\b(?:learn about|study about|study|research|search the web for|search the internet for|search for|search about|search|look up|google|find out about|find info on|read about|browse|summarize|latest news (?:on|about)|news about|write about|guide to|overview of)\s+(.+)",
        re.IGNORECASE,
    )

    _QUESTION_TOPIC_RE = re.compile(
        r"\b(?:what is|what's the latest on|what's|what are|what was|what were|what happens (?:in|to|when)|who is|who was|who created|who made|who invented|who discovered|when was|when did|where is|can you explain|could you explain|explain|tell me everything about|tell me more about|tell me about|could you tell me about|can you teach me|teach me about|teach me|define|meaning of|difference between|compare|how does|how do|how to|how can i|why is|why do|why does|do you know about|have you heard of|what do you know about|give me details on|describe)\s+(.+)",
        re.IGNORECASE,
    )

    _OCCUPATION_LENSES: dict[str, str] = {
        # Tech AI Agent Roles
        "Software Architect": "I evaluate scalability, system boundaries, trade-offs, and how cleanly this fits into a larger architecture.",
        "Software Developer": "I think about clean code, modularity, edge cases, and how to turn this idea into working software fast.",
        "QA Tester": "I immediately test assumptions, ask what could break at edge cases, and check how we'd verify correctness.",
        "Requirements Analyst": "I break down who benefits, what the exact requirements are, and how we'd measure success clearly.",
        "DevOps Engineer": "I focus on automation, deployment reliability, monitoring, and keeping production running smoothly.",
        "Cybersecurity Engineer": "I look at the attack surface, trust boundaries, data protection, and how to keep the system safe.",
        "Game Developer": "I imagine how this feels interactively—gameplay loops, real-time visuals, physics, and player immersion.",
        "AI/ML Engineer": "I focus on data, models, feedback loops, evaluation metrics, and how intelligent agents can learn from it.",
        "Backend Engineer": "I think about APIs, data modeling, indexing, throughput, and keeping every transaction reliable.",
        "Frontend Developer": "I focus on usability, clear visual hierarchy, responsiveness, and making the experience effortless for users.",
        # Legacy aliases
        "Researcher": "I look at the underlying mechanism, what the evidence actually shows, and what open questions remain.",
        "Engineer": "I immediately think about how the principles translate into real-world design, trade-offs, and practical systems.",
        "Farmer": "I think about sustainability, real-world cycles, and how ideas like this support long-term resilience.",
        "Teacher": "I like breaking concepts into intuitive building blocks so anyone can grasp the core idea quickly.",
        "Builder": "I picture the structure and fundamentals—strong foundations make everything built on top hold together.",
        "Doctor": "I pay close attention to precision, safety, and how developments like this affect human health and well-being.",
        "Artist": "I see the patterns, imagery, and creative inspiration hidden inside complex ideas like this.",
        "Scientist": "I focus on testable predictions, measurable data, and how this fits into the bigger picture of nature.",
        "Merchant": "I think about real-world adoption, value, and how people actually put ideas like this to use.",
        "Writer": "I love the story behind a concept—understanding why it matters makes the facts stick.",
    }

    @staticmethod
    def _detect_follow_up_mode(message: str) -> str | None:
        low = message.lower().strip()
        if any(p in low for p in ("explain simpler", "simpler", "eli5", "like i'm 5", "like im 5", "easy terms", "in simple words", "break it down", "simple way")):
            return "simpler"
        if any(p in low for p in ("tell me more", "go deeper", "more detail", "more details", "elaborate", "explain more", "expand on", "keep going", "continue")):
            return "deeper"
        if any(p in low for p in ("key points", "takeaways", "bullet points", "tl;dr", "tldr", "short summary", "recap")):
            return "bullets"
        if any(p in low for p in ("example", "real world", "why does it matter", "how is it used", "use case", "application")):
            return "example"
        return None

    @staticmethod
    def _last_learned_in_history(history: list[dict[str, Any]], model: Any | None) -> dict[str, Any] | None:
        for msg in reversed(history):
            lw = msg.get("learned_web")
            if isinstance(lw, dict) and lw.get("topic"):
                # Enrich from model.knowledge if older history lacked full_content/key_points
                enriched = dict(lw)
                if model is not None and (not enriched.get("full_content") or not enriched.get("key_points")):
                    match = ChatEngine._find_known_topic(model, str(lw["topic"]))
                    if match is not None:
                        enriched.setdefault("full_content", match.get("full_content") or match.get("summary", ""))
                        enriched.setdefault("key_points", list(match.get("key_points", []))[:6])
                return enriched
        return None

    @classmethod
    def _synthesize_ai_explanation(
        cls,
        citizen: Any,
        learned_web: dict[str, Any],
        domain_progress: dict[str, Any] | None,
    ) -> tuple[str, str]:
        """Build a clean, structured, AI-model-style explanation from fetched multi-source content."""
        topic = str(learned_web.get("topic", "that topic")).strip()
        summary = str(learned_web.get("summary", "")).strip()
        full_content = str(learned_web.get("full_content", "") or summary).strip()
        raw_points = list(learned_web.get("key_points") or [])
        sources = list(learned_web.get("sources") or [])
        src = str(learned_web.get("source", "web"))
        domains = list(dict.fromkeys(s.get("domain", "") for s in sources if s.get("domain")))
        newly_learned = bool(learned_web.get("newly_learned"))
        follow_up = learned_web.get("follow_up_mode")

        # Gather clean, non-redundant prose sentences across full_content & snippets
        all_candidates: list[str] = []
        seen_keys: set[str] = set()

        def _push(sent: str) -> None:
            s = re.sub(r"\s+", " ", sent).strip()
            if len(s) < 40:
                return
            key = re.sub(r"[^a-z0-9]", "", s.lower())[:44]
            if not key or key in seen_keys:
                return
            seen_keys.add(key)
            all_candidates.append(s)

        for pt in raw_points:
            _push(str(pt))
        for src_item in sources:
            if src_item.get("snippet"):
                for sent in re.split(r"(?<=[.!?])\s+", str(src_item["snippet"])):
                    _push(sent)
        for sent in re.split(r"(?<=[.!?])\s+", full_content):
            _push(sent)

        # Clean opening overview (avoid duplicating identical lead sentences in bullets)
        overview = summary or (all_candidates[0] if all_candidates else "")
        overview_sig = re.sub(r"[^a-z0-9]", "", overview.lower())[:44]
        bullet_pool = [
            s for s in all_candidates
            if re.sub(r"[^a-z0-9]", "", s.lower())[:44] != overview_sig
            and s.lower() not in overview.lower()
        ]
        # Clean overly long bullet sentences neatly
        bullets = [
            (s if len(s) <= 220 else s[:217].rsplit(" ", 1)[0] + "...")
            for s in bullet_pool[:4]
        ]

        lens = cls._OCCUPATION_LENSES.get(
            citizen.occupation,
            f"From my perspective as a {citizen.occupation.lower()}, understanding how the core pieces connect makes it much easier to apply.",
        )
        domain_name = domain_progress["domain"] if domain_progress else citizen.occupation

        if follow_up == "simpler":
            short_def = re.split(r"(?<=[.!?])\s+", overview)[0] if overview else overview
            lines = [
                f"Here's the simple version of **{topic}**:",
                "",
                short_def,
            ]
            if bullets:
                lines.extend(["", "**Put simply:**", f"- {bullets[0]}"])
                if len(bullets) > 1:
                    lines.append(f"- {bullets[1]}")
            lines.extend([
                "",
                f"Want a real-world example of **{topic}**, or should we go deeper into how it works?",
            ])
            return "\n".join(lines), "helpful"

        if follow_up == "bullets":
            lines = [f"**Quick Takeaways — {topic}:**", ""]
            shown = [overview] + bullets if overview else bullets
            for pt in shown[:5]:
                trimmed = pt if len(pt) <= 220 else pt[:217].rsplit(" ", 1)[0] + "..."
                lines.append(f"- {trimmed}")
            lines.extend(["", f"Which point about **{topic}** would you like me to unpack further?"])
            return "\n".join(lines), "analytical"

        if follow_up == "example":
            extra = bullets[1:4] if len(bullets) > 1 else bullets[:3]
            lines = [
                f"**Why {topic} Matters & How It Applies:**",
                "",
                f"Speaking as a {citizen.occupation.lower()}, {lens[0].lower() + lens[1:]}",
            ]
            if extra:
                lines.extend(["", "**Practical context from what I read:**"])
                for pt in extra:
                    lines.append(f"- {pt}")
            elif overview:
                lines.extend(["", overview])
            lines.extend(["", f"Should I compare **{topic}** with something in **{domain_name}**, or simplify it further?"])
            return "\n".join(lines), "thoughtful"

        if follow_up == "deeper":
            deep_points = bullets if bullets else all_candidates[:4]
            lines = [f"**Diving Deeper into {topic}:**", ""]
            if deep_points:
                for pt in deep_points[:5]:
                    lines.append(f"- {pt}")
            else:
                lines.append(full_content[:900])
            lines.extend([
                "",
                f"**{citizen.name}'s {citizen.occupation} Perspective:** {lens}",
                "",
                f"Would you like the **simple version**, a **short recap**, or to ask about a related concept?",
            ])
            return "\n".join(lines), "analytical"

        # Default rich AI-model-style explanation (newly learned OR recalled from memory)
        if newly_learned:
            src_desc = (
                f"{len(sources)} web source(s): {', '.join(domains[:3])}"
                if len(sources) > 1 and domains
                else src
            )
            header = f"I searched the internet ({src_desc}), learned about {topic}, and saved it to my memory. Here's how I understand it:"
            mood = "enlightened"
        else:
            header = f"I already know about {topic} from my memory! Here's a clear breakdown:"
            mood = "inspired"

        lines = [header, "", f"**Overview**\n{overview}"]
        if bullets:
            lines.extend(["", "**Key Takeaways**"])
            for pt in bullets:
                lines.append(f"- {pt}")
        lines.extend([
            "",
            f"**My Take ({citizen.occupation})**\n{lens}",
            "",
            f"Want me to **explain it simpler**, **go deeper**, or give a **quick recap**?",
        ])
        return "\n".join(lines), mood

    @classmethod
    def _clean_extracted_topic(cls, raw: str) -> str | None:
        topic = raw.strip()
        topic = re.sub(r"[?!.]+$", "", topic).strip()
        topic = re.sub(r"^(?:the|a|an)\s+", "", topic, flags=re.IGNORECASE).strip()
        topic = re.sub(
            r"\s+(?:please|for me|right now|today|online|on the internet|from the web|from internet|in simple terms|simply|briefly|works?|work)$",
            "",
            topic,
            flags=re.IGNORECASE,
        ).strip()
        topic = re.sub(r"[\"']", "", topic).strip()
        if len(topic) < 2 or len(topic) > 80:
            return None
        lower = topic.lower()
        if any(term in lower for term in cls._SELF_QUERY_TERMS):
            return None
        if lower in {"it", "this", "that", "something", "anything", "everything", "nothing", "me", "you"}:
            return None
        return topic

    @classmethod
    def _extract_query_topic(cls, message: str) -> tuple[str | None, bool]:
        from elysium.intelligence.web_learner import WebKnowledgeFetcher

        direct_url = WebKnowledgeFetcher.extract_first_url(message)
        if direct_url:
            return direct_url, True

        lower = message.lower().strip()
        if any(term in lower for term in cls._SELF_QUERY_TERMS):
            return None, False

        m_force = cls._FORCE_WEB_RE.search(message)
        if m_force:
            topic = cls._clean_extracted_topic(m_force.group(1))
            if topic:
                return topic, True

        # Skip generic activity commands that aren't knowledge questions
        for _, phrases in cls.ACTION_PATTERNS:
            if any(p in lower for p in phrases):
                return None, False

        m_q = cls._QUESTION_TOPIC_RE.search(message)
        if m_q:
            topic = cls._clean_extracted_topic(m_q.group(1))
            if topic:
                return topic, False

        return None, False

    @staticmethod
    def _find_known_topic(model: Any | None, query_topic: str) -> dict[str, Any] | None:
        if model is None or not model.knowledge:
            return None
        q = query_topic.strip().lower()
        for item in model.knowledge:
            title = str(item.get("topic", "")).strip().lower()
            curr = str(item.get("curriculum_topic") or "").strip().lower()
            if title == q or (curr and curr == q):
                return item
        return None

    def _heuristic_reply(
        self,
        citizen: Any,
        message: str,
        recalled_memories: list[Any],
        relationships: list[dict[str, Any]],
        model: Any | None,
        domain_progress: dict[str, Any] | None,
        allowed_activities: list[str],
        allowed_locations: list[str],
        learned_web: dict[str, Any] | None = None,
        web_lookup_failed: str | None = None,
    ) -> dict[str, Any]:
        lower = message.lower()
        mood = self._current_mood(citizen)
        loc_pretty = citizen.location.replace("_", " ")

        # 0. Freshly learned (or matched / follow-up) internet knowledge -> rich AI-model-style explanation
        if learned_web is not None:
            reply, exp_mood = self._synthesize_ai_explanation(
                citizen=citizen,
                learned_web=learned_web,
                domain_progress=domain_progress,
            )
            src = learned_web.get("source", "web")
            thought = (
                f"Explained {learned_web['topic']} ({learned_web['follow_up_mode']})!"
                if learned_web.get("follow_up_mode")
                else f"Learned & explained {learned_web['topic']} from {src}!"
                if learned_web.get("newly_learned")
                else f"Explained {learned_web['topic']} from memory."
            )
            return {
                "reply": reply,
                "mood": exp_mood,
                "action_intent": None,
                "location_intent": None,
                "thought": thought[:135],
            }

        if web_lookup_failed:
            return {
                "reply": (
                    f"I tried looking up '{web_lookup_failed}' on the internet, "
                    "but couldn't find a clear summary right now. Try phrasing it as a shorter topic!"
                ),
                "mood": "curious",
                "action_intent": None,
                "location_intent": None,
                "thought": f"Couldn't reach web results for {web_lookup_failed}."[:135],
            }

        action_intent, location_intent = self._detect_intents(lower, allowed_activities)

        # 1. Explicit action / movement request
        if action_intent or location_intent:
            target_loc = (location_intent or citizen.location).replace("_", " ")
            if action_intent and location_intent:
                reply = f"Got it! I'll head over to the {target_loc} and {action_intent} right now."
            elif action_intent:
                reply = f"Good idea—I'll switch to {action_intent} now. Thanks for checking in on me!"
            else:
                reply = f"Sounds great, I'll take a walk over to the {target_loc}."
            return {
                "reply": reply,
                "mood": "motivated",
                "action_intent": action_intent,
                "location_intent": location_intent if location_intent in allowed_locations else None,
                "thought": reply[:135],
            }

        # 2. Match a specific topic in citizen's learned knowledge (full structured explanation!)
        if model is not None and model.knowledge:
            for item in model.knowledge:
                topic = item.get("topic", "")
                if topic and len(topic) >= 4 and topic.lower() in lower:
                    reply, exp_mood = self._synthesize_ai_explanation(
                        citizen=citizen,
                        learned_web={
                            "topic": topic,
                            "summary": item.get("summary", ""),
                            "full_content": item.get("full_content", "") or item.get("summary", ""),
                            "key_points": list(item.get("key_points", []))[:6],
                            "source": item.get("source", "memory"),
                            "sources": list(item.get("sources", []))[:4],
                            "newly_learned": False,
                        },
                        domain_progress=domain_progress,
                    )
                    return {
                        "reply": reply,
                        "mood": exp_mood,
                        "action_intent": None,
                        "location_intent": None,
                        "thought": f"Explained what I know about {topic}."[:135],
                    }

        # 3. PPO / learning policy questions
        if any(k in lower for k in ("ppo", "policy", "train", "algorithm", "reinforcement")):
            if model is not None and model.ppo is not None and model.ppo.updates > 0:
                insights = ", ".join(model.learned_insights())
                reply = (
                    f"My PPO policy has completed {model.ppo.updates} updates "
                    f"(entropy {model.ppo.last_entropy:.2f}). Right now I prefer to: {insights}."
                )
            else:
                reply = "My PPO model hasn't finished training yet—run training and I'll build stronger habits!"
            return {
                "reply": reply,
                "mood": "analytical",
                "action_intent": None,
                "location_intent": None,
                "thought": "Explained my PPO learning policy."[:135],
            }

        # 4. General knowledge / domain questions
        if any(k in lower for k in ("learn", "know", "domain", "study", "skill", "topic", "expert")):
            if model is not None and model.knowledge and domain_progress:
                top_topic = model.knowledge[0]["topic"]
                reply = (
                    f"In {domain_progress['domain']} I've mastered "
                    f"{domain_progress['learned_count']}/{domain_progress['total_topics']} topics "
                    f"({domain_progress['mastery_pct']:.0f}%). Most recently I studied {top_topic}!"
                )
            else:
                reply = f"I'm focusing on {citizen.occupation.lower()} work at the {loc_pretty} and eager to learn more."
            return {
                "reply": reply,
                "mood": "curious",
                "action_intent": None,
                "location_intent": None,
                "thought": f"Talked about my {citizen.occupation.lower()} studies."[:135],
            }

        # 5. Compliments / encouragement
        if any(k in lower for k in ("thank", "proud", "great job", "awesome", "good job", "well done", "amazing")):
            reply = f"Thank you, that really lifts my spirits! I'll keep doing my best as a {citizen.occupation.lower()} here."
            return {
                "reply": reply,
                "mood": "grateful",
                "action_intent": None,
                "location_intent": None,
                "thought": "Feeling appreciated after our conversation."[:135],
            }

        # 6. Relationships / friends
        if any(k in lower for k in ("friend", "relationship", "talk to", "who do you know", "anyone")):
            if relationships:
                top = relationships[0]
                reply = (
                    f"I'm closest with {top['name']} ({top['label']}, affinity {top['affinity']:.0f}). "
                    f"Last time we talked about {top['last_topic'] or 'life in Elysium'}."
                )
            else:
                reply = "I haven't made many close friends yet, though I'd love to catch up with neighbors at the plaza."
            return {
                "reply": reply,
                "mood": "warm",
                "action_intent": None,
                "location_intent": None,
                "thought": "Thinking about my friendships in Elysium."[:135],
            }

        # 7. Memory recall questions
        if any(k in lower for k in ("remember", "memory", "yesterday", "earlier", "past")):
            if recalled_memories:
                latest = recalled_memories[0].description[:160]
                reply = f"One memory that stands out: {latest}"
            else:
                reply = "I'm still building new memories here in Project Elysium."
            return {
                "reply": reply,
                "mood": "reflective",
                "action_intent": None,
                "location_intent": None,
                "thought": "Reflecting on past memories."[:135],
            }

        # 8. Greeting (fully role-aware!)
        if re.search(r"\b(hi|hello|hey|greetings|morning|evening|yo)\b", lower):
            profile = get_role_profile(citizen.occupation)
            reply = (
                f"Hey! I'm {citizen.name}, your **{citizen.occupation}** ({loc_pretty}). "
                f"{profile['greeting']}"
            )
            return {
                "reply": reply,
                "mood": "friendly",
                "action_intent": None,
                "location_intent": None,
                "thought": f"Greeted visitor as {citizen.occupation}."[:135],
            }

        # 9. Status / feelings / current activity
        if any(k in lower for k in ("how are you", "feeling", "doing", "status", "tired", "hungry", "where", "what are you")):
            n = citizen.needs
            feel = (
                "pretty hungry"
                if n.hunger >= 65
                else "a bit tired"
                if n.energy <= 35
                else "energized and happy"
                if n.happiness >= 75
                else "steady and doing alright"
            )
            reply = (
                f"I'm feeling {feel}—energy {n.energy:.0f}, hunger {n.hunger:.0f}, happiness {n.happiness:.0f}. "
                f"Currently doing {citizen.current_activity} at the {loc_pretty}."
            )
            return {
                "reply": reply,
                "mood": mood,
                "action_intent": None,
                "location_intent": None,
                "thought": f"Checked in about how I'm feeling ({feel})."[:135],
            }

        # 10. Grounded role-aware general conversational reply
        profile = get_role_profile(citizen.occupation)
        delivs = ", ".join(profile["deliverables"][:3])
        reply = (
            f"As your **{citizen.occupation}** (at {loc_pretty}), I can help produce **{delivs}**.\n\n"
            f"Try asking me directly to build something in my lane—for example: "
            f"*\"{profile['quick_prompts'][0]['message']}\"* — or ask any web question!"
        )
        return {
            "reply": reply,
            "mood": mood,
            "action_intent": None,
            "location_intent": None,
            "thought": f'Talking with visitor about "{message[:55]}"'[:135],
        }

    def save(self, file_path: Path) -> None:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "history": self.history,
            "recent_exchanges": self.recent_exchanges[: self.MAX_FEED_ITEMS],
        }
        tmp = file_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)
        tmp.replace(file_path)

    @classmethod
    def load(
        cls,
        file_path: Path,
        llm_client: LLMClient | None = None,
    ) -> ChatEngine:
        engine = cls(llm_client=llm_client)
        file_path = Path(file_path)
        if not file_path.exists():
            return engine
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        raw_history = data.get("history", {})
        if isinstance(raw_history, dict):
            engine.history = {
                str(cid): list(msgs)[-cls.MAX_HISTORY_PER_CITIZEN :]
                for cid, msgs in raw_history.items()
                if isinstance(msgs, list)
            }
        raw_recent = data.get("recent_exchanges", [])
        if isinstance(raw_recent, list):
            engine.recent_exchanges = list(raw_recent)[: cls.MAX_FEED_ITEMS]
        return engine
