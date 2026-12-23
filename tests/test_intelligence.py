from datetime import datetime
from types import SimpleNamespace

from elysium.agents.citizen import Citizen, Needs, Personality
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import DecisionEngine, LLMClient
from elysium.memory import MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.simulation.needs_system import NeedsSystem


def create_citizen(
    citizen_id="CIT-0001",
    name="Arin",
    occupation="Researcher",
    personality=None,
):
    return Citizen(
        citizen_id=citizen_id,
        name=name,
        age=25,
        biography="A curious researcher.",
        occupation=occupation,
        personality=personality or Personality(),
        needs=Needs(),
    )


def test_heuristic_evening_personality_drives_walk_or_socialize():
    activity_system = ActivitySystem()
    engine = DecisionEngine(use_llm=False)

    curious = create_citizen(
        personality=Personality(curiosity=90, sociability=40)
    )
    decision_curious = engine.decide(
        curious,
        datetime(1, 1, 1, 19, 0),
        activity_system,
    )
    assert decision_curious.activity == "walk"
    assert decision_curious.location in {"library", "observatory", "plaza"}
    assert decision_curious.thought

    extrovert = create_citizen(
        citizen_id="CIT-0009",
        name="Omar",
        occupation="Merchant",
        personality=Personality(curiosity=50, sociability=95),
    )
    decision_extrovert = engine.decide(
        extrovert,
        datetime(1, 1, 1, 19, 0),
        activity_system,
    )
    assert decision_extrovert.activity == "socialize"
    assert decision_extrovert.location == "plaza"


def test_llm_decision_accepted_when_valid():
    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=(
                        '{"activity": "walk", "location": "observatory", '
                        '"goal": "Stargaze and reflect", '
                        '"thought": "Clear skies tonight—walking to the observatory."}'
                    )
                )
            )
        ]
    )
    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: fake_response)
        )
    )

    llm = LLMClient(api_key="test-key", client=fake_client)
    engine = DecisionEngine(llm_client=llm, use_llm=True)
    activity_system = ActivitySystem()
    citizen = create_citizen()

    decision = engine.decide(
        citizen,
        datetime(1, 1, 1, 20, 0),
        activity_system,
        allow_llm=True,
    )
    assert decision.source == "llm"
    assert decision.activity == "walk"
    assert decision.location == "observatory"
    assert decision.goal == "Stargaze and reflect"


def test_invalid_llm_activity_falls_back_to_heuristic():
    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=(
                        '{"activity": "teleport", "location": "mars", '
                        '"goal": "Fly", "thought": "Invalid"}'
                    )
                )
            )
        ]
    )
    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: fake_response)
        )
    )

    llm = LLMClient(api_key="test-key", client=fake_client)
    engine = DecisionEngine(llm_client=llm, use_llm=True)
    activity_system = ActivitySystem()
    citizen = create_citizen()
    citizen.needs.hunger = 80

    decision = engine.decide(
        citizen,
        datetime(1, 1, 1, 12, 0),
        activity_system,
        allow_llm=True,
    )
    assert decision.source == "heuristic"
    assert decision.activity == "eat"
    assert decision.location == "dining_hall"


def test_activity_system_advance_updates_citizen_goal_and_thought():
    activity_system = ActivitySystem()
    needs_system = NeedsSystem()
    memory_system = MemorySystem()
    engine = DecisionEngine(use_llm=False)

    registry = CitizenRegistry(maximum_population=10)
    citizen = create_citizen()
    registry.register(citizen)

    activity_system.advance(
        registry,
        1800,
        needs_system,
        datetime(1, 1, 1, 9, 0),
        memory_system=memory_system,
        decision_engine=engine,
        allow_llm=False,
    )

    assert citizen.current_activity == "work"
    assert citizen.location == "research_lab"
    assert "duties" in citizen.current_goal.lower()
    assert citizen.current_thought != ""


def test_social_awareness_picks_populated_spot_and_records_companion():
    activity_system = ActivitySystem()
    needs_system = NeedsSystem()
    memory_system = MemorySystem()
    engine = DecisionEngine(use_llm=False)

    registry = CitizenRegistry(maximum_population=10)
    arin = create_citizen(
        personality=Personality(sociability=85)
    )
    arin.needs.social = 75
    mira = create_citizen(citizen_id="CIT-0002", name="Mira", occupation="Engineer")
    mira.location = "plaza"
    mira.current_activity = "socialize"
    mira.activity_remaining_hours = 2.0

    registry.register(arin)
    registry.register(mira)

    activity_system.advance(
        registry,
        5400,  # 1.5h — enough to finish 1.5h socialize for sociability >= 75
        needs_system,
        datetime(1, 1, 1, 18, 0),
        memory_system=memory_system,
        decision_engine=engine,
        allow_llm=False,
    )

    social_memories = memory_system.store.search("CIT-0001", event_type="social")
    assert len(social_memories) >= 1
    assert any("Mira" in m.description for m in social_memories)


def test_memory_anti_repetition_encourages_walk_after_repeated_work():
    activity_system = ActivitySystem()
    memory_system = MemorySystem()
    engine = DecisionEngine(use_llm=False)

    citizen = create_citizen(
        personality=Personality(curiosity=90, discipline=60)
    )
    for i in range(2):
        memory_system.record_activity_completed(
            citizen=citizen,
            activity="work",
            location="research_lab",
            duration_hours=3.0,
            world_time=datetime(1, 1, 1, 10 + i, 0),
        )

    decision = engine.decide(
        citizen,
        datetime(1, 1, 1, 15, 0),
        activity_system,
        memory_system=memory_system,
        allow_llm=False,
    )
    assert decision.activity == "walk"


def test_llm_duration_and_social_target_parsed():
    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=(
                        '{"activity": "socialize", "location": "plaza", '
                        '"duration_hours": 1.5, '
                        '"goal": "Debate science with Lina", '
                        '"thought": "Seeing Lina at the plaza is the break I need.", '
                        '"social_target": "Lina"}'
                    )
                )
            )
        ]
    )
    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: fake_response)
        )
    )

    llm = LLMClient(api_key="test-key", client=fake_client)
    engine = DecisionEngine(llm_client=llm, use_llm=True)
    activity_system = ActivitySystem()
    citizen = create_citizen()
    citizen.needs.social = 40

    decision = engine.decide(
        citizen,
        datetime(1, 1, 1, 18, 0),
        activity_system,
        allow_llm=True,
        world_context={"citizens_by_location": {"plaza": ["Lina"]}},
    )
    assert decision.source == "llm"
    assert decision.duration_hours == 1.5
    assert decision.social_target == "Lina"
