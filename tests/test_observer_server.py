import json
import threading
from http.server import ThreadingHTTPServer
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
    assert (STATIC_DIR / "index.html").exists()
    assert (STATIC_DIR / "chat.html").exists()
    assert (STATIC_DIR / "chat.js").exists()
    assert (STATIC_DIR / "styles.css").exists()
    assert (STATIC_DIR / "city.js").exists()


def test_observer_api_state_and_controls(tmp_path):
    server, port = _start_test_server(tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        # 1. Serves HTML at root and standalone chat window at /chat and /chat.html
        with urlopen(f"{base}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "PROJECT ELYSIUM" in html

        for chat_route in ("/chat", "/chat.html"):
            with urlopen(f"{base}{chat_route}") as resp:
                assert resp.status == 200
                assert "no-store" in resp.headers.get("Cache-Control", "")
                chat_html = resp.read().decode("utf-8")
                assert "cw-allow-agent" in chat_html
                assert "cw-control-strip" in chat_html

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

        # 4j. Backend Engineer (CIT-0009 Omar) plays his Backend role in /api/chat
        be_req = Request(
            f"{base}/api/chat",
            data=json.dumps({
                "citizen_id": "CIT-0009",
                "message": "Build a backend REST API and PostgreSQL schema for orders",
                "allow_web": False,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(be_req) as resp:
            be_state = json.loads(resp.read().decode("utf-8"))
            assert be_state["chat_response"]["source"] == "role-agent"
            assert "CREATE TABLE" in be_state["chat_response"]["reply"]
            assert be_state["chat_response"]["role_deliverable"]["handoff_name"] == "Riya"
            omar = next(c for c in be_state["citizens"] if c["citizen_id"] == "CIT-0009")
            assert omar["active_context"]["feature"] == "Orders"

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

        # 4g. Interactive chat with Mira about her coding domain and action request
        chat_req = Request(
            f"{base}/api/chat",
            data=json.dumps({
                "citizen_id": "CIT-0002",
                "message": "What have you learned in your domain?",
                "sender": "Architect",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(chat_req) as resp:
            chat_state = json.loads(resp.read().decode("utf-8"))
            assert chat_state["chat_response"]["citizen_id"] == "CIT-0002"
            assert "Software Engineering & Coding" in chat_state["chat_response"]["reply"]
            assert len(chat_state["chat_feed"]) >= 2
            mira = next(c for c in chat_state["citizens"] if c["citizen_id"] == "CIT-0002")
            assert len(mira["chat_history"]) == 2
            assert any("Talked with Architect" in m["description"] for m in mira["memories"])

        # 4h. Live internet learning via chat question
        web_chat_req = Request(
            f"{base}/api/chat",
            data=json.dumps({
                "citizen_id": "CIT-0001",
                "message": "What is Photosynthesis?",
                "sender": "Architect",
                "allow_web": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(web_chat_req) as resp:
            web_chat_state = json.loads(resp.read().decode("utf-8"))
            lw = web_chat_state["chat_response"]["learned_web"]
            assert lw is not None
            assert lw["newly_learned"] is True
            assert lw["topic"] == "Photosynthesis"
            assert "Photosynthesis" in web_chat_state["chat_response"]["reply"]
            arin = next(c for c in web_chat_state["citizens"] if c["citizen_id"] == "CIT-0001")
            assert any(k["topic"] == "Photosynthesis" for k in arin["learning"]["knowledge"])

        # 4i. Laptop Agent low-risk task + high-risk confirmation flow
        agent_req = Request(
            f"{base}/api/chat",
            data=json.dumps({
                "citizen_id": "CIT-0001",
                "message": "run command Get-Date",
                "allow_agent": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(agent_req) as resp:
            agent_state = json.loads(resp.read().decode("utf-8"))
            aa = agent_state["chat_response"]["agent_action"]
            assert aa["status"] == "needs_confirmation"
            assert len(agent_state["agent_pending"]) == 1
            action_id = aa["action_id"]

        confirm_req = Request(
            f"{base}/api/agent/confirm",
            data=json.dumps({"action_id": action_id, "approved": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(confirm_req) as resp:
            confirmed = json.loads(resp.read().decode("utf-8"))
            assert confirmed["agent_result"]["status"] == "executed"
            assert len(confirmed["agent_pending"]) == 0

        with urlopen(f"{base}/api/agent/history") as resp:
            hist = json.loads(resp.read().decode("utf-8"))
            assert len(hist["history"]) >= 2

        # 4k. NEXUS Master Orchestrator builds a real multi-file project using all agents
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
            assert len(run["steps"]) >= 8
            assert len(run["files_created"]) >= 9
            assert master_state["master_agent"]["runs"][0]["run_id"] == run["run_id"]

        with urlopen(f"{base}/api/master/status") as resp:
            mstat = json.loads(resp.read().decode("utf-8"))
            assert mstat["profile"]["name"] == "NEXUS"
            assert len(mstat["runs"]) == 1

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
