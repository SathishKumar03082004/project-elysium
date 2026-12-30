import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from elysium.intelligence import WebKnowledgeFetcher
from elysium.observer.server import ElysiumSimulationService, STATIC_DIR, make_handler


class _MockWebOpener:
    def __init__(self, payload):
        self.payload = payload
        self._last_bytes = b""

    def __call__(self, req, timeout=6.0):
        from urllib.parse import unquote

        slug = unquote(req.full_url.rsplit("/", 1)[-1]).replace("_", " ")
        data = dict(self.payload)
        if "wikipedia.org" in req.full_url:
            data["title"] = slug
            data["extract"] = f"{slug} mock summary."
        self._last_bytes = json.dumps(data).encode("utf-8")
        return self

    def read(self):
        return self._last_bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _start_test_server(tmp_path):
    fetcher = WebKnowledgeFetcher(
        opener=_MockWebOpener({
            "title": "Solar energy",
            "extract": "Solar energy is radiant light and heat from the Sun.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Solar_energy"}},
        })
    )
    service = ElysiumSimulationService(
        world_clock_path=tmp_path / "world_clock.json",
        citizen_path=tmp_path / "citizens.json",
        needs_state_path=tmp_path / "needs_state.json",
        memory_path=tmp_path / "memories.json",
        relationship_path=tmp_path / "relationships.json",
        learning_path=tmp_path / "learning_state.json",
        chat_path=tmp_path / "conversations.json",
        agent_log_path=tmp_path / "agent_actions.json",
        master_state_path=tmp_path / "master_runs.json",
        projects_root=tmp_path / "projects",
        agent_dry_run=True,
        web_fetcher=fetcher,
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(service))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def test_static_frontend_files_exist():
    # 3D world removed; Studio lives in chat.html / chat.js / styles.css
    assert not (STATIC_DIR / "index.html").exists()
    assert not (STATIC_DIR / "city.js").exists()
    assert (STATIC_DIR / "chat.html").exists()
    assert (STATIC_DIR / "chat.js").exists()
    assert (STATIC_DIR / "styles.css").exists()


