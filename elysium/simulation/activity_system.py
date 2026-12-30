from datetime import timedelta


class ActivitySystem:

    ACTIVITIES = {
        "idle": 1.0,
        "sleep": 8.0,
        "eat": 0.5,
        "work": 4.0,
        "socialize": 1.0,
        "walk": 0.5,
    }

    ACTIVITY_LOCATIONS = {
        "idle": "home",
        "sleep": "home",
        "eat": "dining_hall",
        "socialize": "plaza",
        "work": "workplace",
        "walk": "plaza",
    }

    OCCUPATION_WORKPLACES = {
        # Tech AI Agent Roles
        "Software Architect": "research_lab",
        "Software Developer": "workshop",
        "QA Tester": "clinic",
        "Requirements Analyst": "school",
        "DevOps Engineer": "construction_site",
        "Cybersecurity Engineer": "observatory",
        "Game Developer": "studio",
        "AI/ML Engineer": "research_lab",
        "Backend Engineer": "market",
        "Frontend Developer": "library",
        # Legacy occupation aliases for backward compatibility
        "Researcher": "research_lab",
        "Engineer": "workshop",
        "Farmer": "farm",
        "Teacher": "school",
        "Builder": "construction_site",
        "Doctor": "clinic",
        "Artist": "studio",
        "Scientist": "observatory",
        "Merchant": "market",
        "Writer": "library",
    }

    def __init__(self):
        self.max_transitions_per_update = 1000

    def get_location_for_activity(self, citizen, activity):
        """Resolve the default city location for a citizen's activity."""

        activity = activity.lower().strip()

        if activity == "work":
            return self.OCCUPATION_WORKPLACES.get(
                citizen.occupation,
                "workplace"
            )

        return self.ACTIVITY_LOCATIONS.get(activity, "home")

    def can_perform(self, citizen, activity):
        """Check whether a citizen can perform an activity."""

        if citizen.status != "alive":
            return False

        if activity not in self.ACTIVITIES:
            return False

        needs = citizen.needs

        if activity == "eat":
            return needs.hunger >= 10

        if activity == "sleep":
            return needs.energy < 95

        if activity == "work":
            return (
                needs.energy > 15
                and needs.hunger < 90
                and needs.health > 20
            )

        if activity == "socialize":
            return needs.social >= 10

        if activity == "walk":
            return needs.energy > 10 and needs.health > 15

        return True

    def start_activity(
        self,
        citizen,
        activity,
        duration_hours=None,
        location=None,
        check_requirements=False,
        thought=None,
        goal=None,
        decision_source="manual",
        planned_next=None
    ):
        """Start or manually assign an activity and update citizen location."""

        activity = activity.lower().strip()

        if activity not in self.ACTIVITIES:
            raise ValueError(
                f"Unknown activity: {activity}"
            )

        if citizen.status != "alive":
            raise ValueError(
                "Cannot assign an activity to a non-living citizen."
            )

        if check_requirements and not self.can_perform(citizen, activity):
            raise ValueError(
                f"{citizen.name} cannot perform {activity} right now."
            )

        duration = (
            self.ACTIVITIES[activity]
            if duration_hours is None
            else duration_hours
        )

        if duration <= 0:
            raise ValueError(
                "Activity duration must be greater than zero."
            )

        resolved_location = (
            location.strip()
            if location is not None
            else self.get_location_for_activity(citizen, activity)
        )

        if not resolved_location:
            raise ValueError("Location cannot be empty.")

        citizen.current_activity = activity
        citizen.activity_remaining_hours = float(duration)
        citizen.location = resolved_location
        if thought is not None:
            citizen.current_thought = thought
        elif decision_source == "manual":
            citizen.current_thought = (
                f"Assigned to {activity} at {resolved_location.replace('_', ' ')}."
            )
        if goal is not None:
            citizen.current_goal = goal
        elif decision_source == "manual":
            citizen.current_goal = f"{activity.capitalize()} ({duration:.1f}h)"
        citizen.decision_source = decision_source
        if planned_next is not None:
            citizen.planned_next = list(planned_next)

    def choose_next_activity(self, citizen, world_time):
        """
        Choose an activity based on needs and world time.

        Priority:
        1. Eat when very hungry.
        2. Sleep when exhausted.
        3. Socialize when isolated.
        4. Work during working hours.
        5. Idle otherwise.
        """

        needs = citizen.needs

        if needs.hunger >= 65 and self.can_perform(citizen, "eat"):
            return "eat"

        if needs.energy <= 30 and self.can_perform(citizen, "sleep"):
            return "sleep"

        if needs.social >= 70 and self.can_perform(citizen, "socialize"):
            return "socialize"

        # Normal working hours: 08:00 to 17:00.
        if (
            8 <= world_time.hour < 17
            and self.can_perform(citizen, "work")
        ):
            return "work"

        # At night, prioritize sleep if energy is not high.
        if (
            (world_time.hour >= 22 or world_time.hour < 6)
            and needs.energy < 90
            and self.can_perform(citizen, "sleep")
        ):
            return "sleep"

        return "idle"

    def get_activity_duration(self, activity, world_time, preferred_hours=None):
        """Get the duration of an activity, honoring optional agent preference."""

        duration = (
            float(preferred_hours)
            if preferred_hours is not None and preferred_hours > 0
            else self.ACTIVITIES[activity]
        )

        # Don't schedule work beyond the normal workday.
        if activity == "work" and 8 <= world_time.hour < 17:
            remaining_workday = 17.0 - (
                world_time.hour
                + world_time.minute / 60.0
                + world_time.second / 3600.0
            )

            duration = min(duration, remaining_workday)

        # Avoid zero-duration work near the end of the day.
        if duration <= 0:
            return 1.0

        return duration

    @staticmethod
    def build_world_context(registry):
        """Build a snapshot of where alive citizens are currently located."""
        citizens_by_location = {}
        citizen_names = {}
        for c in registry.get_all():
            citizen_names[c.citizen_id] = c.name
            if c.status == "alive":
                citizens_by_location.setdefault(c.location, []).append(c.name)
        return {
            "citizens_by_location": citizens_by_location,
            "citizen_names": citizen_names,
        }

    def advance(
        self,
        registry,
        elapsed_seconds,
        needs_system,
        start_simulation_time,
        memory_system=None,
        decision_engine=None,
        allow_llm=False,
        max_llm_calls=3,
        social_system=None,
        learning_system=None,
        auto_study=False
    ):
        """
        Advance every citizen's activity by elapsed simulation time.

        Activity effects are applied in small segments so citizens
        can automatically switch activities during a long update.
        """

        if elapsed_seconds <= 0:
            return

        remaining_world_hours = elapsed_seconds / 3600.0
        transition_limit = max(
            self.max_transitions_per_update,
            int(remaining_world_hours * 10) + 100
        )
        llm_calls_used = 0

        for citizen in registry.get_all():

            if citizen.status != "alive":
                continue

            world_time = start_simulation_time
            remaining = remaining_world_hours
            transitions = 0
            activity_total_hours = citizen.activity_remaining_hours
            had_active_task = citizen.activity_remaining_hours > 1e-9

            while remaining > 1e-9:

                if citizen.status != "alive":
                    break

                if transitions >= transition_limit:
                    raise RuntimeError(
                        f"Too many activity transitions for "
                        f"{citizen.citizen_id}"
                    )

                # Start a new activity when the previous one finishes.
                if citizen.activity_remaining_hours <= 1e-9:

                    if decision_engine is not None:
                        can_call_llm = allow_llm and llm_calls_used < max_llm_calls
                        world_context = self.build_world_context(registry)
                        decision = decision_engine.decide(
                            citizen=citizen,
                            world_time=world_time,
                            activity_system=self,
                            memory_system=memory_system,
                            allow_llm=can_call_llm,
                            world_context=world_context,
                            social_system=social_system,
                            learning_system=learning_system,
                        )
                        if decision.source == "llm":
                            llm_calls_used += 1

                        duration = self.get_activity_duration(
                            decision.activity,
                            world_time,
                            preferred_hours=decision.duration_hours,
                        )

                        self.start_activity(
                            citizen,
                            decision.activity,
                            duration,
                            location=decision.location,
                            check_requirements=True,
                            thought=decision.thought,
                            goal=decision.goal,
                            decision_source=decision.source,
                            planned_next=decision.planned_next,
                        )
                    else:
                        next_activity = self.choose_next_activity(
                            citizen,
                            world_time
                        )

                        duration = self.get_activity_duration(
                            next_activity,
                            world_time
                        )

                        self.start_activity(
                            citizen,
                            next_activity,
                            duration,
                            check_requirements=True,
                            decision_source="heuristic",
                        )

                    activity_total_hours = duration
                    had_active_task = True
                    transitions += 1

                segment_hours = min(
                    remaining,
                    citizen.activity_remaining_hours
                )
                active_activity = citizen.current_activity
                active_location = citizen.location
                pre_time = world_time
                pre_needs = {
                    "hunger": citizen.needs.hunger,
                    "energy": citizen.needs.energy,
                    "social": citizen.needs.social,
                    "happiness": citizen.needs.happiness,
                    "health": citizen.needs.health,
                }

                # Apply Day 4 needs effects.
                needs_system.apply_activity(
                    citizen,
                    active_activity,
                    segment_hours
                )

                if citizen.status == "alive":
                    citizen.activity_remaining_hours -= segment_hours

                remaining -= segment_hours
                world_time += timedelta(hours=segment_hours)

                peer_citizens = [
                    other
                    for other in registry.get_all()
                    if other.status == "alive"
                    and other.citizen_id != citizen.citizen_id
                    and other.location == active_location
                ]

                if learning_system is not None:
                    valid_next = [
                        act for act in self.ACTIVITIES if self.can_perform(citizen, act)
                    ] or ["idle"]
                    learning_system.observe_transition(
                        citizen=citizen,
                        pre_needs=pre_needs,
                        activity=active_activity,
                        pre_time=pre_time,
                        post_time=world_time,
                        crowd_density=min(1.0, len(peer_citizens) / 4.0),
                        valid_next_actions=valid_next,
                    )

                if citizen.status == "alive" and had_active_task and citizen.activity_remaining_hours <= 1e-9:
                    if active_activity == "socialize" and social_system is not None and peer_citizens:
                        companion = social_system.best_companion_for(citizen, peer_citizens)
                        if companion is not None:
                            can_chat_llm = allow_llm and llm_calls_used < max_llm_calls
                            convo = social_system.interact(
                                citizen,
                                companion,
                                active_location,
                                world_time,
                                memory_system=memory_system,
                                llm_client=getattr(decision_engine, "llm_client", None),
                                allow_llm=can_chat_llm,
                                learning_system=learning_system,
                            )
                            if convo and convo.get("source") == "llm":
                                llm_calls_used += 1
                    elif memory_system is not None:
                        if active_activity == "socialize" and peer_citizens:
                            peer_names = [p.name for p in peer_citizens[:2]]
                            memory_system.record_event(
                                citizen=citizen,
                                event_type="social",
                                description=(
                                    f"Socialized with {', '.join(peer_names)} "
                                    f"at {active_location} ({activity_total_hours:.1f}h)."
                                ),
                                world_time=world_time,
                                importance=6,
                                location=active_location,
                                tags=["social", active_location, *peer_names],
                            )
                        else:
                            memory_system.record_activity_completed(
                                citizen,
                                active_activity,
                                active_location,
                                activity_total_hours,
                                world_time,
                            )
                    if (
                        auto_study
                        and learning_system is not None
                        and active_activity in {"work", "walk"}
                    ):
                        learning_system.auto_study_step(
                            citizen=citizen,
                            location=active_location,
                            world_time=world_time,
                            memory_system=memory_system,
                            llm_client=getattr(decision_engine, "llm_client", None) if allow_llm else None,
                            allow_web=False,
                        )
                    had_active_task = False

                if memory_system is not None:
                    memory_system.record_state_transitions(citizen, world_time)

    def get_activity_report(self, registry):
        """Return current activity and state information for all citizens."""

        report = []

        for citizen in registry.get_all():
            report.append({
                "citizen_id": citizen.citizen_id,
                "name": citizen.name,
                "occupation": citizen.occupation,
                "activity": citizen.current_activity,
                "location": citizen.location,
                "life_state": citizen.life_state,
                "status": citizen.status,
                "goal": citizen.current_goal,
                "thought": citizen.current_thought,
                "decision_source": citizen.decision_source,
                "remaining_hours": citizen.activity_remaining_hours,
            })

        return report