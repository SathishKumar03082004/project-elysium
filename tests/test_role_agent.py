from datetime import datetime

from elysium.agents.citizen_factory import CitizenFactory
from elysium.intelligence import (
    ROLE_PLAYBOOKS,
    ChatEngine,
    generate_role_deliverable,
    get_role_profile,
    is_role_dev_task,
)
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem


def test_every_tech_role_has_playbook_and_produces_deliverable():
    citizens = CitizenFactory.create_initial_population(count=10, world_time="Day 1")
    for citizen in citizens:
        assert citizen.occupation in ROLE_PLAYBOOKS
        profile = get_role_profile(citizen.occupation)
        assert profile["deliverables"]
        assert profile["quick_prompts"]
        assert profile["handoff_id"].startswith("CIT-")
        assert profile["handoff_name"]

        prompt = profile["quick_prompts"][0]["message"]
        assert is_role_dev_task(prompt, citizen.occupation) is True

        out = generate_role_deliverable(citizen, prompt)
        assert out["reply"]
        assert out["role_deliverable"]["role"] == citizen.occupation
        assert out["role_deliverable"]["handoff_id"] == profile["handoff_id"]
        assert "Next Team Handoff" in out["reply"]


def test_backend_engineer_and_developer_play_their_roles_in_chat():
    citizens = CitizenFactory.create_initial_population(count=10, world_time="Day 1")
    mira = next(c for c in citizens if c.occupation == "Software Developer")
    omar = next(c for c in citizens if c.occupation == "Backend Engineer")
    kiran = next(c for c in citizens if c.occupation == "QA Tester")
    dev = next(c for c in citizens if c.occupation == "Game Developer")

    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    chat = ChatEngine()
    now = datetime(2, 1, 2, 14, 0, 0)

    # Role-specific greeting
    hi_omar = chat.talk(omar, "Hi!", now, activities, memories, allow_llm=False, allow_web=False)
    assert "Backend Engineer" in hi_omar["reply"]
    assert "API" in hi_omar["reply"] or "SQL" in hi_omar["reply"]

    # Backend Engineer builds SQL schema + REST API + FastAPI starter
    be = chat.talk(
        omar,
        "Build a backend REST API and PostgreSQL schema for a todo app",
        now,
        activities,
        memories,
        allow_llm=False,
        allow_web=False,
    )
    assert be["source"] == "role-agent"
    assert "CREATE TABLE" in be["reply"]
    assert "APIRouter" in be["reply"]
    assert "/api/todos" in be["reply"]
    assert be["role_deliverable"]["deliverable_type"] == "Backend API & SQL Schema"
    assert chat.get_active_context(omar.citizen_id)["feature"] == "Todo"
    assert any("Backend Engineer deliverable" in m.description for m in memories.get_recent_memories(omar.citizen_id, 5))

    # Software Developer writes working modular Python service
    sw = chat.talk(
        mira,
        "Build a Python task manager module",
        now,
        activities,
        memories,
        allow_llm=False,
        allow_web=False,
    )
    assert sw["source"] == "role-agent"
    assert "class TaskManagerService" in sw["reply"]
    assert sw["role_deliverable"]["handoff_name"] == "Kiran"

    # QA Tester produces pytest cases
    qa = chat.talk(
        kiran,
        "Write a QA test plan and pytest cases for user login",
        now,
        activities,
        memories,
        allow_llm=False,
        allow_web=False,
    )
    assert "def test_" in qa["reply"]
    assert "pytest" in qa["reply"]

    # Game Developer designs gameplay loop & JS physics snippet
    gd = chat.talk(
        dev,
        "Build a 2D platformer game loop with jumping",
        now,
        activities,
        memories,
        allow_llm=False,
        allow_web=False,
    )
    assert "GRAVITY" in gd["reply"]
    assert "function update" in gd["reply"]

    # Non-dev web questions still bypass role_agent cleanly
    assert is_role_dev_task("What is quantum entanglement?", "Software Developer") is False
    assert is_role_dev_task("Check battery status", "Backend Engineer") is False
