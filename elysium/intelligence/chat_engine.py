"""Direct human-to-AI citizen conversation engine with memory, grounding, and action intents."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from elysium.intelligence.llm_client import LLMClient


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

        # Live internet learning when the user asks a question or asks the AI to look up/learn a topic
        learned_web: dict[str, Any] | None = None
        web_lookup_failed: str | None = None
        if allow_web and learning_system is not None:
            query_topic, force_web = self._extract_query_topic(clean_message)
            if query_topic:
                existing = self._find_known_topic(model, query_topic)
                if existing is not None and not force_web:
                    learned_web = {
                        "topic": existing.get("topic", query_topic),
                        "summary": existing.get("summary", ""),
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

        reply = result["reply"][:320]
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
        r"\b(?:learn about|study about|study|research|search the web for|search the internet for|search for|search about|search|look up|google|find out about|find info on|read about|browse|summarize|latest news (?:on|about)|news about)\s+(.+)",
        re.IGNORECASE,
    )

    _QUESTION_TOPIC_RE = re.compile(
        r"\b(?:what is|what's the latest on|what are|what was|what were|who is|who was|who invented|who discovered|explain|tell me about|define|how does|how do|why is|why do|do you know about|have you heard of|teach me about|what do you know about|describe)\s+(.+)",
        re.IGNORECASE,
    )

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

        # 0. Freshly learned (or matched) internet knowledge answering the user's question
        if learned_web is not None:
            summary = learned_web.get("summary", "").strip()
            snippet = summary[:250].rstrip() + ("..." if len(summary) > 250 else "")
            if learned_web.get("newly_learned"):
                src = learned_web.get("source", "web")
                sources = learned_web.get("sources") or []
                domains = list(dict.fromkeys(s.get("domain", "") for s in sources if s.get("domain")))
                src_desc = (
                    f"{len(sources)} web source(s): {', '.join(domains[:3])}"
                    if len(sources) > 1 and domains
                    else src
                )
                reply = (
                    f"I searched the internet ({src_desc}) and learned about {learned_web['topic']}, "
                    f"saving it to my memory! {snippet}"
                )
                return {
                    "reply": reply,
                    "mood": "enlightened",
                    "action_intent": None,
                    "location_intent": None,
                    "thought": f"Learned {learned_web['topic']} from {src} while chatting!"[:135],
                }
            reply = f"I already know about {learned_web['topic']}! {snippet}"
            return {
                "reply": reply,
                "mood": "inspired",
                "action_intent": None,
                "location_intent": None,
                "thought": f"Answered question about {learned_web['topic']} from memory."[:135],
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

        # 2. Match a specific topic in citizen's learned knowledge
        if model is not None and model.knowledge:
            for item in model.knowledge:
                topic = item.get("topic", "")
                if topic and len(topic) >= 4 and topic.lower() in lower:
                    summary = item.get("summary", "").strip()
                    snippet = summary[:150].rstrip() + ("..." if len(summary) > 150 else "")
                    return {
                        "reply": f"Oh, I studied {topic}! {snippet}",
                        "mood": "inspired",
                        "action_intent": None,
                        "location_intent": None,
                        "thought": f"Shared what I know about {topic}."[:135],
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

        # 8. Greeting
        if re.search(r"\b(hi|hello|hey|greetings|morning|evening|yo)\b", lower):
            reply = (
                f"Hey! I'm {citizen.name}, the {citizen.occupation.lower()} here in Elysium. "
                f"I'm at the {loc_pretty} right now ({citizen.current_activity})—what's on your mind?"
            )
            return {
                "reply": reply,
                "mood": "friendly",
                "action_intent": None,
                "location_intent": None,
                "thought": "Greeted a visitor warmly."[:135],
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

        # 10. Grounded general conversational reply
        thought_snippet = citizen.current_thought or f"staying focused on my {citizen.occupation.lower()} goals"
        reply = (
            f"As a {citizen.occupation.lower()}, I've been thinking about that while at the {loc_pretty}. "
            f"Right now I'm mostly {thought_snippet[:95].rstrip('.')}. Want to ask about my studies or suggest what I should do next?"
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
