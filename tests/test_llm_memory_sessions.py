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
