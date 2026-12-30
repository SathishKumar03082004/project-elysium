"""Lightweight HTTP server and JSON API for the Project Elysium 3D City Observer."""

from __future__ import annotations

import json
import threading
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from config.settings import ROOT_DIR, load_yaml, settings
from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.core.world_clock import WorldClock
from elysium.intelligence import ChatEngine, DecisionEngine, LLMClient, LaptopAgent, LearningSystem, MasterOrchestrator, NexusMemoryStore, ProjectWorkspaceManager, get_role_profile
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.simulation.needs_system import NeedsSystem
from elysium.social import SocialSystem


STATIC_DIR = Path(__file__).resolve().parent / "static"
WORLD_CLOCK_PATH = ROOT_DIR / "data" / "world_clock.json"
CITIZEN_PATH = ROOT_DIR / "data" / "citizens.json"
NEEDS_STATE_PATH = ROOT_DIR / "data" / "needs_state.json"
MEMORY_PATH = ROOT_DIR / "data" / "memories.json"
RELATIONSHIP_PATH = ROOT_DIR / "data" / "relationships.json"
LEARNING_STATE_PATH = ROOT_DIR / "data" / "learning_state.json"
CHAT_HISTORY_PATH = ROOT_DIR / "data" / "conversations.json"
AGENT_LOG_PATH = ROOT_DIR / "data" / "agent_actions.json"
MASTER_STATE_PATH = ROOT_DIR / "data" / "master_runs.json"
NEXUS_MEMORY_PATH = ROOT_DIR / "data" / "nexus_memory.json"
LLM_CONFIG_PATH = ROOT_DIR / "data" / "llm_config.json"


