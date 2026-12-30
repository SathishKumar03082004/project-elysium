import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

import pytest

from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import (
    ChatEngine,
    LaptopAgent,
    LearningSystem,
    MasterOrchestrator,
    WebKnowledgeFetcher,
    is_safe_pc_path,
)
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem


class _MockWebOpener:
    def __init__(self):
        self._last_bytes = b""

    def __call__(self, req, timeout=6.0):
        slug = unquote(req.full_url.rsplit("/", 1)[-1]).replace("_", " ")
        data = {
            "title": slug,
            "extract": f"{slug} is a foundational concept explained clearly in this mock summary.",
            "content_urls": {"desktop": {"page": f"https://en.wikipedia.org/wiki/{slug.replace(' ', '_')}"}},
        }
        self._last_bytes = json.dumps(data).encode("utf-8")
        return self

    def read(self):
        return self._last_bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _make_registry():
    reg = CitizenRegistry(maximum_population=10)
    for c in CitizenFactory.create_initial_population(count=10, world_time="Day 1"):
        reg.register(c)
    return reg


def test_is_safe_pc_path_allows_user_folders_and_blocks_system_secrets():
    assert is_safe_pc_path(Path("D:/my-projects/todo-app")) is True
    assert is_safe_pc_path(Path("C:/Users/example/Desktop/my_game")) is True
    assert is_safe_pc_path(Path("C:/Windows/System32")) is False
    assert is_safe_pc_path(Path("C:/Program Files/SomeApp")) is False
    assert is_safe_pc_path(Path("C:/Users/example/.ssh/id_rsa")) is False
    assert is_safe_pc_path(Path("D:/my-projects/.env")) is False


def test_master_orchestrator_builds_real_runnable_webapp_and_delegates(tmp_path):
    reg = _make_registry()
    memories = MemorySystem(enabled=True)
    chat = ChatEngine()
    laptop = LaptopAgent(log_path=tmp_path / "agent.json", dry_run=True)
    master = MasterOrchestrator(
        state_path=tmp_path / "master.json",
        projects_root=tmp_path / "projects",
    )

    run = master.build_project(
        prompt="Build a complete todo tracker web app",
        registry=reg,
        world_time=datetime(2, 1, 2, 19, 0, 0),
        memory_system=memories,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_pc=True,
    )

    assert run["status"] == "built"
    assert run["syntax_ok"] is True
    assert len(run["steps"]) == 10
    assert len(run["team_outputs"]) == 10
    out_dir = Path(run["target_dir"])
    for rel in (
        "README.md",
        "app/main.py",
        "app/service.py",
        "app/schema.sql",
        "web/index.html",
        "tests/test_app.py",
        "Dockerfile",
        "docs/requirements.md",
        "docs/architecture.md",
        "docs/security_review.md",
    ):
        assert (out_dir / rel).exists()

    # Delegated work landed inside individual specialist agents' chat histories and memories
    assert len(chat.get_history("CIT-0002")) == 2  # Mira
    assert len(chat.get_history("CIT-0009")) == 2  # Omar
    assert any("Elysium" in m.description for m in memories.get_recent_memories("CIT-0003", 5))

    # Generated pytest suite actually passes!
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(out_dir / "tests" / "test_app.py"), "-q"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_master_orchestrator_game_ai_plan_only_and_blocked_paths(tmp_path):
    reg = _make_registry()
    master = MasterOrchestrator(
        state_path=tmp_path / "master.json",
        projects_root=tmp_path / "projects",
    )

    # Game prompt includes Game Developer and generates playable Canvas Snake game
    game = master.build_project(
        prompt="Build a playable neon snake game",
        registry=reg,
        world_time=datetime(2, 1, 2, 19, 5, 0),
        allow_pc=True,
    )
    assert any(s["role"] == "Game Developer" for s in game["steps"])
    html = (Path(game["target_dir"]) / "web" / "index.html").read_text(encoding="utf-8")
    assert "<canvas" in html

    # AI prompt includes AI/ML Engineer and generates ml_pipeline.py
    ai_run = master.build_project(
        prompt="Build an AI study assistant chatbot",
        registry=reg,
        world_time=datetime(2, 1, 2, 19, 10, 0),
        allow_pc=True,
    )
    assert any(s["role"] == "AI/ML Engineer" for s in ai_run["steps"])
    assert (Path(ai_run["target_dir"]) / "app" / "ml_pipeline.py").exists()

    # allow_pc=False skips writing files
    plan = master.build_project(
        prompt="Build a simple calculator app",
        registry=reg,
        world_time=datetime(2, 1, 2, 19, 15, 0),
        output_dir=str(tmp_path / "should_not_exist"),
        allow_pc=False,
    )
    assert plan["status"] == "planned_only"
    assert plan["files_created"] == []
    assert not (tmp_path / "should_not_exist").exists()

    # Protected Windows path rejected
    with pytest.raises(PermissionError):
        master.build_project(
            prompt="Build app",
            registry=reg,
            world_time=datetime(2, 1, 2, 19, 20, 0),
            output_dir="C:\\Windows\\System32\\bad_app",
            allow_pc=True,
        )


