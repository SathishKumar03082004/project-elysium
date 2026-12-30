import io
import json
import urllib.error
from datetime import datetime
from pathlib import Path

from elysium.agents.citizen_factory import CitizenFactory
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.intelligence import (
    ChatEngine,
    LLMClient,
    LaptopAgent,
    MasterOrchestrator,
    NexusMemoryStore,
)
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem


class _FakeHTTPResp:
    def __init__(self, payload: dict):
        self._bytes = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _make_registry():
    reg = CitizenRegistry(maximum_population=10)
    for c in CitizenFactory.create_initial_population(count=10, world_time="Day 1"):
        reg.register(c)
    return reg


def test_nexus_memory_store_extract_recall_persist(tmp_path):
    path = tmp_path / "nexus_memory.json"
    store = NexusMemoryStore(path=path)

    saved = store.extract_and_save("Remember that I prefer Python and FastAPI for APIs", session_id="CHAT-0001")
    assert len(saved) == 1
    assert saved[0]["category"] == "fact"
    store.add("User's name is Sathi", category="preference", importance=9, session_id="CHAT-0001")
    store.add("Always include pytest tests", category="instruction", importance=8, session_id="CHAT-0001")
    # Duplicate ignored/updated cleanly
    store.add("User's name is Sathi", category="preference", importance=9, session_id="CHAT-0001")
    assert len(store.list_all()) == 3

    recalled = store.recall("FastAPI backend", limit=2)
    assert any("FastAPI" in m["content"] for m in recalled)

    # Reload from disk
    reloaded = NexusMemoryStore(path=path)
    assert len(reloaded.list_all()) == 3
    mid = recalled[0]["memory_id"]
    assert reloaded.delete(mid) is True
    assert len(reloaded.list_all()) == 2
    assert reloaded.clear() == 2
    assert reloaded.list_all() == []


