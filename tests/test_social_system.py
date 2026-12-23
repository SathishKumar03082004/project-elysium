from datetime import datetime

from elysium.agents.citizen import Citizen, Needs, Personality
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import DecisionEngine
from elysium.memory import MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.simulation.needs_system import NeedsSystem
from elysium.social import SocialSystem


def make_citizen(citizen_id, name, occupation, sociability=75, empathy=80):
    return Citizen(
        citizen_id=citizen_id,
        name=name,
        age=26,
        biography=f"{name} is a {occupation}.",
        occupation=occupation,
        personality=Personality(sociability=sociability, empathy=empathy),
        needs=Needs(),
    )


def test_social_interaction_updates_affinity_and_mutual_memories(tmp_path):
    social = SocialSystem()
    memory = MemorySystem()

    arin = make_citizen("CIT-0001", "Arin", "Researcher")
    lina = make_citizen("CIT-0008", "Lina", "Scientist")

    convo = social.interact(
        arin,
        lina,
        location="plaza",
        world_time=datetime(1, 1, 1, 18, 0),
        memory_system=memory,
    )

    assert convo is not None
    assert convo["topic"]
    rel = social.get_relationship("CIT-0001", "CIT-0008")
    assert rel.interactions == 1
    assert rel.affinity > 10.0

    assert any("Lina" in m.description for m in memory.get_recent_memories("CIT-0001", 5))
    assert any("Arin" in m.description for m in memory.get_recent_memories("CIT-0008", 5))

    save_path = tmp_path / "relationships.json"
    social.save(save_path)
    restored = SocialSystem.load(save_path)
    assert restored.get_relationship("CIT-0001", "CIT-0008").interactions == 1


def test_decision_engine_generates_planned_next_and_prefers_friend_location():
    activity_system = ActivitySystem()
    social = SocialSystem()
    engine = DecisionEngine(use_llm=False)

    arin = make_citizen("CIT-0001", "Arin", "Researcher", sociability=85)
    arin.needs.social = 75
    rel = social.get_relationship("CIT-0001", "CIT-0004")
    rel.affinity = 70.0  # close friend Elena at dining_hall

    decision = engine.decide(
        arin,
        datetime(1, 1, 1, 18, 30),
        activity_system,
        world_context={
            "citizens_by_location": {"dining_hall": ["Elena"], "plaza": ["Omar"]},
            "citizen_names": {"CIT-0004": "Elena", "CIT-0009": "Omar"},
        },
        social_system=social,
    )

    assert decision.activity == "socialize"
    assert decision.location == "dining_hall"
    assert decision.social_target == "Elena"
    assert isinstance(decision.planned_next, list)
    assert len(decision.planned_next) >= 1


def test_activity_system_triggers_social_conversation_on_completion():
    activity_system = ActivitySystem()
    needs_system = NeedsSystem()
    memory_system = MemorySystem()
    social_system = SocialSystem()
    engine = DecisionEngine(use_llm=False)

    registry = CitizenRegistry(maximum_population=10)
    arin = make_citizen("CIT-0001", "Arin", "Researcher", sociability=90)
    arin.needs.social = 80
    elena = make_citizen("CIT-0004", "Elena", "Teacher", sociability=90)
    elena.location = "plaza"
    elena.current_activity = "socialize"
    elena.activity_remaining_hours = 2.0

    registry.register(arin)
    registry.register(elena)

    activity_system.advance(
        registry,
        5400,
        needs_system,
        datetime(1, 1, 1, 18, 0),
        memory_system=memory_system,
        decision_engine=engine,
        allow_llm=False,
        social_system=social_system,
    )

    assert len(social_system.recent_conversations) >= 1
    assert len(arin.planned_next) >= 1