def test_master_centralized_dispatch_routes_all_task_types(tmp_path):
    reg = _make_registry()
    activity = ActivitySystem()
    memories = MemorySystem(enabled=True)
    learning = LearningSystem(web_fetcher=WebKnowledgeFetcher(opener=_MockWebOpener()))
    chat = ChatEngine()
    laptop = LaptopAgent(log_path=tmp_path / "agent.json", dry_run=True)
    master = MasterOrchestrator(
        state_path=tmp_path / "master.json",
        projects_root=tmp_path / "projects",
    )
    now = datetime(2, 1, 3, 10, 0, 0)

    # 1. Team status -> handled directly by Elysium Master Controller
    status_res = master.dispatch_task(
        prompt="team status",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
    )
    assert status_res["mode"] == "team_status"
    assert status_res["controller_mode"] == "master_direct"
    assert status_res["delegated"] == []

    # 2. Greeting / help -> Master Controller direct
    hi_res = master.dispatch_task(
        prompt="hi",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
    )
    assert hi_res["mode"] == "greeting"
    assert hi_res["controller_mode"] == "master_direct"
    assert "Elysium" in hi_res["reply"]

    # 3. Focused QA dev task -> ALL 10 agents (Kiran leads)
    qa_res = master.dispatch_task(
        prompt="Write a QA test plan and pytest cases for user login",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_web=False,
    )
    assert qa_res["mode"] == "team_dev_sprint"
    assert qa_res["controller_mode"] == "all_agents"
    assert len(qa_res["delegated"]) == 10
    assert len(qa_res["team_outputs"]) == 10
    lead_qa = next(d for d in qa_res["delegated"] if d["is_lead"])
    assert lead_qa["name"] == "Kiran"
    assert lead_qa["role"] == "QA Tester"
    assert "def test_" in qa_res["reply"]

    # 4. Focused Backend DB/API dev task -> ALL 10 agents (Omar leads)
    db_res = master.dispatch_task(
        prompt="Design a PostgreSQL schema and REST API for invoices",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_web=False,
    )
    assert db_res["mode"] == "team_dev_sprint"
    assert db_res["controller_mode"] == "all_agents"
    assert len(db_res["delegated"]) == 10
    lead_db = next(d for d in db_res["delegated"] if d["is_lead"])
    assert lead_db["name"] == "Omar"
    assert "CREATE TABLE" in db_res["reply"]

    # 5. Low-risk PC task -> Master Controller direct (no workers)
    pc_res = master.dispatch_task(
        prompt="Check battery status",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_pc=True,
    )
    assert pc_res["mode"] == "laptop_task"
    assert pc_res["controller_mode"] == "master_direct"
    assert pc_res["agent_action"]["status"] == "executed"
    assert pc_res["delegated"] == []

    # 6. High-risk PC task -> Master Controller safety gate
    cmd_res = master.dispatch_task(
        prompt="run command Get-Date",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_pc=True,
    )
    assert cmd_res["mode"] == "laptop_task"
    assert cmd_res["controller_mode"] == "master_direct"
    assert cmd_res["agent_action"]["status"] == "needs_confirmation"

    # 7. Non-dev open-web research question -> Master Controller direct
    web_res = master.dispatch_task(
        prompt="What is quantum entanglement?",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_web=True,
    )
    assert web_res["mode"] == "master_direct"
    assert web_res["controller_mode"] == "master_direct"
    assert web_res["delegated"] == []
    assert web_res["learned_web"]["newly_learned"] is True

    # 8. Full project build -> ALL 10 agents build runnable project
    build_res = master.dispatch_task(
        prompt="Build a complete notes app",
        registry=reg,
        world_time=now,
        activity_system=activity,
        memory_system=memories,
        learning_system=learning,
        chat_engine=chat,
        laptop_agent=laptop,
        allow_pc=True,
    )
    assert build_res["mode"] == "project_build"
    assert build_res["controller_mode"] == "all_agents"
    assert len(build_res["master_run"]["steps"]) == 10
    assert build_res["master_run"]["status"] == "built"
