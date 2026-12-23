import io
import json
from datetime import datetime

import pytest

from elysium.agents.citizen import Citizen, Needs, Personality
from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import (
    CitizenLearningModel,
    DecisionEngine,
    LearningSystem,
    WebKnowledgeFetcher,
    extract_state_features,
)
from elysium.memory import MemoryStore, MemorySystem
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


def make_citizen(citizen_id="CIT-0001", name="Arin", occupation="Researcher"):
    return Citizen(
        citizen_id=citizen_id,
        name=name,
        age=25,
        biography="A curious researcher.",
        occupation=occupation,
        personality=Personality(curiosity=90, discipline=75),
        needs=Needs(),
    )


def test_q_learner_updates_weights_and_persists(tmp_path):
    system = LearningSystem()
    citizen = make_citizen()
    pre = {"hunger": 85.0, "energy": 80.0, "social": 20.0, "happiness": 70.0, "health": 100.0}
    citizen.needs.hunger = 25.0
    citizen.needs.happiness = 72.0

    reward = system.observe_transition(
        citizen=citizen,
        pre_needs=pre,
        activity="eat",
        pre_time=datetime(1, 1, 1, 12, 0),
        post_time=datetime(1, 1, 1, 12, 30),
    )

    assert reward > 0
    model = system.get_model("CIT-0001")
    assert model.episodes == 1

    path = tmp_path / "learning_state.json"
    system.save(path)
    restored = LearningSystem.load(path)
    assert restored.get_model("CIT-0001").episodes == 1
    assert restored.get_model("CIT-0001").avg_reward == model.avg_reward


def test_train_all_trains_every_citizen_and_steers_decisions():
    registry = CitizenRegistry(maximum_population=10)
    for c in CitizenFactory.create_initial_population(10, "Year 01 | Month 01 | Day 01"):
        registry.register(c)

    needs_system = NeedsSystem()
    activity_system = ActivitySystem()
    learning_system = LearningSystem()

    report = learning_system.train_all(
        registry=registry,
        needs_system=needs_system,
        activity_system=activity_system,
        epochs=25,
    )

    assert report["citizens_trained"] == 10
    for cid, stats in report["results"].items():
        assert stats["episodes"] == 25
        assert stats["epsilon"] < 0.25

    # Verify DecisionEngine consumes the trained model cleanly
    engine = DecisionEngine(use_llm=False)
    arin = registry.get("CIT-0001")
    arin.needs.hunger = 80
    decision = engine.decide(
        arin,
        datetime(1, 1, 1, 12, 0),
        activity_system,
        learning_system=learning_system,
    )
    assert decision.activity == "eat"


def test_web_knowledge_fetcher_wikipedia_and_ddg_fallback():
    def fake_wiki_opener(req, timeout=6.0):
        return _FakeResponse({
            "title": "Quantum computing",
            "extract": "Quantum computing uses quantum-mechanical phenomena to perform computation.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_computing"}},
        })

    fetcher = WebKnowledgeFetcher(opener=fake_wiki_opener)
    article = fetcher.fetch_topic("Quantum computing")
    assert article["source"] == "wikipedia"
    assert article["title"] == "Quantum computing"
    assert "quantum-mechanical" in article["summary"]

    # When Wikipedia returns empty extract, falls back to DuckDuckGo
    def fake_ddg_opener(req, timeout=6.0):
        if "wikipedia.org" in req.full_url:
            return _FakeResponse({})
        return _FakeResponse({
            "Heading": "Hydroponics",
            "AbstractText": "Hydroponics is a method of growing plants without soil.",
            "AbstractURL": "https://duckduckgo.com/Hydroponics",
        })

    fetcher_ddg = WebKnowledgeFetcher(opener=fake_ddg_opener)
    ddg_article = fetcher_ddg.fetch_topic("Hydroponics")
    assert ddg_article["source"] == "duckduckgo"
    assert "without soil" in ddg_article["summary"]


def test_learn_from_internet_updates_knowledge_skills_and_memory():
    def fake_opener(req, timeout=6.0):
        return _FakeResponse({
            "title": "Renewable energy",
            "extract": "Renewable energy comes from natural sources replenished faster than consumed.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Renewable_energy"}},
        })

    fetcher = WebKnowledgeFetcher(opener=fake_opener)
    learning_system = LearningSystem(web_fetcher=fetcher)
    memory_system = MemorySystem()
    citizen = make_citizen(citizen_id="CIT-0002", name="Mira", occupation="Engineer")

    item = learning_system.learn_from_internet(
        citizen=citizen,
        topic="Renewable energy",
        world_time=datetime(1, 1, 1, 14, 0),
        memory_system=memory_system,
    )

    assert item["topic"] == "Renewable energy"
    model = learning_system.get_model("CIT-0002")
    assert model.skills["engineering"] == 5.0
    assert len(model.knowledge) == 1
    assert any(m.event_type == "learning" for m in memory_system.get_recent_memories("CIT-0002", 5))
    # Stored permanently in long-term AI memory
    assert any("Renewable energy" in m.description for m in memory_system.store.get_long_term("CIT-0002", 5))


def test_learned_memory_survives_short_term_eviction_and_peer_sharing():
    def fake_opener(req, timeout=6.0):
        return _FakeResponse({
            "title": "Quantum computing",
            "extract": "Quantum computing uses quantum bits for computation.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_computing"}},
        })

    fetcher = WebKnowledgeFetcher(opener=fake_opener)
    learning = LearningSystem(web_fetcher=fetcher)
    memory = MemorySystem(store=MemoryStore(short_term_limit=3))
    social = SocialSystem()

    arin = make_citizen(citizen_id="CIT-0001", name="Arin", occupation="Researcher")
    mira = make_citizen(citizen_id="CIT-0002", name="Mira", occupation="Engineer")

    learning.learn_from_internet(
        citizen=arin,
        topic="Quantum computing",
        world_time=datetime(1, 1, 1, 10, 0),
        memory_system=memory,
    )

    # Flood Arin's short-term memory past short_term_limit=3
    for i in range(5):
        memory.record_activity_completed(arin, "work", "research_lab", 1.0, datetime(1, 1, 1, 11 + i, 0))

    # Learned knowledge remains permanently in long-term memory and is recalled
    recalled = memory.recall_relevant("CIT-0001", context_tags=["research_lab", "learning"], limit=5)
    assert any("Quantum computing" in m.description for m in recalled)

    # Peer-to-peer teaching during social conversation stores knowledge in Mira's memory
    convo = social.interact(
        arin,
        mira,
        location="plaza",
        world_time=datetime(1, 1, 1, 18, 0),
        memory_system=memory,
        learning_system=learning,
    )
    assert convo["shared_knowledge"] == "Quantum computing"
    assert any("Quantum computing" in m.description for m in memory.store.get_long_term("CIT-0002", 5))


def test_training_stores_learned_policy_in_ai_memory():
    registry = CitizenRegistry(maximum_population=10)
    registry.register(make_citizen("CIT-0001", "Arin", "Researcher"))
    needs_system = NeedsSystem()
    activity_system = ActivitySystem()
    learning_system = LearningSystem()
    memory_system = MemorySystem()

    learning_system.train_all(
        registry=registry,
        needs_system=needs_system,
        activity_system=activity_system,
        epochs=15,
        memory_system=memory_system,
        world_time=datetime(1, 1, 1, 12, 0),
    )

    long_term = memory_system.store.get_long_term("CIT-0001", 5)
    assert any("Behavior Policy" in m.description for m in long_term)
