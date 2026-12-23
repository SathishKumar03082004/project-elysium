from datetime import datetime

import pytest

from elysium.agents.citizen_factory import CitizenFactory
from elysium.intelligence import ChatEngine, LearningSystem
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.social import SocialSystem


class _SpyChatLLM:
    def __init__(self, response=None, raise_error=False):
        self.is_configured = True
        self.response = response
        self.raise_error = raise_error
        self.last_payload = None

    def chat_with_citizen(self, payload):
        self.last_payload = payload
        if self.raise_error:
            raise RuntimeError("API failure")
        return self.response


def test_heuristic_chat_handles_greeting_knowledge_ppo_friends_and_actions():
    citizens = CitizenFactory.create_initial_population(count=2, world_time="Day 1")
    arin, mira = citizens[0], citizens[1]
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    social = SocialSystem(enabled=True)
    learning = LearningSystem()
    chat = ChatEngine()
    now = datetime(1, 1, 1, 10, 0, 0)

    # Seed relationship & learned topic
    rel = social.get_relationship(arin.citizen_id, mira.citizen_id)
    rel.affinity = 55.0
    rel.interactions = 3
    rel.last_topic = "solar robotics"
    social.register_names({arin.citizen_id: arin.name, mira.citizen_id: mira.name})

    model = learning.get_model(mira.citizen_id)
    model.add_knowledge({
        "topic": "Control theory",
        "summary": "Feedback loops stabilize dynamical engineering systems.",
        "source": "wikipedia",
        "domain": "Engineering",
        "skill": "engineering",
        "in_domain": True,
    })
    assert model.ppo is not None
    model.ppo.updates = 24
    model.ppo.last_entropy = 0.91

    # 1. Greeting reduces social need and boosts happiness
    social_before = arin.needs.social
    happiness_before = arin.needs.happiness
    r_hi = chat.talk(arin, "Hello Arin!", now, activities, memories, social, learning, allow_llm=False)
    assert r_hi["source"] == "heuristic"
    assert arin.name in r_hi["reply"]
    assert arin.needs.social <= social_before
    assert arin.needs.happiness >= happiness_before
    assert any("Hello Arin!" in m.description for m in memories.get_recent_memories(arin.citizen_id, limit=5))

    # 2. Specific learned topic recall
    r_topic = chat.talk(mira, "What do you know about Control theory?", now, activities, memories, social, learning, allow_llm=False)
    assert "Control theory" in r_topic["reply"]
    assert "Feedback loops" in r_topic["reply"]

    # 3. PPO policy question
    r_ppo = chat.talk(mira, "Tell me about your PPO policy.", now, activities, memories, social, learning, allow_llm=False)
    assert "24 updates" in r_ppo["reply"]
    assert "0.91" in r_ppo["reply"]

    # 4. Friend inquiry
    r_friend = chat.talk(arin, "Who is your closest friend?", now, activities, memories, social, learning, allow_llm=False)
    assert "Mira" in r_friend["reply"]
    assert "solar robotics" in r_friend["reply"]

    # 5. Action request actually changes citizen activity and location
    arin.needs.hunger = 60.0
    r_eat = chat.talk(arin, "Go eat at the dining hall.", now, activities, memories, social, learning, allow_llm=False)
    assert r_eat["action_taken"] is not None
    assert r_eat["action_taken"]["activity"] == "eat"
    assert r_eat["action_taken"]["location"] == "dining_hall"
    assert arin.current_activity == "eat"
    assert arin.location == "dining_hall"


def test_chat_engine_llm_mode_fallback_persistence_and_deceased_guard(tmp_path):
    citizen = CitizenFactory.create_initial_population(count=1, world_time="Day 1")[0]
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    now = datetime(1, 1, 1, 15, 0, 0)

    # Valid LLM reply with action_intent
    spy = _SpyChatLLM(
        response={
            "reply": "Happy to stretch my legs at the plaza!",
            "mood": "excited",
            "action_intent": "walk",
            "location_intent": "plaza",
            "thought": "Heading to the plaza after a nice chat.",
        }
    )
    chat = ChatEngine(llm_client=spy)
    res = chat.talk(citizen, "Want to walk to the plaza?", now, activities, memories, allow_llm=True, sender_name="Alex")
    assert res["source"] == "llm"
    assert res["mood"] == "excited"
    assert res["action_taken"]["activity"] == "walk"
    assert res["action_taken"]["location"] == "plaza"
    assert spy.last_payload["visitor_name"] == "Alex"
    assert spy.last_payload["citizen"]["name"] == citizen.name

    # Fallback cleanly when LLM returns None/invalid
    chat.llm_client = _SpyChatLLM(response={"reply": ""})
    fb = chat.talk(citizen, "Thank you, great job!", now, activities, memories, allow_llm=True)
    assert fb["source"] == "heuristic"
    assert fb["mood"] == "grateful"

    # Persist and reload multi-turn history
    chat_path = tmp_path / "conversations.json"
    chat.save(chat_path)
    reloaded = ChatEngine.load(chat_path)
    hist = reloaded.get_history(citizen.citizen_id)
    assert len(hist) == 4
    assert hist[0]["role"] == "user"
    assert hist[1]["role"] == "assistant"
    assert len(reloaded.get_recent_exchanges()) == 2

    # Empty message and deceased citizen rejected
    with pytest.raises(ValueError):
        reloaded.talk(citizen, "   ", now, activities)

    citizen.status = "deceased"
    with pytest.raises(ValueError):
        reloaded.talk(citizen, "Hello?", now, activities)