def test_llm_client_multi_provider_fallback_masking_and_json(tmp_path):
    calls = []

    def fake_opener(req, timeout=18.0):
        body = json.loads(req.data.decode("utf-8"))
        calls.append((req.full_url, body))
        if "api.openai.com" in req.full_url:
            raise urllib.error.HTTPError(
                req.full_url, 429, "Quota Exceeded", {},
                io.BytesIO(b'{"error": {"message": "insufficient_quota"}}'),
            )
        content = body["messages"][-1]["content"]
        if "json" in body["messages"][0]["content"].lower():
            reply_text = json.dumps({"Requirements Analyst": "Custom PRD", "QA Tester": "Custom QA"})
        else:
            reply_text = f"Gemini answered: {content}"
        return _FakeHTTPResp({"choices": [{"message": {"content": reply_text}}]})

    cfg_path = tmp_path / "llm_config.json"
    llm = LLMClient(
        provider="auto",
        config_path=cfg_path,
        extra_providers={
            "openai": {"api_key": "sk-secret-openai-1234", "model": "gpt-4o-mini", "base_url": "https://api.openai.com/v1"},
            "gemini": {"api_key": "AIza-secret-gemini-9876", "model": "gemini-2.0-flash", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
        },
        opener=fake_opener,
    )
    # Try OpenAI first explicitly -> fails 429 -> falls back if auto, so test auto order by putting gemini after openai
    llm.save_config(provider="openai")
    assert llm.generate_text([{"role": "user", "content": "hi"}]) is None
    assert llm.get_status()["state"] == "no_credits"

    # Switch to auto -> Gemini succeeds!
    llm.save_config(provider="auto")
    ping = llm.test_connection()
    assert ping["ok"] is True
    assert ping["active_provider"] == "gemini"
    assert ping["state"] == "live"

    # Raw secrets must never leak from get_status()
    status_str = json.dumps(ping, ensure_ascii=False)
    assert "sk-secret-openai-1234" not in status_str
    assert "AIza-secret-gemini-9876" not in status_str
    assert "AIza••••9876" in status_str

    # JSON parsing works even with custom prompt
    parsed, meta = llm.generate_json([
        {"role": "system", "content": "Return JSON"},
        {"role": "user", "content": "sprint"},
    ])
    assert parsed["QA Tester"] == "Custom QA"
    assert meta["provider"] == "gemini"


def test_master_multi_chat_sessions_context_memory_and_live_llm(tmp_path):
    captured_requests = []

    def fake_opener(req, timeout=18.0):
        body = json.loads(req.data.decode("utf-8"))
        captured_requests.append(body["messages"])
        sys_txt = body["messages"][0]["content"]
        if "exact role name" in sys_txt:
            all_roles = {role: f"Custom LLM output for {role}" for role in MasterOrchestrator.ALL_TEAM_ROLES}
            return _FakeHTTPResp({"choices": [{"message": {"content": json.dumps(all_roles)}}]})
        return _FakeHTTPResp({"choices": [{"message": {"content": f"LLM Reply (#{len(captured_requests)})"}}]})

    # Migrate legacy state file automatically into CHAT-0001
    state_path = tmp_path / "master_runs.json"
    state_path.write_text(json.dumps({
        "counter": 2,
        "runs": [],
        "history": [
            {"role": "user", "sender": "You", "text": "old msg", "timestamp": "2026-01-01T00:00:00"},
        ],
    }), encoding="utf-8")

    llm = LLMClient(
        provider="gemini",
        extra_providers={
            "gemini": {"api_key": "AIza-mock-123456", "model": "gemini-2.0-flash", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
        },
        opener=fake_opener,
    )
    mem = NexusMemoryStore(path=tmp_path / "nexus_memory.json")
    master = MasterOrchestrator(state_path=state_path, projects_root=tmp_path / "projects", nexus_memory=mem)
    reg = _make_registry()
    act = ActivitySystem()
    memsys = MemorySystem(enabled=True)
    chat = ChatEngine()
    laptop = LaptopAgent(log_path=tmp_path / "agent.json", dry_run=True)
    now = datetime(2, 1, 5, 10, 0, 0)

    # Legacy migrated cleanly
    assert len(master.get_sessions_summary()) == 1
    assert master.history[0]["text"] == "old msg"

    # Start a brand new chat session
    sess_a = master.create_session("New Chat")
    assert sess_a["title"] == "New Chat"

    # Turn 1 saves preference memory & auto-titles session A
    r1 = master.dispatch_task(
        prompt="Remember that I prefer Python and FastAPI",
        registry=reg,
        world_time=now,
        activity_system=act,
        memory_system=memsys,
        chat_engine=chat,
        laptop_agent=laptop,
        llm_client=llm,
        allow_web=False,
    )
    assert r1["llm_meta"]["mode"] == "live"
    assert len(r1["memories_saved"]) == 1
    assert master.get_session(sess_a["session_id"])["title"] != "New Chat"

    # Turn 2 in session A sees Turn 1 in chat context AND recalled memory in system prompt
    r2 = master.dispatch_task(
        prompt="Can you explain my preference?",
        registry=reg,
        world_time=now,
        activity_system=act,
        memory_system=memsys,
        chat_engine=chat,
        laptop_agent=laptop,
        llm_client=llm,
        allow_web=False,
    )
    assert r2["llm_meta"]["mode"] == "live"
    turn2_msgs = captured_requests[-1]
    assert "FastAPI" in turn2_msgs[0]["content"]
    assert any("Remember that I prefer Python" in m["content"] for m in turn2_msgs[1:-1])

    # Create a separate session B -> does NOT leak session A's chat messages, DOES keep long-term memory!
    sess_b = master.create_session("New Chat")
    r3 = master.dispatch_task(
        prompt="Write a QA test plan for payments",
        registry=reg,
        world_time=now,
        activity_system=act,
        memory_system=memsys,
        chat_engine=chat,
        laptop_agent=laptop,
        llm_client=llm,
        allow_web=False,
    )
    assert r3["mode"] == "team_dev_sprint"
    assert r3["llm_meta"]["mode"] == "live"
    assert len(r3["team_outputs"]) == 10
    assert "Custom LLM output for QA Tester" in r3["reply"]
    sprint_msgs = captured_requests[-1]
    assert "FastAPI" in sprint_msgs[0]["content"]
    assert not any("explain my preference" in m["content"] for m in sprint_msgs[1:-1])

    # Rename & delete sessions cleanly
    master.rename_session(sess_b["session_id"], "Payments Sprint")
    assert master.get_session(sess_b["session_id"])["title"] == "Payments Sprint"
    master.delete_session(sess_b["session_id"])
    assert len(master.get_sessions_summary()) == 2


def test_project_workspace_crud_and_security(tmp_path):
    import pytest
    from elysium.intelligence import ProjectWorkspaceManager

    mgr = ProjectWorkspaceManager(
        registry_path=tmp_path / "projects_registry.json",
        projects_root=tmp_path / "projects",
        auto_discover=False,
    )
    proj = mgr.create_project(
        name="Focus Timer",
        description="Pomodoro timer app",
        instructions="Keep UI calm",
        tech_stack="HTML/JS + Python",
    )
    pid = proj["project_id"]
    assert proj["file_count"] == 0

    saved = mgr.write_file(pid, "web/index.html", "<!doctype html><html><body>Timer</body></html>")
    assert saved["syntax_ok"] is True
    bad_py = mgr.write_file(pid, "app/broken.py", "def oops(:\n")
    assert bad_py["syntax_ok"] is False

    read = mgr.read_file(pid, "web/index.html")
    assert "Timer" in read["content"]

    with pytest.raises(ValueError):
        mgr.read_file(pid, "../outside.txt")
    with pytest.raises(PermissionError):
        mgr.write_file(pid, ".env", "SECRET=1")

    updated = mgr.update_project(pid, instructions="Use dark warm tones")
    assert updated["instructions"] == "Use dark warm tones"
    assert mgr.delete_project(pid, delete_files=False) is True
    assert mgr.list_projects() == []


def test_agentic_edit_self_repair_memory_and_followups(tmp_path):
    from elysium.intelligence import ProjectWorkspaceManager

    def fake_opener(req, timeout=35.0):
        body = json.loads(req.data.decode("utf-8"))
        sys_txt = body["messages"][0]["content"]
        if "Extract up to 2 durable" in sys_txt:
            return _FakeHTTPResp({"choices": [{"message": {"content": json.dumps({
                "memories": [{"content": "Deploys apps on Render with Postgres", "category": "fact", "importance": 8}]
            })}}]})
        if "ITERATIVELY EDIT" in sys_txt:
            return _FakeHTTPResp({"choices": [{"message": {"content": json.dumps({
                "summary": "Added dark mode toggle and search filter to web/index.html.",
                "files": {"web/index.html": "<!doctype html><html><body><button id='dark'>Dark</button><input id='search' /></body></html>"},
                "agent_notes": {"Frontend Developer": "Added dark mode toggle & search input."},
                "suggested_next": ["Add CSV export", "Add keyboard shortcuts"],
            })}}]})
        if "Fix the Python syntax error" in sys_txt:
            return _FakeHTTPResp({"choices": [{"message": {"content": json.dumps({
                "files": {"app/calc.py": "def add(a, b):\n    return a + b\n"}
            })}}]})
        if "NEXT:" in sys_txt:
            return _FakeHTTPResp({"choices": [{"message": {"content": "FastAPI is great for async APIs.\nNEXT: Compare Flask | Add auth example | Show Dockerfile"}}]})
        return _FakeHTTPResp({"choices": [{"message": {"content": '{"intent": "edit_project"}'}}]})

    llm = LLMClient(
        provider="gemini",
        extra_providers={
            "gemini": {"api_key": "AIza-mock-1234", "model": "gemini-3.5-flash-lite", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
        },
        opener=fake_opener,
    )
    mem = NexusMemoryStore(path=tmp_path / "mem.json")
    extracted = mem.extract_with_llm("We always deploy our backend apps on Render with Postgres", llm_client=llm)
    assert len(extracted) == 1
    assert "Render" in extracted[0]["content"]

    pm = ProjectWorkspaceManager(registry_path=tmp_path / "prjs.json", projects_root=tmp_path / "projects", auto_discover=False)
    proj = pm.create_project("Notes Studio", description="Notes app")
    pm.write_file(proj["project_id"], "web/index.html", "<!doctype html><html><body>Old</body></html>")

    master = MasterOrchestrator(
        state_path=tmp_path / "master.json",
        projects_root=tmp_path / "projects",
        nexus_memory=mem,
        project_manager=pm,
    )
    reg = _make_registry()
    now = datetime(2, 1, 6, 12, 0, 0)

    # 1. Iterative multi-file edit reads old files & writes surgical update
    edit_res = master.dispatch_task(
        prompt="Add a dark mode toggle and search bar",
        registry=reg,
        world_time=now,
        activity_system=ActivitySystem(),
        memory_system=MemorySystem(enabled=True),
        chat_engine=ChatEngine(),
        laptop_agent=LaptopAgent(log_path=tmp_path / "agent.json", dry_run=True),
        llm_client=llm,
        allow_pc=True,
        allow_web=False,
        project_id=proj["project_id"],
    )
    assert edit_res["mode"] == "edit_project"
    assert len(edit_res["delegated"]) == 10
    assert edit_res["suggested_next"] == ["Add CSV export", "Add keyboard shortcuts"]
    assert "id='dark'" in pm.read_file(proj["project_id"], "web/index.html")["content"]

    # 2. Self-healing repair catches broken Python & fixes it automatically
    broken_dir = tmp_path / "broken_app"
    (broken_dir / "app").mkdir(parents=True)
    (broken_dir / "tests").mkdir(parents=True)
    (broken_dir / "app" / "calc.py").write_text("def add(a, b)\n    return a + b\n", encoding="utf-8")
    (broken_dir / "tests" / "test_calc.py").write_text(
        "import sys; from pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1]))\nfrom app.calc import add\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )
    verify = master._verify_and_repair_project(broken_dir, llm_client=llm, allow_llm=True)
    assert verify["syntax_ok"] is True
    assert verify["tests_ok"] is True
    assert verify["repaired"] is True

    # 3. Direct chat extracts clickable follow-up chips from NEXT: line
    direct_res = master.dispatch_task(
        prompt="Compare FastAPI?",
        registry=reg,
        world_time=now,
        activity_system=ActivitySystem(),
        chat_engine=ChatEngine(),
        laptop_agent=LaptopAgent(log_path=tmp_path / "agent.json", dry_run=True),
        llm_client=llm,
        allow_web=False,
    )
    assert direct_res["suggested_next"] == ["Compare Flask", "Add auth example", "Show Dockerfile"]
    assert "NEXT:" not in direct_res["reply"]


def test_extract_json_preserves_inner_markdown_code_fences():
    from elysium.intelligence.llm_client import _extract_json_object

    raw = json.dumps({
        "Game Developer": "```csharp\nusing UnityEngine;\npublic class Hello : MonoBehaviour { void Start() { Debug.Log(\"Hello\"); } }\n```",
        "QA Tester": "Check Console output for `Hello`.",
    })
    parsed = _extract_json_object(raw)
    assert parsed is not None
    assert "Debug.Log" in parsed["Game Developer"]
    assert "Hello" in parsed["QA Tester"]

    wrapped = f"```json\n{raw}\n```"
    parsed_wrapped = _extract_json_object(wrapped)
    assert parsed_wrapped is not None
    assert "MonoBehaviour" in parsed_wrapped["Game Developer"]
