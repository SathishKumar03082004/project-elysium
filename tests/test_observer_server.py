import json
import threading
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen

from elysium.observer.server import ElysiumSimulationService, STATIC_DIR, make_handler


def _start_test_server(tmp_path):
    service = ElysiumSimulationService(
        world_clock_path=tmp_path / "world_clock.json",
        citizen_path=tmp_path / "citizens.json",
        needs_state_path=tmp_path / "needs_state.json",
        memory_path=tmp_path / "memories.json",
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(service))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def test_static_frontend_files_exist():
    assert (STATIC_DIR / "index.html").exists()
    assert (STATIC_DIR / "styles.css").exists()
    assert (STATIC_DIR / "city.js").exists()


def test_observer_api_state_and_controls(tmp_path):
    server, port = _start_test_server(tmp_path)
    base = f"http://127.0.0.1:{port}"
    try:
        # 1. Serves HTML at root
        with urlopen(f"{base}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "PROJECT ELYSIUM" in html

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
