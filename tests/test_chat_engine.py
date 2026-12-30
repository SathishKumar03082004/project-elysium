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


class _MockWebOpener:
    def __init__(self, handler):
        self.handler = handler
        self._last_bytes = b""

    def __call__(self, req, timeout=6.0):
        import json

        data = self.handler(req.full_url)
        self._last_bytes = json.dumps(data).encode("utf-8")
        return self

    def read(self):
        return self._last_bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_chat_engine_learns_from_internet_and_answers_questions():
    from urllib.parse import unquote

    from elysium.intelligence import WebKnowledgeFetcher

    calls = []

    def _mock_route(url):
        calls.append(url)
        low_url = url.lower()
        if "summary/full_stack" in low_url:
            return {"type": "disambiguation", "title": "Full stack", "extract": "May refer to..."}
        if "list=search" in low_url and "full" in low_url:
            return {"query": {"search": [{"title": "Full-stack developer"}]}}
        if "summary/full-stack_developer" in low_url:
            return {
                "title": "Full-stack developer",
                "extract": "A full-stack developer works on both front-end and back-end software.",
                "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Full-stack_developer"}},
            }
        if "summary/quantum_entanglement" in low_url:
            return {
                "title": "Quantum entanglement",
                "extract": "Quantum entanglement is the phenomenon where interacting particles share correlated quantum states.",
                "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_entanglement"}},
            }
        if "summary/" in url:
            slug = unquote(url.rsplit("/", 1)[-1]).replace("_", " ")
            return {"title": slug, "extract": ""}
        return {"query": {"search": []}, "AbstractText": ""}

    fetcher = WebKnowledgeFetcher(opener=_MockWebOpener(_mock_route))

    # 1. Disambiguation page triggers Wikipedia search fallback cleanly
    disambig_res = fetcher.fetch_topic("Full stack")
    assert disambig_res["title"] == "Full-stack developer"
    assert "front-end and back-end" in disambig_res["summary"]

    # 2. ChatEngine extracts topic from question, searches web, saves to memory, answers user
    citizen = CitizenFactory.create_initial_population(count=1, world_time="Day 1")[0]
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    learning = LearningSystem(web_fetcher=fetcher)
    chat = ChatEngine()
    now = datetime(1, 1, 1, 12, 0, 0)

    # Self-referential questions do NOT trigger web search
    before_calls = len(calls)
    chat.talk(citizen, "What have you learned in your domain?", now, activities, memories, learning_system=learning, allow_llm=False)
    chat.talk(citizen, "Tell me about your PPO policy.", now, activities, memories, learning_system=learning, allow_llm=False)
    assert len(calls) == before_calls

    # Unknown topic question triggers live web learning & stores in memory
    first = chat.talk(
        citizen,
        "What is quantum entanglement?",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=True,
    )
    assert first["learned_web"] is not None
    assert first["learned_web"]["newly_learned"] is True
    assert first["learned_web"]["topic"] == "Quantum entanglement"
    assert "correlated quantum states" in first["reply"]
    assert first["learned_web"]["url"].startswith("https://en.wikipedia.org/wiki/Quantum_entanglement")
    assert any("Quantum entanglement" in m.description for m in memories.store.get_long_term(citizen.citizen_id))

    # Asking a second time answers from memory without fetching again
    calls_after_first = len(calls)
    second = chat.talk(
        citizen,
        "Explain quantum entanglement please?",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=True,
    )
    assert len(calls) == calls_after_first
    assert second["learned_web"]["newly_learned"] is False
    assert "already know about Quantum entanglement" in second["reply"]

    # allow_web=False disables internet lookups
    calls_before_disabled = len(calls)
    third = chat.talk(
        citizen,
        "What is missing mystery topic xyz?",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=False,
    )
    assert len(calls) == calls_before_disabled
    assert third["learned_web"] is None

    # Failed web lookup replies honestly without crashing
    fourth = chat.talk(
        citizen,
        "Learn about nonexistent_xyzz_topic_12345",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=True,
    )
    assert fourth["learned_web"] is None
    assert "couldn't find" in fourth["reply"].lower()


def test_structured_ai_explanation_boilerplate_filter_and_followups():
    from elysium.intelligence.web_learner import _is_meaningful_sentence

    assert _is_meaningful_sentence("Featured and Latest Images/Article, Latest News.") is False
    assert _is_meaningful_sentence("Accept all cookies and read our privacy policy for more details.") is False
    assert (
        _is_meaningful_sentence(
            "CRISPR allows scientists to edit specific sequences of DNA inside living cells with remarkable precision."
        )
        is True
    )

    citizen = CitizenFactory.create_initial_population(count=2, world_time="Day 1")[1]  # Mira (Engineer)
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    learning = LearningSystem()
    model = learning.get_model(citizen.citizen_id)
    model.add_knowledge({
        "topic": "CRISPR gene editing",
        "summary": "CRISPR is a molecular tool that lets researchers cut and edit DNA at exact locations.",
        "full_content": (
            "CRISPR is a molecular tool that lets researchers cut and edit DNA at exact locations. "
            "It relies on a guide RNA molecule paired with the Cas9 enzyme to locate target genes accurately. "
            "Scientists use it to study genetic diseases, improve crops, and develop targeted medical therapies. "
            "Ongoing research focuses on lowering off-target edits and ensuring safe clinical delivery."
        ),
        "key_points": [
            "It relies on a guide RNA molecule paired with the Cas9 enzyme to locate target genes accurately.",
            "Scientists use it to study genetic diseases, improve crops, and develop targeted medical therapies.",
            "Ongoing research focuses on lowering off-target edits and ensuring safe clinical delivery.",
        ],
        "source": "wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/CRISPR_gene_editing",
        "sources": [{"title": "CRISPR", "url": "https://en.wikipedia.org/wiki/CRISPR_gene_editing", "domain": "wikipedia.org"}],
        "domain": "Medicine & Healthcare",
        "skill": "engineering",
        "in_domain": False,
    })

    chat = ChatEngine()
    now = datetime(1, 1, 1, 13, 0, 0)

    # Full structured explanation (not chopped at 320 chars!)
    main_res = chat.talk(
        citizen,
        "What is CRISPR gene editing?",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=True,
    )
    assert len(main_res["reply"]) > 400
    assert "**Overview**" in main_res["reply"]
    assert "**Key Takeaways**" in main_res["reply"]
    assert "- " in main_res["reply"]
    assert "**My Take (Software Developer)**" in main_res["reply"]

    # Interactive follow-ups build on the previous topic without needing a new web search
    simpler = chat.talk(citizen, "Explain it simpler", now, activities, memories, learning_system=learning, allow_llm=False)
    assert "simple version" in simpler["reply"].lower()
    assert "CRISPR gene editing" in simpler["reply"]

    deeper = chat.talk(citizen, "Tell me more", now, activities, memories, learning_system=learning, allow_llm=False)
    assert "Diving Deeper" in deeper["reply"]
    assert "Cas9 enzyme" in deeper["reply"]

    bullets = chat.talk(citizen, "Give me the key points", now, activities, memories, learning_system=learning, allow_llm=False)
    assert "Quick Takeaways" in bullets["reply"]
    assert "- " in bullets["reply"]

    example = chat.talk(citizen, "Why does it matter? Give an example", now, activities, memories, learning_system=learning, allow_llm=False)
    assert "Applies" in example["reply"]

