import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import ChatEngine, LaptopAgent, MasterOrchestrator, is_safe_pc_path
from elysium.memory.memory_system import MemorySystem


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
    assert len(run["steps"]) >= 8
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
    assert any("NEXUS" in m.description for m in memories.get_recent_memories("CIT-0003", 5))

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
