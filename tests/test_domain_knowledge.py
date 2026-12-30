import json
from datetime import datetime

from elysium.agents.citizen import Citizen, Needs, Personality
from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import (
    DOMAIN_CURRICULA,
    DecisionEngine,
    LearningSystem,
    WebKnowledgeFetcher,
    classify_domain_for_topic,
    get_domain_topics,
    is_topic_in_domain,
)
from elysium.memory import MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.simulation.needs_system import NeedsSystem
from elysium.social import SocialSystem


class _FakeResponse:
    def __init__(self, payload: dict):
        self._bytes = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _make_citizen(citizen_id: str, name: str, occupation: str) -> Citizen:
    return Citizen(
        citizen_id=citizen_id,
        name=name,
        age=28,
        biography=f"{name} works as a {occupation}.",
        occupation=occupation,
        personality=Personality(curiosity=85, discipline=80),
        needs=Needs(),
    )


def test_every_starter_occupation_has_complete_curriculum():
    occupations = {p["occupation"] for p in CitizenFactory.INITIAL_CITIZENS}
    assert len(occupations) == 10

    for occ in occupations:
        assert occ in DOMAIN_CURRICULA
        profile = DOMAIN_CURRICULA[occ]
        topics = profile["topics"]
        assert len(topics) == 10
        titles = [t for t, _ in topics]
        assert len(titles) == len(set(titles))
        assert all(summary.strip() for _, summary in topics)
        assert profile["study_locations"]


def test_domain_classification_and_relevance():
    assert is_topic_in_domain("Mechanical engineering", "Engineer") is True
    assert is_topic_in_domain("Robotics", "Engineer") is True
    assert is_topic_in_domain("Hydroponics", "Engineer") is False

    domain, skill, in_domain = classify_domain_for_topic("Hydroponics", preferred_occupation="Engineer")
    assert domain == "Agriculture & Sustainability"
    assert skill == "agriculture"
    assert in_domain is False

    domain_ok, skill_ok, in_domain_ok = classify_domain_for_topic("Robotics", preferred_occupation="Engineer")
    assert domain_ok == "Engineering"
    assert skill_ok == "engineering"
    assert in_domain_ok is True


def test_engineer_masters_full_engineering_curriculum_into_memory():
    learning = LearningSystem()
    memory = MemorySystem()
    mira = _make_citizen("CIT-0002", "Mira", "Engineer")

    learned = learning.learn_domain_curriculum(
        citizen=mira,
        world_time=datetime(1, 1, 1, 10, 0),
        memory_system=memory,
        allow_curriculum_fallback=True,
        allow_web=False,
    )

    expected_topics = get_domain_topics("Engineer")
    assert len(learned) == len(expected_topics)
    assert all(item["in_domain"] is True for item in learned)
    assert all(item["skill"] == "engineering" for item in learned)

    prog = learning.get_domain_curriculum(mira)
    assert prog["learned_count"] == 10
    assert prog["total_topics"] == 10
    assert prog["mastery_pct"] == 100.0
    assert prog["next_topic"] is None
    assert prog["skill_level"] == 50.0

    # Every engineering topic is stored permanently in long-term AI memory
    lt_descriptions = [m.description for m in memory.store.get_long_term("CIT-0002", 20)]
    for topic in expected_topics:
        assert any(topic in desc for desc in lt_descriptions)