def test_observer_api_state_and_controls(tmp_path):
    server, port = _start_test_server(tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        # 1. Serves Claude-style Elysium Studio at root /, /chat, and /chat.html (3D world removed)
        for route in ("/", "/chat", "/chat.html"):
            with urlopen(f"{base}{route}") as resp:
                assert resp.status == 200
                assert "no-store" in resp.headers.get("Cache-Control", "")
                studio_html = resp.read().decode("utf-8")
                assert "Elysium Studio" in studio_html
                assert "st-preview-frame" in studio_html
                assert "st-btn-new-project" in studio_html
                assert "three.module.js" not in studio_html

        # 2. Returns full state JSON including memories
        with urlopen(f"{base}/api/state") as resp:
            assert resp.status == 200
            state = json.loads(resp.read().decode("utf-8"))
            assert state["world"]["population"] == 10
            assert len(state["citizens"]) == 10
            assert "location" in state["citizens"][0]
            assert "life_state" in state["citizens"][0]
            assert len(state["citizens"][0]["memories"]) >= 1

        # 3. Assigns activity and updates location + records memory
        req = Request(
            f"{base}/api/activity",
            data=json.dumps({"citizen_id": "CIT-0001", "activity": "eat", "hours": 1.0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as resp:
            updated = json.loads(resp.read().decode("utf-8"))
            arin = next(c for c in updated["citizens"] if c["citizen_id"] == "CIT-0001")
            assert arin["current_activity"] == "eat"
            assert arin["location"] == "dining_hall"
            assert any("Manually assigned to eat" in m["description"] for m in arin["memories"])

        # 4. Triggers autonomous think endpoint
        think_req = Request(
            f"{base}/api/think",
            data=json.dumps({"citizen_id": "CIT-0001"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(think_req) as resp:
            thought_state = json.loads(resp.read().decode("utf-8"))
            arin = next(c for c in thought_state["citizens"] if c["citizen_id"] == "CIT-0001")
            assert arin["current_thought"]
            assert arin["current_goal"]

        # 4b. Triggers city-wide thinking endpoint
        think_all_req = Request(
            f"{base}/api/think_all",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(think_all_req) as resp:
            city_state = json.loads(resp.read().decode("utf-8"))
            assert len(city_state["citizens"]) == 10
            assert all(c["current_thought"] for c in city_state["citizens"])
            assert "social_feed" in city_state
            assert "relationships" in city_state["citizens"][0]
            assert "planned_next" in city_state["citizens"][0]
            assert "learning" in city_state["citizens"][0]
            assert "role_profile" in city_state["citizens"][0]

        # 4j. Worker agents are strictly locked (non-interactable) on POST /api/chat -> 403 Forbidden
        blocked_req = Request(
            f"{base}/api/chat",
            data=json.dumps({
                "citizen_id": "CIT-0009",
                "message": "Build a backend REST API and PostgreSQL schema for orders",
                "allow_web": False,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(blocked_req)
            assert False, "Expected 403 Forbidden for locked worker chat"
        except HTTPError as err:
            assert err.code == 403
            err_body = json.loads(err.read().decode("utf-8"))
            assert err_body["locked"] is True
            assert err_body["master_endpoint"] == "/api/master/task"

        # 4d. Trains all 10 citizen PPO actor-critic models
        train_req = Request(
            f"{base}/api/train",
            data=json.dumps({"epochs": 16, "ppo_epochs": 3, "clip_epsilon": 0.2}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(train_req) as resp:
            trained_state = json.loads(resp.read().decode("utf-8"))
            assert trained_state["training_report"]["algorithm"] == "PPO"
            assert trained_state["training_report"]["citizens_trained"] == 10
            assert trained_state["training_report"]["ppo_epochs"] == 3
            assert trained_state["citizens"][0]["learning"]["algorithm"] == "PPO"
            assert trained_state["citizens"][0]["learning"]["episodes"] >= 16
            assert trained_state["citizens"][0]["learning"]["ppo"]["updates"] > 0

        # 4e. Teaches a citizen a topic via web learner endpoint
        learn_req = Request(
            f"{base}/api/learn",
            data=json.dumps({"citizen_id": "CIT-0001", "topic": "Solar energy"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(learn_req) as resp:
            learned_state = json.loads(resp.read().decode("utf-8"))
            arin = next(c for c in learned_state["citizens"] if c["citizen_id"] == "CIT-0001")
            assert arin["learning"]["knowledge"][0]["topic"] == "Solar energy"
            assert "domain_progress" in arin["learning"]

        # 4f. Teaches Mira (Software Developer) her coding domain curriculum
        dom_req = Request(
            f"{base}/api/learn_domain",
            data=json.dumps({"citizen_id": "CIT-0002", "count": 3}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(dom_req) as resp:
            dom_state = json.loads(resp.read().decode("utf-8"))
            assert dom_state["domain_report"]["topics_learned"] == 3
            mira = next(c for c in dom_state["citizens"] if c["citizen_id"] == "CIT-0002")
            assert mira["learning"]["domain_progress"]["domain"] == "Software Engineering & Coding"
            assert mira["learning"]["domain_progress"]["learned_count"] == 3
            assert mira["learning"]["domain_progress"]["total_topics"] == 10

        # 4g-4i. Verify all citizens report locked=True in /api/state (read-only)
        with urlopen(f"{base}/api/state") as resp:
            lock_state = json.loads(resp.read().decode("utf-8"))
            assert all(c["locked"] is True for c in lock_state["citizens"])
            assert lock_state["master_agent"]["profile"]["exclusive_control"] is True

        # 4k. Elysium Master Orchestrator builds a real multi-file project using all agents
        master_req = Request(
            f"{base}/api/master/build",
            data=json.dumps({
                "prompt": "Build a complete todo tracker web app",
                "allow_pc": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(master_req) as resp:
            master_state = json.loads(resp.read().decode("utf-8"))
            run = master_state["master_run"]
            assert run["status"] == "built"
            assert run["syntax_ok"] is True
            assert len(run["steps"]) == 10
            assert len(run["team_outputs"]) == 10
            assert len(run["files_created"]) >= 9
            assert master_state["master_agent"]["runs"][0]["run_id"] == run["run_id"]

        with urlopen(f"{base}/api/master/status") as resp:
            mstat = json.loads(resp.read().decode("utf-8"))
            assert mstat["profile"]["name"] == "Elysium"
            assert len(mstat["runs"]) == 1

        # 4l. Exclusive Elysium routing (/api/master/task): dev -> ALL 10, non-dev -> Master Direct
        team_req = Request(
            f"{base}/api/master/task",
            data=json.dumps({"prompt": "team status"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(team_req) as resp:
            team_state = json.loads(resp.read().decode("utf-8"))
            assert team_state["master_result"]["mode"] == "team_status"
            assert team_state["master_result"]["controller_mode"] == "master_direct"
            assert team_state["master_result"]["delegated"] == []

        qa_req = Request(
            f"{base}/api/master/task",
            data=json.dumps({
                "prompt": "Write a QA test plan and pytest cases for login",
                "allow_web": False,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(qa_req) as resp:
            qa_state = json.loads(resp.read().decode("utf-8"))
            mres = qa_state["master_result"]
            assert mres["mode"] == "team_dev_sprint"
            assert mres["controller_mode"] == "all_agents"
            assert len(mres["delegated"]) == 10
            assert len(mres["team_outputs"]) == 10
            assert any(d["name"] == "Kiran" and d["is_lead"] for d in mres["delegated"])
            assert "def test_" in mres["reply"]

        web_req = Request(
            f"{base}/api/master/task",
            data=json.dumps({
                "prompt": "What is Solar energy?",
                "allow_web": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(web_req) as resp:
            web_state = json.loads(resp.read().decode("utf-8"))
            assert web_state["master_result"]["mode"] == "master_direct"
            assert web_state["master_result"]["controller_mode"] == "master_direct"
            assert web_state["master_result"]["delegated"] == []
            assert web_state["master_result"]["learned_web"]["newly_learned"] is True

        # 4m. Multi-chat sessions, persistent memory vault & LLM config endpoints
        new_sess_req = Request(
            f"{base}/api/master/sessions/new",
            data=json.dumps({"title": "Fresh Chat"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(new_sess_req) as resp:
            ns_state = json.loads(resp.read().decode("utf-8"))
            new_sid = ns_state["active_session_id"]
            assert len(ns_state["master_agent"]["sessions"]) >= 2

        ren_req = Request(
            f"{base}/api/master/sessions/rename",
            data=json.dumps({"session_id": new_sid, "title": "Renamed Chat"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(ren_req) as resp:
            rn_state = json.loads(resp.read().decode("utf-8"))
            assert rn_state["master_agent"]["active_session"]["title"] == "Renamed Chat"

        mem_add_req = Request(
            f"{base}/api/memory/add",
            data=json.dumps({"content": "Always use Python type hints", "category": "instruction"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(mem_add_req) as resp:
            mem_state = json.loads(resp.read().decode("utf-8"))
            mem_id = mem_state["memory_entry"]["memory_id"]
            assert any(m["memory_id"] == mem_id for m in mem_state["master_agent"]["memories"])

        mem_del_req = Request(
            f"{base}/api/memory/delete",
            data=json.dumps({"memory_id": mem_id}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(mem_del_req) as resp:
            assert json.loads(resp.read().decode("utf-8"))["deleted"] is True

        del_sess_req = Request(
            f"{base}/api/master/sessions/delete",
            data=json.dumps({"session_id": new_sid}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(del_sess_req) as resp:
            ds_state = json.loads(resp.read().decode("utf-8"))
            assert all(s["session_id"] != new_sid for s in ds_state["master_agent"]["sessions"])

        llm_cfg_req = Request(
            f"{base}/api/llm/config",
            data=json.dumps({
                "provider": "gemini",
                "target_provider": "gemini",
                "api_key": "AIza-test-hidden-secret-1234",
                "model": "gemini-2.0-flash",
                "test": False,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(llm_cfg_req) as resp:
            raw_txt = resp.read().decode("utf-8")
            assert "AIza-test-hidden-secret-1234" not in raw_txt
            cfg_state = json.loads(raw_txt)
            assert cfg_state["llm_status"]["provider_mode"] == "gemini"
            assert cfg_state["llm_status"]["configured"] is True

        with urlopen(f"{base}/api/llm/status") as resp:
            st_raw = resp.read().decode("utf-8")
            assert "AIza-test-hidden-secret-1234" not in st_raw

        # 4n. Claude-style Project Workspace CRUD, build into Project, file edit, live preview & path guard
        prj_req = Request(
            f"{base}/api/projects/create",
            data=json.dumps({
                "name": "Habit Tracker Studio",
                "description": "Track daily habits",
                "instructions": "Clean minimalist UI",
                "tech_stack": "Python + HTML/JS",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(prj_req) as resp:
            pstate = json.loads(resp.read().decode("utf-8"))
            pid = pstate["project"]["project_id"]
            assert pstate["master_agent"]["active_project_id"] == pid

        # Build an app straight into the active Project
        pbuild_req = Request(
            f"{base}/api/master/task",
            data=json.dumps({
                "prompt": "Build a complete habit tracker web app",
                "allow_pc": True,
                "project_id": pid,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(pbuild_req) as resp:
            pb = json.loads(resp.read().decode("utf-8"))
            assert pb["master_result"]["project_id"] == pid
            assert pb["master_result"]["master_run"]["status"] == "built"

        # Read & serve live HTML preview inside sandboxed iframe route
        with urlopen(f"{base}/api/projects/preview?project_id={pid}&file=web/index.html") as resp:
            assert resp.status == 200
            preview_html = resp.read().decode("utf-8")
            assert "<html" in preview_html.lower()
            assert "Content-Security-Policy" in resp.headers

        # Save an edit to README.md
        wf_req = Request(
            f"{base}/api/projects/file",
            data=json.dumps({
                "project_id": pid,
                "path": "README.md",
                "content": "# Habit Tracker Custom README\n",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(wf_req) as resp:
            assert json.loads(resp.read().decode("utf-8"))["file_saved"]["syntax_ok"] is True

        # Path traversal blocked
        try:
            urlopen(f"{base}/api/projects/file?project_id={pid}&path=../../.env")
            assert False, "Expected path traversal rejection"
        except HTTPError as err:
            assert err.code == 400

        # Run real pytest inside generated project
        rt_req = Request(
            f"{base}/api/projects/run_tests",
            data=json.dumps({"project_id": pid}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(rt_req) as resp:
            rt = json.loads(resp.read().decode("utf-8"))
            assert rt["ok"] is True

        nexus_pc_req = Request(
            f"{base}/api/master/task",
            data=json.dumps({
                "prompt": "run command Get-Date",
                "allow_pc": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(nexus_pc_req) as resp:
            npc_state = json.loads(resp.read().decode("utf-8"))
            npc_action = npc_state["master_result"]["agent_action"]
            assert npc_state["master_result"]["mode"] == "laptop_task"
            assert npc_action["status"] == "needs_confirmation"
            npc_action_id = npc_action["action_id"]

        npc_confirm_req = Request(
            f"{base}/api/agent/confirm",
            data=json.dumps({"action_id": npc_action_id, "approved": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(npc_confirm_req) as resp:
            npc_done = json.loads(resp.read().decode("utf-8"))
            assert npc_done["agent_result"]["status"] == "executed"
            synced = [
                m for m in npc_done["master_agent"]["history"]
                if isinstance(m.get("agent_action"), dict)
                and m["agent_action"].get("action_id") == npc_action_id
            ]
            assert len(synced) == 1
            assert synced[0]["agent_action"]["status"] == "executed"
            assert "Elysium approved & executed" in synced[0]["text"]

        # 4c. Advances forward to target solar hour (sunset 18:15)
        sunset_req = Request(
            f"{base}/api/advance_to",
            data=json.dumps({"hour": 18.25}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(sunset_req) as resp:
            sunset_state = json.loads(resp.read().decode("utf-8"))
            assert sunset_state["world"]["calendar"]["hour"] == 18

        # 5. Pauses simulation
        pause_req = Request(f"{base}/api/pause", data=b"{}", method="POST")
        with urlopen(pause_req) as resp:
            paused_state = json.loads(resp.read().decode("utf-8"))
            assert paused_state["world"]["paused"] is True
    finally:
        server.shutdown()
        server.server_close()