class ElysiumSimulationService:
    """Thread-safe controller wrapping the Elysium simulation state for web observation."""

    def __init__(
        self,
        world_clock_path: Path = WORLD_CLOCK_PATH,
        citizen_path: Path = CITIZEN_PATH,
        needs_state_path: Path = NEEDS_STATE_PATH,
        memory_path: Path = MEMORY_PATH,
        relationship_path: Path = RELATIONSHIP_PATH,
        learning_path: Path = LEARNING_STATE_PATH,
        chat_path: Path = CHAT_HISTORY_PATH,
        agent_log_path: Path = AGENT_LOG_PATH,
        master_state_path: Path = MASTER_STATE_PATH,
        nexus_memory_path: Path | None = None,
        llm_config_path: Path | None = None,
        llm_client: LLMClient | None = None,
        projects_root: Path | None = None,
        agent_dry_run: bool = False,
        enable_llm: bool = False,
        web_fetcher: Any | None = None,
    ):
        self.lock = threading.RLock()
        self.world_clock_path = world_clock_path
        self.citizen_path = citizen_path
        self.needs_state_path = needs_state_path
        self.memory_path = memory_path
        self.relationship_path = relationship_path
        self.learning_path = learning_path
        self.chat_path = chat_path
        self.agent_log_path = agent_log_path
        self.master_state_path = master_state_path
        self.nexus_memory_path = nexus_memory_path or (master_state_path.parent / "nexus_memory.json")
        self.llm_config_path = llm_config_path or (master_state_path.parent / "llm_config.json")
        self._custom_llm_client = llm_client
        self.enable_llm = enable_llm

        self.config = load_yaml("simulation.yaml")
        defaults = load_yaml("citizen_defaults.yaml")
        memory_cfg = defaults.get("citizen_defaults", {}).get("memory", {})
        autonomy_cfg = defaults.get("citizen_defaults", {}).get("autonomy", {})
        memory_enabled = (
            self.config.get("citizens", {}).get("memory_enabled", True)
            and memory_cfg.get("enabled", True)
        )
        autonomous_enabled = (
            self.config.get("citizens", {}).get("autonomous", True)
            and autonomy_cfg.get("enabled", True)
        )
        social_enabled = self.config.get("citizens", {}).get("social_interaction", True)

        self.clock = WorldClock.from_config(self.config, self.world_clock_path)
        self.registry = self._load_or_init_citizens()
        self.needs_system = NeedsSystem()
        self.activity_system = ActivitySystem()
        self.memory_system = MemorySystem.load(
            self.memory_path,
            enabled=memory_enabled,
            short_term_limit=int(memory_cfg.get("short_term_limit", 20)),
            reflection_enabled=bool(memory_cfg.get("reflection_enabled", False)),
        )
        self.social_system = SocialSystem.load(
            self.relationship_path,
            enabled=social_enabled,
        )
        self.learning_system = LearningSystem.load(
            self.learning_path,
            web_fetcher=web_fetcher,
        )
        self.llm_client = self._custom_llm_client or LLMClient.from_settings(
            settings,
            config_path=self.llm_config_path,
        )
        self.nexus_memory = NexusMemoryStore(path=self.nexus_memory_path)
        self.decision_engine = DecisionEngine(
            llm_client=self.llm_client,
            autonomous=autonomous_enabled,
            use_llm=enable_llm and settings.LLM_ENABLED,
        )
        self.chat_engine = ChatEngine.load(
            self.chat_path,
            llm_client=self.llm_client,
        )
        self.laptop_agent = LaptopAgent(
            log_path=self.agent_log_path,
            dry_run=agent_dry_run,
        )
        self.projects_root = projects_root or (ROOT_DIR / "data" / "projects")
        self.project_manager = ProjectWorkspaceManager(
            registry_path=master_state_path.parent / "projects_registry.json",
            projects_root=self.projects_root,
            auto_discover=(projects_root is None),
        )
        self.master_agent = MasterOrchestrator(
            state_path=self.master_state_path,
            projects_root=self.projects_root,
            nexus_memory=self.nexus_memory,
            project_manager=self.project_manager,
        )

        for citizen in self.registry.get_all():
            self.memory_system.ensure_arrival_memory(citizen, self.clock.simulation_time)

        self.needs_system.load_state(
            self.needs_state_path,
            self.clock.simulation_time,
        )
        self._catch_up_offline_time()
        self._last_autosave = time.monotonic()
        self._stop_event = threading.Event()
        self._bg_thread: threading.Thread | None = None

    def _load_or_init_citizens(self) -> CitizenRegistry:
        max_pop = self.config["population"]["maximum_population"]
        if self.citizen_path.exists():
            registry = CitizenRegistry.load(
                self.citizen_path,
                maximum_population=max_pop,
            )
        else:
            registry = CitizenRegistry(maximum_population=max_pop)

        if registry.population == 0:
            cal = self.config["calendar"]
            world_time = self.clock.get_status(
                days_per_month=cal["days_per_month"],
                months_per_year=cal["months_per_year"],
            )
            citizens = CitizenFactory.create_initial_population(
                count=self.config["population"]["initial_population"],
                world_time=world_time,
            )
            for citizen in citizens:
                registry.register(citizen)
            registry.save(self.citizen_path)

        return registry

    def _catch_up_offline_time(self) -> None:
        previous_time = self.needs_system.last_update_simulation_time
        if previous_time is not None:
            elapsed = (self.clock.simulation_time - previous_time).total_seconds()
            if elapsed > 0:
                self.activity_system.advance(
                    self.registry,
                    elapsed,
                    self.needs_system,
                    previous_time,
                    memory_system=self.memory_system,
                    decision_engine=self.decision_engine,
                    allow_llm=False,
                    social_system=self.social_system,
                    learning_system=self.learning_system,
                )
        self.needs_system.last_update_simulation_time = self.clock.simulation_time

    def start_background_loop(self) -> None:
        """Run autonomous ticks in a background thread so /api/state stays non-blocking."""
        if self._bg_thread is not None and self._bg_thread.is_alive():
            return

        def _loop() -> None:
            while not self._stop_event.wait(1.0):
                try:
                    self.tick(allow_llm=self.enable_llm)
                except Exception:
                    continue

        self._bg_thread = threading.Thread(target=_loop, daemon=True)
        self._bg_thread.start()

    def stop_background_loop(self) -> None:
        self._stop_event.set()

    def tick(self, allow_llm: bool = False) -> None:
        """Advance simulation clock and citizen activities."""
        with self.lock:
            previous_time = self.needs_system.last_update_simulation_time
            self.clock.tick()

            if previous_time is None:
                self.needs_system.last_update_simulation_time = (
                    self.clock.simulation_time
                )
                return

            elapsed = (self.clock.simulation_time - previous_time).total_seconds()
            if elapsed > 0:
                self.activity_system.advance(
                    self.registry,
                    elapsed,
                    self.needs_system,
                    previous_time,
                    memory_system=self.memory_system,
                    decision_engine=self.decision_engine,
                    allow_llm=allow_llm,
                    max_llm_calls=1,
                    social_system=self.social_system,
                    learning_system=self.learning_system,
                    auto_study=allow_llm,
                )
            self.needs_system.last_update_simulation_time = (
                self.clock.simulation_time
            )

            autosave_enabled = self.config.get("system", {}).get(
                "autosave_enabled",
                True,
            )
            autosave_interval = self.config["simulation"].get(
                "autosave_interval_seconds",
                10,
            )
            if (
                autosave_enabled
                and time.monotonic() - self._last_autosave >= autosave_interval
            ):
                self.save()

    def save(self) -> None:
        with self.lock:
            self.registry.save(self.citizen_path)
            self.needs_system.save_state(self.needs_state_path)
            self.clock.save(self.world_clock_path)
            self.memory_system.save(self.memory_path)
            self.social_system.save(self.relationship_path)
            self.learning_system.save(self.learning_path)
            self.chat_engine.save(self.chat_path)
            self._last_autosave = time.monotonic()

    def get_state(self) -> dict[str, Any]:
        with self.lock:
            self.tick()
            cal = self.config["calendar"]
            calendar = self.clock.get_calendar(
                days_per_month=cal["days_per_month"],
                months_per_year=cal["months_per_year"],
            )
            world_time = self.clock.get_status(
                days_per_month=cal["days_per_month"],
                months_per_year=cal["months_per_year"],
            )

            citizens_payload = []
            for citizen in self.registry.get_all():
                data = citizen.to_dict()
                data["life_state"] = citizen.life_state
                data["relationships"] = self.social_system.get_relationships_for(
                    citizen.citizen_id,
                    registry=self.registry,
                    limit=4,
                )
                data["learning"] = self.learning_system.get_model(
                    citizen.citizen_id
                ).summary(occupation=citizen.occupation)
                data["memories"] = [
                    m.to_dict()
                    for m in self.memory_system.get_recent_memories(
                        citizen.citizen_id,
                        limit=8,
                    )
                ]
                data["chat_history"] = self.chat_engine.get_history(
                    citizen.citizen_id,
                    limit=24,
                )
                data["role_profile"] = get_role_profile(citizen.occupation)
                data["active_context"] = self.chat_engine.get_active_context(
                    citizen.citizen_id
                )
                data["locked"] = True
                citizens_payload.append(data)

            return {
                "world": {
                    "name": self.config["world"]["name"],
                    "version": self.config["world"]["version"],
                    "world_time": world_time,
                    "simulation_time": self.clock.simulation_time.isoformat(),
                    "calendar": calendar,
                    "time_scale": self.clock.time_scale,
                    "paused": self.clock.paused,
                    "population": self.registry.population,
                    "maximum_population": self.registry.maximum_population,
                },
                "locations": {
                    "activities": ActivitySystem.ACTIVITY_LOCATIONS,
                    "workplaces": ActivitySystem.OCCUPATION_WORKPLACES,
                },
                "social_feed": self.social_system.recent_conversations[:10],
                "chat_feed": self.chat_engine.get_recent_exchanges(limit=15),
                "agent_pending": self.laptop_agent.get_pending(),
                "master_agent": {
                    "profile": self.master_agent.get_profile(),
                    "active_session_id": self.master_agent.active_session_id,
                    "active_session": {
                        "session_id": self.master_agent.get_session()["session_id"],
                        "title": self.master_agent.get_session().get("title", "New Chat"),
                        "summary": self.master_agent.get_session().get("summary", ""),
                        "context": self.master_agent.get_session().get("context", {}),
                    },
                    "sessions": self.master_agent.get_sessions_summary(),
                    "history": self.master_agent.get_history(limit=40),
                    "runs": self.master_agent.get_runs(limit=15),
                    "memories": self.nexus_memory.list_all(limit=40),
                    "llm": self.llm_client.get_status(),
                    "projects": self.project_manager.list_projects(),
                    "active_project_id": self.project_manager.active_project_id,
                },
                "citizens": citizens_payload,
            }

    def pause(self) -> dict[str, Any]:
        with self.lock:
            self.tick()
            self.clock.pause()
            self.save()
            return self.get_state()


    def resume(self) -> dict[str, Any]:
        with self.lock:
            self.clock.resume()
            self.save()
            return self.get_state()


    def set_speed(self, speed: float) -> dict[str, Any]:
        with self.lock:
            self.tick()
            self.clock.set_speed(speed)
            self.save()
            return self.get_state()


    def advance_hours(self, hours: float) -> dict[str, Any]:
        if hours <= 0:
            raise ValueError("Hours must be greater than zero.")
        with self.lock:
            self.tick()
            previous_time = self.clock.simulation_time
            from datetime import timedelta

            self.clock.simulation_time += timedelta(hours=hours)
            self.activity_system.advance(
                self.registry,
                hours * 3600.0,
                self.needs_system,
                previous_time,
                memory_system=self.memory_system,
                decision_engine=self.decision_engine,
                allow_llm=False,
                social_system=self.social_system,
                learning_system=self.learning_system,
            )
            self.needs_system.last_update_simulation_time = (
                self.clock.simulation_time
            )
            self.save()
            return self.get_state()

    def advance_to_hour(self, target_hour: float) -> dict[str, Any]:
        """Advance simulation forward to the next occurrence of target_hour (0-24)."""
        if not 0 <= target_hour < 24:
            raise ValueError("target_hour must be between 0 and 24.")
        with self.lock:
            self.tick()
            now = self.clock.simulation_time
            current_hour = now.hour + now.minute / 60.0 + now.second / 3600.0
            delta_hours = target_hour - current_hour
            if delta_hours <= 0.05:
                delta_hours += 24.0
            return self.advance_hours(delta_hours)


    def think_citizen(self, citizen_id: str) -> dict[str, Any]:
        """Trigger immediate autonomous decision-making for a citizen."""
        with self.lock:
            self.tick(allow_llm=False)
            citizen = self.registry.get(citizen_id)
            if citizen is None:
                raise KeyError(f"Citizen {citizen_id} not found.")
            if citizen.status != "alive":
                raise ValueError("Non-living citizens cannot make decisions.")

            decision = self.decision_engine.decide(
                citizen=citizen,
                world_time=self.clock.simulation_time,
                activity_system=self.activity_system,
                memory_system=self.memory_system,
                allow_llm=self.enable_llm,
                world_context=self.activity_system.build_world_context(self.registry),
                social_system=self.social_system,
                learning_system=self.learning_system,
            )
            duration = self.activity_system.get_activity_duration(
                decision.activity,
                self.clock.simulation_time,
                preferred_hours=decision.duration_hours,
            )
            self.activity_system.start_activity(
                citizen,
                decision.activity,
                duration_hours=duration,
                location=decision.location,
                thought=decision.thought,
                goal=decision.goal,
                decision_source=decision.source,
                planned_next=decision.planned_next,
            )
            if decision.activity == "socialize":
                peers = [
                    other
                    for other in self.registry.get_all()
                    if other.status == "alive"
                    and other.citizen_id != citizen.citizen_id
                    and other.location == decision.location
                ]
                companion = self.social_system.best_companion_for(citizen, peers)
                if companion is not None:
                    self.social_system.interact(
                        citizen,
                        companion,
                        decision.location,
                        self.clock.simulation_time,
                        memory_system=self.memory_system,
                        llm_client=self.llm_client,
                        allow_llm=self.enable_llm,
                        learning_system=self.learning_system,
                    )
            self.memory_system.record_event(
                citizen=citizen,
                event_type="thought",
                description=f"Decided ({decision.source}): {decision.thought}",
                world_time=self.clock.simulation_time,
                importance=5,
                tags=["autonomous", decision.activity, decision.source],
            )
            self.save()
            return self.get_state()


    def assign_activity(
        self,
        citizen_id: str,
        activity: str,
        hours: float = 1.0,
        location: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            self.tick()
            citizen = self.registry.get(citizen_id)
            if citizen is None:
                raise KeyError(f"Citizen {citizen_id} not found.")
            self.activity_system.start_activity(
                citizen,
                activity,
                duration_hours=hours,
                location=location,
            )
            self.memory_system.record_event(
                citizen=citizen,
                event_type="activity",
                description=(
                    f"Manually assigned to {activity} at "
                    f"{citizen.location} ({hours:.1f}h)."
                ),
                world_time=self.clock.simulation_time,
                importance=6,
                tags=["manual", activity, citizen.location],
            )
            self.save()
            return self.get_state()



    def think_city(self) -> dict[str, Any]:
        """Have all alive citizens re-evaluate their goals and thoughts."""
        with self.lock:
            self.tick(allow_llm=False)
            world_context = self.activity_system.build_world_context(self.registry)
            llm_budget = 3 if self.enable_llm else 0
            for citizen in self.registry.get_all():
                if citizen.status != "alive":
                    continue
                decision = self.decision_engine.decide(
                    citizen=citizen,
                    world_time=self.clock.simulation_time,
                    activity_system=self.activity_system,
                    memory_system=self.memory_system,
                    allow_llm=llm_budget > 0,
                    world_context=world_context,
                    social_system=self.social_system,
                    learning_system=self.learning_system,
                )
                if decision.source == "llm":
                    llm_budget -= 1
                duration = self.activity_system.get_activity_duration(
                    decision.activity,
                    self.clock.simulation_time,
                    preferred_hours=decision.duration_hours,
                )
                self.activity_system.start_activity(
                    citizen,
                    decision.activity,
                    duration_hours=duration,
                    location=decision.location,
                    thought=decision.thought,
                    goal=decision.goal,
                    decision_source=decision.source,
                    planned_next=decision.planned_next,
                )
            # Trigger a live conversation if multiple citizens share a social location
            for loc in ("plaza", "dining_hall", "market"):
                at_loc = [
                    c for c in self.registry.get_all()
                    if c.status == "alive" and c.location == loc
                ]
                if len(at_loc) >= 2:
                    self.social_system.interact(
                        at_loc[0],
                        at_loc[1],
                        loc,
                        self.clock.simulation_time,
                        memory_system=self.memory_system,
                        llm_client=self.llm_client,
                        allow_llm=llm_budget > 0,
                        learning_system=self.learning_system,
                    )
                    break
            self.save()
            return self.get_state()

    def train_models(
        self,
        epochs: int = 40,
        ppo_epochs: int = 4,
        clip_epsilon: float | None = None,
    ) -> dict[str, Any]:
        """Run PPO actor-critic training across all citizen models and store insights in memory."""
        if epochs <= 0:
            raise ValueError("epochs must be greater than zero.")
        if ppo_epochs <= 0:
            raise ValueError("ppo_epochs must be greater than zero.")
        if clip_epsilon is not None and not (0.0 < clip_epsilon < 1.0):
            raise ValueError("clip_epsilon must be between 0 and 1.")
        with self.lock:
            report = self.learning_system.train_all(
                registry=self.registry,
                needs_system=self.needs_system,
                activity_system=self.activity_system,
                epochs=epochs,
                memory_system=self.memory_system,
                world_time=self.clock.simulation_time,
                ppo_epochs=ppo_epochs,
                clip_epsilon=clip_epsilon,
            )
            self.save()
            state = self.get_state()
            state["training_report"] = report
            return state

    def learn_from_web(
        self,
        citizen_id: str | None = None,
        topic: str | None = None,
    ) -> dict[str, Any]:
        """Fetch live internet knowledge for one citizen or the entire city."""
        with self.lock:
            targets = (
                [self.registry.get(citizen_id)]
                if citizen_id
                else self.registry.get_all()
            )
            if citizen_id and targets[0] is None:
                raise KeyError(f"Citizen {citizen_id} not found.")

            learned_items = []
            for citizen in targets:
                if citizen is None or citizen.status != "alive":
                    continue
                item = self.learning_system.learn_from_internet(
                    citizen=citizen,
                    topic=topic if citizen_id else None,
                    world_time=self.clock.simulation_time,
                    memory_system=self.memory_system,
                    llm_client=self.llm_client if self.enable_llm else None,
                    allow_curriculum_fallback=True,
                )
                learned_items.append({"citizen": citizen.name, **item})

            self.save()
            state = self.get_state()
            state["learned_items"] = learned_items
            return state

    def learn_domains(
        self,
        citizen_id: str | None = None,
        count: int | None = None,
    ) -> dict[str, Any]:
        """Teach one citizen or all citizens their occupation-domain curricula."""
        if count is not None and count <= 0:
            raise ValueError("count must be greater than zero.")
        with self.lock:
            if citizen_id:
                citizen = self.registry.get(citizen_id)
                if citizen is None:
                    raise KeyError(f"Citizen {citizen_id} not found.")
                if citizen.status != "alive":
                    raise ValueError("Non-living citizens cannot study.")
                items = self.learning_system.learn_domain_curriculum(
                    citizen=citizen,
                    count=count,
                    world_time=self.clock.simulation_time,
                    memory_system=self.memory_system,
                    llm_client=None,
                    allow_curriculum_fallback=True,
                )
                report = {
                    "citizens_processed": 1,
                    "topics_learned": len(items),
                    "by_citizen": {citizen.citizen_id: items},
                }
            else:
                report = self.learning_system.learn_all_domains(
                    registry=self.registry,
                    count_per_citizen=count,
                    world_time=self.clock.simulation_time,
                    memory_system=self.memory_system,
                    llm_client=None,
                    allow_curriculum_fallback=True,
                )

            self.save()
            state = self.get_state()
            state["domain_report"] = report
            return state

    def talk_to_citizen(
        self,
        citizen_id: str,
        message: str,
        sender: str = "You",
        allow_web: bool = True,
        allow_agent: bool = False,
    ) -> dict[str, Any]:
        """Conduct an interactive conversation turn with a citizen."""
        with self.lock:
            self.tick(allow_llm=False)
            citizen = self.registry.get(citizen_id)
            if citizen is None:
                raise KeyError(f"Citizen {citizen_id} not found.")
            response = self.chat_engine.talk(
                citizen=citizen,
                message=message,
                world_time=self.clock.simulation_time,
                activity_system=self.activity_system,
                memory_system=self.memory_system,
                social_system=self.social_system,
                learning_system=self.learning_system,
                world_context=self.activity_system.build_world_context(self.registry),
                allow_llm=self.enable_llm and settings.LLM_ENABLED,
                allow_web=allow_web,
                laptop_agent=self.laptop_agent,
                allow_agent=allow_agent,
                sender_name=str(sender).strip() or "You",
            )
            self.save()
            state = self.get_state()
            state["chat_response"] = response
            return state

    def confirm_agent_action(self, action_id: str, approved: bool = True) -> dict[str, Any]:
        """Approve or cancel a queued high-risk LaptopAgent action and sync chat history."""
        with self.lock:
            result = self.laptop_agent.execute_pending(action_id, approved=approved)
            # Update the matching message bubble inside chat_engine.history
            for msgs in self.chat_engine.history.values():
                for msg in msgs:
                    aa = msg.get("agent_action")
                    if isinstance(aa, dict) and aa.get("action_id") == action_id:
                        msg["agent_action"] = result
                        if result["status"] == "executed":
                            out = (result.get("output") or "").strip()
                            msg["text"] = f"Approved & done! **{result['summary']}**" + (
                                f"\n\n```\n{out[:1000]}\n```" if out else ""
                            )
                            msg["mood"] = "focused"
                        elif result["status"] == "cancelled":
                            msg["text"] = f"Cancelled: {result['summary']}"
                            msg["mood"] = "calm"
                        else:
                            msg["text"] = f"Failed after approval: {result['summary']}"
                            msg["mood"] = "thoughtful"
            # Sync Elysium Master Controller confirmation bubble if task originated in Elysium
            for msg in self.master_agent.history:
                aa = msg.get("agent_action")
                if isinstance(aa, dict) and aa.get("action_id") == action_id:
                    msg["agent_action"] = result
                    out = (result.get("output") or "").strip()
                    if result["status"] == "executed":
                        msg["text"] = f"**Elysium approved & executed:** {result['summary']}" + (
                            f"\n\n```\n{out[:1000]}\n```" if out else ""
                        )
                        msg["mood"] = "focused"
                    elif result["status"] == "cancelled":
                        msg["text"] = f"**Elysium cancelled:** {result['summary']}"
                        msg["mood"] = "calm"
                    else:
                        msg["text"] = f"**Elysium failed after approval:** {result['summary']}"
                        msg["mood"] = "thoughtful"
            self.master_agent._save()
            self.save()
            state = self.get_state()
            state["agent_result"] = result
            return state

    def get_agent_history(self) -> dict[str, Any]:
        with self.lock:
            return {
                "history": self.laptop_agent.get_history(limit=30),
                "pending": self.laptop_agent.get_pending(),
            }

    def run_master_task(
        self,
        prompt: str,
        output_dir: str | None = None,
        allow_pc: bool = True,
        allow_web: bool = True,
        selected_roles: list[str] | None = None,
        sender: str = "You",
        session_id: str | None = None,
        project_id: str | None = None,
    ) -> dict[str, Any]:
        """Centralized Elysium controller: route ANY task (build, dev, PC, web, status) with memory & context."""
        with self.lock:
            self.tick(allow_llm=False)
            result = self.master_agent.dispatch_task(
                prompt=prompt,
                registry=self.registry,
                world_time=self.clock.simulation_time,
                activity_system=self.activity_system,
                memory_system=self.memory_system,
                social_system=self.social_system,
                learning_system=self.learning_system,
                chat_engine=self.chat_engine,
                laptop_agent=self.laptop_agent,
                llm_client=self.llm_client,
                output_dir=output_dir,
                allow_pc=allow_pc,
                allow_web=allow_web,
                allow_llm=self.enable_llm and settings.LLM_ENABLED,
                selected_roles=selected_roles,
                sender_name=str(sender).strip() or "You",
                session_id=session_id,
                project_id=project_id,
            )
            self.save()
            state = self.get_state()
            state["master_result"] = result
            if result.get("master_run"):
                state["master_run"] = result["master_run"]
            return state

    def create_master_session(self, title: str = "New Chat") -> dict[str, Any]:
        with self.lock:
            sess = self.master_agent.create_session(title=title)
            state = self.get_state()
            state["active_session_id"] = sess["session_id"]
            return state

    def select_master_session(self, session_id: str) -> dict[str, Any]:
        with self.lock:
            sess = self.master_agent.select_session(session_id)
            state = self.get_state()
            state["active_session_id"] = sess["session_id"]
            return state

    def rename_master_session(self, session_id: str, title: str) -> dict[str, Any]:
        with self.lock:
            self.master_agent.rename_session(session_id, title)
            return self.get_state()

    def delete_master_session(self, session_id: str) -> dict[str, Any]:
        with self.lock:
            sess = self.master_agent.delete_session(session_id)
            state = self.get_state()
            state["active_session_id"] = sess["session_id"]
            return state

    def get_nexus_memories(self) -> dict[str, Any]:
        with self.lock:
            return {"memories": self.nexus_memory.list_all(limit=100)}

    def add_nexus_memory(self, content: str, category: str = "fact", importance: int = 8) -> dict[str, Any]:
        with self.lock:
            entry = self.nexus_memory.add(
                content=content,
                category=category,
                importance=importance,
                session_id=self.master_agent.active_session_id,
                world_time=self.clock.simulation_time,
            )
            state = self.get_state()
            state["memory_entry"] = entry
            return state

    def delete_nexus_memory(self, memory_id: str) -> dict[str, Any]:
        with self.lock:
            deleted = self.nexus_memory.delete(memory_id)
            state = self.get_state()
            state["deleted"] = deleted
            return state

    def clear_nexus_memories(self) -> dict[str, Any]:
        with self.lock:
            count = self.nexus_memory.clear()
            state = self.get_state()
            state["cleared"] = count
            return state

    def get_llm_status(self) -> dict[str, Any]:
        with self.lock:
            return self.llm_client.get_status()

    def update_llm_config(
        self,
        provider: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        target_provider: str | None = None,
        run_test: bool = False,
    ) -> dict[str, Any]:
        with self.lock:
            status = self.llm_client.save_config(
                provider=provider,
                api_key=api_key,
                model=model,
                base_url=base_url,
                target_provider=target_provider,
            )
            if run_test:
                status = self.llm_client.test_connection()
            state = self.get_state()
            state["llm_status"] = status
            return state

    def test_llm_connection(self) -> dict[str, Any]:
        with self.lock:
            status = self.llm_client.test_connection()
            state = self.get_state()
            state["llm_status"] = status
            return state

    # ---------- Project Workspace (Claude-style Projects & Artifacts) ----------
    def create_project(
        self,
        name: str,
        description: str = "",
        instructions: str = "",
        tech_stack: str = "Python + HTML/CSS/JS",
        target_dir: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            proj = self.project_manager.create_project(
                name=name,
                description=description,
                instructions=instructions,
                tech_stack=tech_stack,
                target_dir=target_dir,
            )
            state = self.get_state()
            state["project"] = proj
            return state

    def select_project(self, project_id: str | None) -> dict[str, Any]:
        with self.lock:
            proj = self.project_manager.select_project(project_id)
            state = self.get_state()
            state["project"] = proj
            return state

    def update_project(
        self,
        project_id: str,
        name: str | None = None,
        description: str | None = None,
        instructions: str | None = None,
        tech_stack: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            proj = self.project_manager.update_project(
                project_id=project_id,
                name=name,
                description=description,
                instructions=instructions,
                tech_stack=tech_stack,
            )
            state = self.get_state()
            state["project"] = proj
            return state

    def delete_project(self, project_id: str, delete_files: bool = False) -> dict[str, Any]:
        with self.lock:
            self.project_manager.delete_project(project_id, delete_files=delete_files)
            return self.get_state()

    def read_project_file(self, project_id: str, rel_path: str) -> dict[str, Any]:
        with self.lock:
            return self.project_manager.read_file(project_id, rel_path)

    def write_project_file(self, project_id: str, rel_path: str, content: str) -> dict[str, Any]:
        with self.lock:
            res = self.project_manager.write_file(project_id, rel_path, content)
            state = self.get_state()
            state["file_saved"] = res
            return state

    def run_project_tests(self, project_id: str) -> dict[str, Any]:
        with self.lock:
            return self.project_manager.run_project_tests(project_id)

    def open_project_folder(self, project_id: str) -> dict[str, Any]:
        with self.lock:
            opened = self.project_manager.open_folder(project_id)
            return {"ok": True, "path": opened}

    def run_master_build(
        self,
        prompt: str,
        output_dir: str | None = None,
        allow_pc: bool = True,
        selected_roles: list[str] | None = None,
        sender: str = "You",
    ) -> dict[str, Any]:
        """Run Elysium Master Orchestrator across all AI agents and build files on PC."""
        with self.lock:
            self.tick(allow_llm=False)
            run = self.master_agent.build_project(
                prompt=prompt,
                registry=self.registry,
                world_time=self.clock.simulation_time,
                memory_system=self.memory_system,
                chat_engine=self.chat_engine,
                laptop_agent=self.laptop_agent,
                output_dir=output_dir,
                allow_pc=allow_pc,
                selected_roles=selected_roles,
                sender_name=str(sender).strip() or "You",
            )
            self.save()
            state = self.get_state()
            state["master_run"] = run
            return state

    def get_master_status(self) -> dict[str, Any]:
        with self.lock:
            return {
                "profile": self.master_agent.get_profile(),
                "history": self.master_agent.get_history(limit=30),
                "runs": self.master_agent.get_runs(limit=20),
            }

    def open_master_folder(self, run_id_or_path: str) -> dict[str, Any]:
        with self.lock:
            opened = self.master_agent.open_project_folder(run_id_or_path)
            return {"ok": True, "path": opened}


def make_handler(service: ElysiumSimulationService):
    """Build an HTTP request handler bound to a simulation service instance."""

    class ObserverRequestHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal output clean; API requests don't need noisy per-poll logs.
            return

        def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def end_headers(self) -> None:
            parsed_path = urlparse(self.path).path.lower()
            if parsed_path.endswith((".html", ".js", ".css")) or parsed_path in {"/", "/chat"}:
                self.send_header("Cache-Control", "no-store, max-age=0")
            super().end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/state":
                self._send_json(service.get_state())
                return
            if parsed.path == "/api/agent/history":
                self._send_json(service.get_agent_history())
                return
            if parsed.path == "/api/master/status":
                self._send_json(service.get_master_status())
                return
            if parsed.path == "/api/memory":
                self._send_json(service.get_nexus_memories())
                return
            if parsed.path == "/api/llm/status":
                self._send_json(service.get_llm_status())
                return
            if parsed.path == "/api/projects":
                self._send_json({"projects": service.project_manager.list_projects(), "active_project_id": service.project_manager.active_project_id})
                return
            if parsed.path == "/api/projects/file":
                qs = parse_qs(parsed.query)
                pid = (qs.get("project_id") or [""])[0]
                rel = (qs.get("path") or [""])[0]
                try:
                    self._send_json(service.read_project_file(pid, rel))
                except (KeyError, FileNotFoundError) as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                except (ValueError, PermissionError) as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if parsed.path == "/api/projects/preview":
                qs = parse_qs(parsed.query)
                pid = (qs.get("project_id") or [""])[0]
                rel = (qs.get("file") or ["web/index.html"])[0]
                try:
                    data = service.read_project_file(pid, rel)
                    html_bytes = data["content"].encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html_bytes)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline' data: blob:; script-src 'unsafe-inline'; style-src 'unsafe-inline';")
                    self.end_headers()
                    self.wfile.write(html_bytes)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            if parsed.path in {"/", "/chat", "/index.html"}:
                self.path = "/chat.html"
            super().do_GET()

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                body = self._read_json_body()
                if parsed.path == "/api/pause":
                    self._send_json(service.pause())
                elif parsed.path == "/api/resume":
                    self._send_json(service.resume())
                elif parsed.path == "/api/speed":
                    speed = float(body["speed"])
                    self._send_json(service.set_speed(speed))
                elif parsed.path == "/api/advance":
                    hours = float(body.get("hours", 1.0))
                    self._send_json(service.advance_hours(hours))
                elif parsed.path == "/api/advance_to":
                    target_hour = float(body["hour"])
                    self._send_json(service.advance_to_hour(target_hour))
                elif parsed.path == "/api/activity":
                    citizen_id = str(body["citizen_id"])
                    activity = str(body["activity"])
                    hours = float(body.get("hours", 1.0))
                    location = body.get("location")
                    self._send_json(
                        service.assign_activity(
                            citizen_id,
                            activity,
                            hours=hours,
                            location=location,
                        )
                    )
                elif parsed.path == "/api/think":
                    citizen_id = str(body["citizen_id"])
                    self._send_json(service.think_citizen(citizen_id))
                elif parsed.path == "/api/think_all":
                    self._send_json(service.think_city())
                elif parsed.path == "/api/chat":
                    self._send_json(
                        {
                            "error": (
                                "Worker AI agents are locked and non-interactive. "
                                "Send all requests to Elysium (Master Controller) via /api/master/task."
                            ),
                            "locked": True,
                            "master_endpoint": "/api/master/task",
                        },
                        status=HTTPStatus.FORBIDDEN,
                    )
                elif parsed.path == "/api/agent/confirm":
                    action_id = str(body["action_id"])
                    approved = bool(body.get("approved", False))
                    self._send_json(
                        service.confirm_agent_action(
                            action_id=action_id,
                            approved=approved,
                        )
                    )
                elif parsed.path == "/api/master/task":
                    prompt = str(body.get("prompt", ""))
                    output_dir = body.get("output_dir")
                    allow_pc = bool(body.get("allow_pc", True))
                    allow_web = bool(body.get("allow_web", True))
                    selected_roles = body.get("selected_roles")
                    sender = str(body.get("sender", "You"))
                    session_id = body.get("session_id")
                    project_id = body.get("project_id")
                    self._send_json(
                        service.run_master_task(
                            prompt=prompt,
                            output_dir=str(output_dir) if output_dir else None,
                            allow_pc=allow_pc,
                            allow_web=allow_web,
                            selected_roles=selected_roles if isinstance(selected_roles, list) else None,
                            sender=sender,
                            session_id=str(session_id) if session_id else None,
                            project_id=str(project_id) if project_id else None,
                        )
                    )
                elif parsed.path == "/api/projects/create":
                    self._send_json(
                        service.create_project(
                            name=str(body.get("name", "")),
                            description=str(body.get("description", "")),
                            instructions=str(body.get("instructions", "")),
                            tech_stack=str(body.get("tech_stack", "Python + HTML/CSS/JS")),
                            target_dir=str(body["target_dir"]) if body.get("target_dir") else None,
                        )
                    )
                elif parsed.path == "/api/projects/select":
                    self._send_json(service.select_project(body.get("project_id")))
                elif parsed.path == "/api/projects/update":
                    self._send_json(
                        service.update_project(
                            project_id=str(body["project_id"]),
                            name=body.get("name"),
                            description=body.get("description"),
                            instructions=body.get("instructions"),
                            tech_stack=body.get("tech_stack"),
                        )
                    )
                elif parsed.path == "/api/projects/delete":
                    self._send_json(
                        service.delete_project(
                            project_id=str(body["project_id"]),
                            delete_files=bool(body.get("delete_files", False)),
                        )
                    )
                elif parsed.path == "/api/projects/file":
                    self._send_json(
                        service.write_project_file(
                            project_id=str(body["project_id"]),
                            rel_path=str(body["path"]),
                            content=str(body.get("content", "")),
                        )
                    )
                elif parsed.path == "/api/projects/run_tests":
                    self._send_json(service.run_project_tests(str(body["project_id"])))
                elif parsed.path == "/api/projects/open_folder":
                    self._send_json(service.open_project_folder(str(body["project_id"])))
                elif parsed.path == "/api/master/sessions/new":
                    self._send_json(service.create_master_session(title=str(body.get("title", "New Chat"))))
                elif parsed.path == "/api/master/sessions/select":
                    self._send_json(service.select_master_session(str(body["session_id"])))
                elif parsed.path == "/api/master/sessions/rename":
                    self._send_json(service.rename_master_session(str(body["session_id"]), str(body["title"])))
                elif parsed.path == "/api/master/sessions/delete":
                    self._send_json(service.delete_master_session(str(body["session_id"])))
                elif parsed.path == "/api/memory/add":
                    self._send_json(
                        service.add_nexus_memory(
                            content=str(body.get("content", "")),
                            category=str(body.get("category", "fact")),
                            importance=int(body.get("importance", 8)),
                        )
                    )
                elif parsed.path == "/api/memory/delete":
                    self._send_json(service.delete_nexus_memory(str(body["memory_id"])))
                elif parsed.path == "/api/memory/clear":
                    self._send_json(service.clear_nexus_memories())
                elif parsed.path == "/api/llm/config":
                    self._send_json(
                        service.update_llm_config(
                            provider=body.get("provider"),
                            api_key=body.get("api_key"),
                            model=body.get("model"),
                            base_url=body.get("base_url"),
                            target_provider=body.get("target_provider"),
                            run_test=bool(body.get("test", False)),
                        )
                    )
                elif parsed.path == "/api/llm/test":
                    self._send_json(service.test_llm_connection())
                elif parsed.path == "/api/master/build":
                    prompt = str(body.get("prompt", ""))
                    output_dir = body.get("output_dir")
                    allow_pc = bool(body.get("allow_pc", True))
                    selected_roles = body.get("selected_roles")
                    sender = str(body.get("sender", "You"))
                    self._send_json(
                        service.run_master_build(
                            prompt=prompt,
                            output_dir=str(output_dir) if output_dir else None,
                            allow_pc=allow_pc,
                            selected_roles=selected_roles if isinstance(selected_roles, list) else None,
                            sender=sender,
                        )
                    )
                elif parsed.path == "/api/master/open_folder":
                    target = str(body.get("run_id") or body.get("path") or "")
                    self._send_json(service.open_master_folder(target))
                elif parsed.path == "/api/train":
                    epochs = int(body.get("epochs", 40))
                    ppo_epochs = int(body.get("ppo_epochs", 4))
                    raw_clip = body.get("clip_epsilon")
                    clip_epsilon = float(raw_clip) if raw_clip is not None else None
                    self._send_json(
                        service.train_models(
                            epochs=epochs,
                            ppo_epochs=ppo_epochs,
                            clip_epsilon=clip_epsilon,
                        )
                    )
                elif parsed.path == "/api/learn":
                    citizen_id = body.get("citizen_id")
                    topic = body.get("topic")
                    self._send_json(service.learn_from_web(citizen_id=citizen_id, topic=topic))
                elif parsed.path == "/api/learn_domain":
                    citizen_id = body.get("citizen_id")
                    raw_count = body.get("count")
                    count = int(raw_count) if raw_count is not None else None
                    self._send_json(service.learn_domains(citizen_id=citizen_id, count=count))
                elif parsed.path == "/api/save":
                    service.save()
                    self._send_json({"ok": True})
                else:
                    self._send_json(
                        {"error": "Endpoint not found"},
                        status=HTTPStatus.NOT_FOUND,
                    )
            except KeyError as exc:
                self._send_json(
                    {"error": str(exc)},
                    status=HTTPStatus.NOT_FOUND,
                )
            except (ValueError, TypeError, json.JSONDecodeError, ConnectionError) as exc:
                self._send_json(
                    {"error": str(exc)},
                    status=HTTPStatus.BAD_REQUEST,
                )

    return ObserverRequestHandler


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    service = ElysiumSimulationService(enable_llm=True)
    service.start_background_loop()
    server = ThreadingHTTPServer((host, port), make_handler(service))
    llm_status = service.llm_client.get_status()
    llm_mode = f"{llm_status['active_provider']}/{llm_status['active_model']}" if llm_status["configured"] else "Fallback — configure LLM in UI"
    print(f"[ELYSIUM STUDIO] Running at http://{host}:{port} ({llm_mode})")
    print("[ELYSIUM STUDIO] Press Ctrl+C to save and stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[OBSERVER] Saving world state and shutting down...")
        service.stop_background_loop()
        service.save()
        server.server_close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Elysium Studio — Generative AI & Multi-Agent App Builder")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port)
