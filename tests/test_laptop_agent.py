from datetime import datetime

import pytest

from elysium.agents.citizen_factory import CitizenFactory
from elysium.intelligence import ChatEngine, LaptopAgent
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem


def test_laptop_agent_low_risk_tools_and_safety_guards(tmp_path):
    agent = LaptopAgent(
        log_path=tmp_path / "agent_actions.json",
        dry_run=True,
        allowed_roots=[tmp_path],
    )
    # Override desktop alias inside test using allowed path explicitly via write_note/create_folder
    agent._resolve_folder_alias = lambda _label: tmp_path

    # Disabled toggle refuses cleanly
    off_res = agent.handle_message("Open Calculator", "Arin", allow_agent=False)
    assert off_res is not None
    assert off_res["status"] == "blocked"

    # Allowlisted app launch (dry-run)
    app_res = agent.handle_message("Open Calculator", "Arin", allow_agent=True)
    assert app_res["status"] == "executed"
    assert app_res["tool"] == "open_app"
    assert "Calculator" in app_res["summary"]

    # Website & YouTube search (dry-run)
    yt_res = agent.handle_message("Search YouTube for lo-fi coding music", "Mira", allow_agent=True)
    assert yt_res["status"] == "executed"
    assert yt_res["tool"] == "open_url"
    assert "youtube.com/results" in yt_res["output"]

    # System status & screenshot (dry-run)
    sys_res = agent.handle_message("Check battery and laptop status", "Arin", allow_agent=True)
    assert sys_res["status"] == "executed"
    assert sys_res["tool"] == "system_info"

    shot_res = agent.handle_message("Take a screenshot", "Arin", allow_agent=True)
    assert shot_res["status"] == "executed"
    assert shot_res["tool"] == "screenshot"

    # Real file operations scoped to allowed_roots
    mkdir_res = agent.handle_message("Create folder Notes on desktop", "Mira", allow_agent=True)
    assert mkdir_res["status"] == "executed"
    assert (tmp_path / "Notes").is_dir()

    note_res = agent.handle_message("Create note todo.txt on desktop saying buy milk and eggs", "Mira", allow_agent=True)
    assert note_res["status"] == "executed"
    assert (tmp_path / "todo.txt").read_text(encoding="utf-8") == "buy milk and eggs"

    list_res = agent.handle_message("List files on desktop", "Mira", allow_agent=True)
    assert list_res["status"] == "executed"
    assert "todo.txt" in list_res["output"]

    read_res = agent.handle_message(f"Read file {tmp_path / 'todo.txt'}", "Mira", allow_agent=True)
    assert read_res["status"] == "executed"
    assert "buy milk and eggs" in read_res["output"]

    # Sensitive .env and outside-root paths are strictly rejected
    env_file = tmp_path / ".env"
    env_file.write_text("SECRET=123", encoding="utf-8")
    env_res = agent.handle_message(f"Read file {env_file}", "Arin", allow_agent=True)
    assert env_res["status"] == "failed"

    outside_res = agent.handle_message("Read file C:\\Windows\\win.ini", "Arin", allow_agent=True)
    assert outside_res["status"] == "failed"


def test_laptop_agent_confirmation_gate_and_hard_blocks(tmp_path):
    agent = LaptopAgent(log_path=tmp_path / "agent_actions.json", dry_run=True)

    # Catastrophic commands hard-blocked even before confirmation
    for bad in (
        "run command format C:",
        "run command diskpart",
        "run command Remove-Item C:\\Windows\\System32",
        "run command type .env",
        "shut down my laptop",
    ):
        res = agent.handle_message(bad, "Arin", allow_agent=True)
        assert res is not None
        assert res["status"] == "blocked"

    # Arbitrary PowerShell command requires explicit confirmation
    pending = agent.handle_message("run command Get-Date", "Arin", allow_agent=True)
    assert pending["status"] == "needs_confirmation"
    assert pending["requires_confirmation"] is True
    assert len(agent.get_pending()) == 1

    # Approve and run
    approved = agent.execute_pending(pending["action_id"], approved=True)
    assert approved["status"] == "executed"
    assert len(agent.get_pending()) == 0

    # Lock screen queued and cancelled
    lock_pending = agent.handle_message("lock my screen", "Mira", allow_agent=True)
    assert lock_pending["status"] == "needs_confirmation"
    cancelled = agent.execute_pending(lock_pending["action_id"], approved=False)
    assert cancelled["status"] == "cancelled"

    with pytest.raises(KeyError):
        agent.execute_pending("ACT-9999", approved=True)


def test_chat_engine_integrates_laptop_agent_and_ignores_normal_questions(tmp_path):
    citizen = CitizenFactory.create_initial_population(count=1, world_time="Day 1")[0]
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    agent = LaptopAgent(log_path=tmp_path / "agent_actions.json", dry_run=True)
    chat = ChatEngine()
    now = datetime(1, 1, 1, 15, 0, 0)

    # Normal greeting is NOT treated as a laptop command
    hi = chat.talk(citizen, "Hello Arin!", now, activities, memories, laptop_agent=agent, allow_agent=True, allow_llm=False)
    assert hi.get("agent_action") is None

    # Laptop command executes and records task memory
    task = chat.talk(
        citizen,
        "Check battery and laptop status",
        now,
        activities,
        memories,
        laptop_agent=agent,
        allow_agent=True,
        allow_llm=False,
    )
    assert task["source"] == "agent"
    assert task["agent_action"]["status"] == "executed"
    assert any("Laptop Agent" in m.description for m in memories.get_recent_memories(citizen.citizen_id, limit=5))