def test_learn_from_internet_progresses_and_prefers_live_web():
    calls = []

    def fake_opener(req, timeout=6.0):
        calls.append(req.full_url)
        slug = req.full_url.rsplit("/", 1)[-1].replace("_", " ")
        return _FakeResponse({
            "title": slug,
            "extract": f"Live summary for {slug}.",
            "content_urls": {"desktop": {"page": req.full_url}},
        })

    learning = LearningSystem(web_fetcher=WebKnowledgeFetcher(opener=fake_opener))
    memory = MemorySystem()
    mira = _make_citizen("CIT-0002", "Mira", "Engineer")

    first = learning.learn_from_internet(mira, world_time=datetime(1, 1, 1, 9, 0), memory_system=memory)
    second = learning.learn_from_internet(mira, world_time=datetime(1, 1, 1, 10, 0), memory_system=memory)

    assert first["source"] == "wikipedia"
    assert second["source"] == "wikipedia"
    assert first["topic"] == "Renewable energy"
    assert second["topic"] == "Mechanical engineering"
    assert len([u for u in calls if "wikipedia.org" in u]) == 2
    assert len(calls) >= 2

    # Cross-domain topic earns lower skill gain (+2.5) than in-domain (+5.0)
    cross = learning.learn_from_internet(
        mira,
        topic="Hydroponics",
        world_time=datetime(1, 1, 1, 11, 0),
        memory_system=memory,
    )
    assert cross["in_domain"] is False
    assert cross["skill"] == "agriculture"
    assert learning.get_model("CIT-0002").skills["agriculture"] == 2.5
    assert learning.get_model("CIT-0002").skills["engineering"] == 10.0


def test_learn_all_domains_and_domain_prioritized_peer_sharing():
    registry = CitizenRegistry(maximum_population=10)
    for c in CitizenFactory.create_initial_population(10, "Year 01 | Month 01 | Day 01"):
        registry.register(c)

    learning = LearningSystem()
    memory = MemorySystem()
    social = SocialSystem()

    report = learning.learn_all_domains(
        registry=registry,
        count_per_citizen=2,
        world_time=datetime(1, 1, 1, 12, 0),
        memory_system=memory,
        allow_curriculum_fallback=True,
        allow_web=False,
    )
    assert report["citizens_processed"] == 10
    assert report["topics_learned"] == 20

    # Teacher knows a cross-domain topic + a topic in the student's domain ("Code refactoring")
    arin = registry.get("CIT-0001")
    mira = registry.get("CIT-0002")
    learning.learn_from_internet(
        arin,
        topic="Code refactoring",
        world_time=datetime(1, 1, 1, 13, 0),
        memory_system=memory,
        allow_curriculum_fallback=True,
        allow_web=False,
    )
    learning.learn_from_internet(
        arin,
        topic="Poetry",
        world_time=datetime(1, 1, 1, 13, 30),
        memory_system=memory,
        allow_curriculum_fallback=True,
        allow_web=False,
    )

    shared = learning.share_knowledge(arin, mira, datetime(1, 1, 1, 14, 0), memory_system=memory)
    assert shared is not None
    assert shared["topic"] == "Code refactoring"
    assert shared["in_domain"] is True


def test_auto_study_during_work_and_decision_thought_uses_domain_knowledge():
    registry = CitizenRegistry(maximum_population=10)
    mira = _make_citizen("CIT-0002", "Mira", "Engineer")
    mira.personality.discipline = 90  # Matches Mira's starter profile
    mira.location = "workshop"
    mira.current_activity = "work"
    mira.activity_remaining_hours = 1.0
    registry.register(mira)

    activity_system = ActivitySystem()
    needs_system = NeedsSystem()
    memory_system = MemorySystem()
    learning_system = LearningSystem()
    engine = DecisionEngine(use_llm=False)

    activity_system.advance(
        registry=registry,
        elapsed_seconds=3600,
        needs_system=needs_system,
        start_simulation_time=datetime(1, 1, 1, 9, 0),
        memory_system=memory_system,
        decision_engine=engine,
        allow_llm=False,
        learning_system=learning_system,
        auto_study=True,
    )

    prog = learning_system.get_domain_curriculum(mira)
    assert prog["learned_count"] == 1
    assert prog["learned_topics"] == ["Renewable energy"]

    decision = engine.decide(
        mira,
        datetime(1, 1, 1, 11, 0),
        activity_system,
        memory_system=memory_system,
        learning_system=learning_system,
    )
    assert decision.activity == "work"
    assert "Renewable energy" in decision.thought
