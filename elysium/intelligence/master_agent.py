"""Master AI Orchestrator (NEXUS) that coordinates all specialist AI agents to build real projects on your PC."""

from __future__ import annotations

import json
import os
import py_compile
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import ROOT_DIR
from elysium.intelligence.role_agent import (
    TEAM_DIRECTORY,
    extract_feature_name,
    generate_role_deliverable,
    get_role_profile,
)


_BLOCKED_PATH_PARTS = {
    "windows",
    "system32",
    "syswow64",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
    ".ssh",
    ".aws",
    ".gnupg",
}

_SENSITIVE_NAMES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
    "secrets.json",
    "ntuser.dat",
}


def is_safe_pc_path(target: Path) -> bool:
    """Allow normal user directories across PC drives while blocking OS/system/secret paths."""
    try:
        resolved = target.resolve()
    except OSError:
        return False

    if resolved.name.lower() in _SENSITIVE_NAMES:
        return False

    parts_low = {part.lower() for part in resolved.parts}
    if parts_low & _BLOCKED_PATH_PARTS:
        return False

    # Never allow writing straight to a drive root like C:\ or D:\
    if resolved == resolved.anchor or len(resolved.parts) <= 1:
        return False

    return True


def _extract_target_dir(prompt: str, slug: str, explicit_dir: str | None = None) -> Path:
    home = Path.home()
    if explicit_dir and explicit_dir.strip():
        raw = explicit_dir.strip().strip("\"'")
        low = raw.lower()
        if low == "desktop":
            return (home / "Desktop" / slug).resolve()
        if low == "documents":
            return (home / "Documents" / slug).resolve()
        if low == "downloads":
            return (home / "Downloads" / slug).resolve()
        p = Path(raw)
        return p.resolve() if p.is_absolute() else (ROOT_DIR / "data" / "projects" / p).resolve()

    # Detect absolute Windows path inside prompt (e.g. "in D:\my-apps\todo")
    m_abs = re.search(r"\b(?:in|at|into|to|under)\s+([a-zA-Z]:\\[^\s\"'<>|?*]+)", prompt)
    if m_abs:
        return Path(m_abs.group(1).strip()).resolve()

    low = prompt.lower()
    if "desktop" in low:
        return (home / "Desktop" / slug).resolve()
    if "documents" in low:
        return (home / "Documents" / slug).resolve()
    if "downloads" in low:
        return (home / "Downloads" / slug).resolve()

    return (ROOT_DIR / "data" / "projects" / slug).resolve()


class MasterOrchestrator:
    """Top-level Master AI Agent (NEXUS) delegating real software builds across all 10 specialists."""

    AGENT_ID = "MASTER"
    NAME = "NEXUS"
    ROLE = "Master Orchestrator"
    MAX_RUNS = 30
    MAX_HISTORY = 40

    def __init__(self, state_path: Path | None = None, projects_root: Path | None = None) -> None:
        self.state_path = state_path
        self.projects_root = projects_root or (ROOT_DIR / "data" / "projects")
        self.runs: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self._counter = 1
        if self.state_path is not None and self.state_path.exists():
            self._load()

    def _next_run_id(self) -> str:
        run_id = f"RUN-{self._counter:04d}"
        self._counter += 1
        return run_id

    def _save(self) -> None:
        if self.state_path is None:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "counter": self._counter,
            "runs": self.runs[: self.MAX_RUNS],
            "history": self.history[: self.MAX_HISTORY],
        }
        tmp = self.state_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)
        tmp.replace(self.state_path)

    def _load(self) -> None:
        if self.state_path is None or not self.state_path.exists():
            return
        try:
            with open(self.state_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            self._counter = max(1, int(data.get("counter", 1)))
            self.runs = list(data.get("runs", []))[: self.MAX_RUNS]
            self.history = list(data.get("history", []))[: self.MAX_HISTORY]
        except Exception:
            self.runs = []
            self.history = []

    def get_profile(self) -> dict[str, Any]:
        return {
            "agent_id": self.AGENT_ID,
            "name": self.NAME,
            "role": self.ROLE,
            "tagline": "Coordinates all 10 specialist AI agents & builds real multi-file projects across your PC",
            "deliverables": [
                "Multi-agent execution plan",
                "Real project files on disk",
                "Runnable backend, UI/game & tests",
                "Docs, security review & Dockerfile",
            ],
            "quick_prompts": [
                {"label": "Build Todo Web App", "message": "Build a complete todo web app with REST API and UI"},
                {"label": "Build Snake Game", "message": "Build a playable neon snake game in HTML5 Canvas"},
                {"label": "Build Notes API", "message": "Build a notes manager backend API and database schema"},
                {"label": "Build AI Study Tool", "message": "Build an AI study assistant web app with quiz tracker"},
            ],
        }

    def get_runs(self, limit: int = 15) -> list[dict[str, Any]]:
        return list(self.runs[:limit])

    def get_history(self, limit: int = 30) -> list[dict[str, Any]]:
        return list(self.history[-limit:])

    def select_team(self, prompt: str, selected_roles: list[str] | None = None) -> list[str]:
        if selected_roles:
            valid = [r for r in selected_roles if r in TEAM_DIRECTORY]
            if valid:
                return valid

        low = prompt.lower()
        team = [
            "Requirements Analyst",
            "Software Architect",
        ]
        if any(k in low for k in ("game", "snake", "platformer", "pong", "3d", "arcade", "canvas", "rpg")):
            team.append("Game Developer")
        if any(k in low for k in ("ai", "ml", "rag", "llm", "chatbot", "study", "predict", "model", "agent")):
            team.append("AI/ML Engineer")
        team.extend([
            "Backend Engineer",
            "Software Developer",
            "Frontend Developer",
            "QA Tester",
            "Cybersecurity Engineer",
            "DevOps Engineer",
        ])
        return list(dict.fromkeys(team))

    def build_project(
        self,
        prompt: str,
        registry: Any,
        world_time: datetime | str,
        memory_system: Any | None = None,
        chat_engine: Any | None = None,
        laptop_agent: Any | None = None,
        output_dir: str | None = None,
        allow_pc: bool = True,
        selected_roles: list[str] | None = None,
        sender_name: str = "You",
    ) -> dict[str, Any]:
        """Plan, delegate to specialist AI agents, and generate a runnable multi-file project on disk."""
        clean_prompt = str(prompt).strip()
        if not clean_prompt:
            raise ValueError("Master Agent build prompt cannot be empty.")

        ts = (
            world_time.isoformat(timespec="seconds")
            if isinstance(world_time, datetime)
            else str(world_time)
        )
        run_id = self._next_run_id()
        feature_label, slug = extract_feature_name(clean_prompt)
        project_slug = slug if slug != "items" else "elysium_app"
        is_game = any(
            k in clean_prompt.lower()
            for k in ("game", "snake", "platformer", "pong", "arcade", "tetris", "flappy")
        )
        is_ai = any(
            k in clean_prompt.lower()
            for k in ("ai", "ml", "rag", "llm", "chatbot", "study", "assistant", "quiz")
        )

        # Target folder on PC
        if output_dir and output_dir.strip():
            target_dir = _extract_target_dir(clean_prompt, project_slug, explicit_dir=output_dir)
        else:
            default_detected = _extract_target_dir(clean_prompt, project_slug, explicit_dir=None)
            # Keep default under self.projects_root when user didn't specify Desktop/Documents/Downloads/abs path
            if default_detected == (ROOT_DIR / "data" / "projects" / project_slug).resolve():
                target_dir = (self.projects_root / project_slug).resolve()
            else:
                target_dir = default_detected

        if allow_pc and not is_safe_pc_path(target_dir):
            raise PermissionError(f"Blocked unsafe or protected system path: {target_dir}")

        team_roles = self.select_team(clean_prompt, selected_roles=selected_roles)
        steps: list[dict[str, Any]] = []
        artifacts_by_role: dict[str, dict[str, Any]] = {}

        # 1. Delegate to every selected AI agent and record real participation
        for role in team_roles:
            cid, default_name = TEAM_DIRECTORY[role]
            citizen = registry.get(cid)
            if citizen is None:
                continue
            deliv = generate_role_deliverable(
                citizen=citizen,
                message=clean_prompt,
                active_context=feature_label,
            )
            artifacts_by_role[role] = deliv
            rd = deliv["role_deliverable"]

            citizen.current_goal = f"NEXUS {run_id}: {rd['deliverable_type']}"[:48]
            citizen.current_thought = f"Built {rd['deliverable_type']} for {feature_label} (via NEXUS)."[:140]
            citizen.needs.social = max(0.0, citizen.needs.social - 5.0)
            citizen.needs.happiness = min(100.0, citizen.needs.happiness + 2.5)

            if memory_system is not None:
                memory_system.record_event(
                    citizen=citizen,
                    event_type="task",
                    description=f"Collaborated with NEXUS ({run_id}) on '{feature_label}': delivered {rd['deliverable_type']}.",
                    world_time=world_time,
                    importance=8,
                    location=citizen.location,
                    tags=["nexus", "master", "team", role.lower(), project_slug],
                )

            if chat_engine is not None:
                thread = chat_engine.history.setdefault(citizen.citizen_id, [])
                thread.extend([
                    {
                        "role": "user",
                        "sender": f"NEXUS (for {sender_name})",
                        "text": f"[Project: {feature_label}] {clean_prompt}",
                        "timestamp": ts,
                    },
                    {
                        "role": "assistant",
                        "sender": citizen.name,
                        "citizen_id": citizen.citizen_id,
                        "text": deliv["reply"][:2600],
                        "mood": "focused",
                        "source": "role-agent",
                        "timestamp": ts,
                        "action_taken": None,
                        "learned_web": None,
                        "agent_action": None,
                        "role_deliverable": rd,
                    },
                ])
                if len(thread) > chat_engine.MAX_HISTORY_PER_CITIZEN:
                    chat_engine.history[citizen.citizen_id] = thread[-chat_engine.MAX_HISTORY_PER_CITIZEN :]

            steps.append({
                "citizen_id": citizen.citizen_id,
                "name": citizen.name or default_name,
                "role": role,
                "deliverable": rd["deliverable_type"],
                "status": "completed",
            })

        # 2. Generate REAL multi-file runnable project on disk
        files_created: list[str] = []
        syntax_ok = True
        syntax_errors: list[str] = []
        write_status = "planned_only"

        if allow_pc:
            files_map = self._assemble_project_files(
                project_name=feature_label,
                slug=project_slug,
                prompt=clean_prompt,
                artifacts=artifacts_by_role,
                team_steps=steps,
                is_game=is_game,
                is_ai=is_ai,
            )
            target_dir.mkdir(parents=True, exist_ok=True)
            for rel_path, content in files_map.items():
                dest = (target_dir / rel_path).resolve()
                if target_dir not in dest.parents and dest != target_dir:
                    continue
                if not is_safe_pc_path(dest):
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")
                files_created.append(rel_path)

                if dest.suffix == ".py":
                    try:
                        py_compile.compile(str(dest), doraise=True)
                    except py_compile.PyCompileError as exc:
                        syntax_ok = False
                        syntax_errors.append(f"{rel_path}: {exc.msg}")

            write_status = "built" if syntax_ok else "built_with_warnings"
            if laptop_agent is not None:
                laptop_agent._record({
                    "action_id": laptop_agent._next_id(),
                    "citizen_name": self.NAME,
                    "instruction": clean_prompt,
                    "tool": "master_build",
                    "status": "executed",
                    "risk": "low",
                    "requires_confirmation": False,
                    "summary": f"Built '{feature_label}' ({len(files_created)} files) using {len(steps)} AI agents.",
                    "output": str(target_dir),
                    "timestamp": ts,
                })

        # 3. Compose clean Master Agent summary reply
        step_lines = "\n".join(
            f"- **{s['name']} ({s['role']})** — {s['deliverable']}"
            for s in steps
        )
        file_lines = "\n".join(f"- `{f}`" for f in files_created) if files_created else "- *(PC write paused — turn ON Laptop Agent to write files to disk)*"
        run_cmd = (
            f"python \"{target_dir / 'app' / 'main.py'}\""
            if "app/main.py" in files_created
            else f"start \"\" \"{target_dir / 'web' / 'index.html'}\""
        )
        verify_line = (
            "✅ All generated Python files passed syntax verification (`py_compile`)."
            if (allow_pc and syntax_ok)
            else f"⚠️ Syntax warning: {'; '.join(syntax_errors)}"
            if syntax_errors
            else "ℹ️ Plan only — enable **Laptop Agent** to write files directly to your PC."
        )

        reply = (
            f"**{self.NAME} orchestrated {len(steps)} AI agents** for **{feature_label}**!\n\n"
            f"**Team Execution**\n{step_lines}\n\n"
            f"**Project Folder**\n`{target_dir}`\n\n"
            f"**Files Created ({len(files_created)})**\n{file_lines}\n\n"
            f"{verify_line}\n\n"
            f"**Run Your New App**\n```powershell\n{run_cmd}\n```"
        )
        if "tests/test_app.py" in files_created:
            reply += f"\n\n**Run QA Tests**\n```powershell\npytest \"{target_dir / 'tests' / 'test_app.py'}\" -v\n```"

        run_record = {
            "run_id": run_id,
            "timestamp": ts,
            "prompt": clean_prompt,
            "project_name": feature_label,
            "slug": project_slug,
            "target_dir": str(target_dir),
            "status": write_status,
            "allow_pc": allow_pc,
            "syntax_ok": syntax_ok,
            "steps": steps,
            "files_created": files_created,
            "reply": reply,
        }
        self.runs.insert(0, run_record)
        self.runs = self.runs[: self.MAX_RUNS]

        self.history.extend([
            {
                "role": "user",
                "sender": sender_name,
                "text": clean_prompt,
                "timestamp": ts,
            },
            {
                "role": "assistant",
                "sender": self.NAME,
                "citizen_id": self.AGENT_ID,
                "text": reply,
                "mood": "orchestrating",
                "source": "master-agent",
                "timestamp": ts,
                "master_run": {
                    "run_id": run_id,
                    "project_name": feature_label,
                    "target_dir": str(target_dir),
                    "status": write_status,
                    "files_count": len(files_created),
                    "agents_count": len(steps),
                    "steps": steps,
                },
            },
        ])
        if len(self.history) > self.MAX_HISTORY:
            self.history = self.history[-self.MAX_HISTORY :]

        self._save()
        return run_record

    def open_project_folder(self, run_id_or_path: str) -> str:
        target = Path(run_id_or_path)
        for run in self.runs:
            if run["run_id"] == run_id_or_path:
                target = Path(run["target_dir"])
                break
        if not is_safe_pc_path(target) or not target.exists():
            raise FileNotFoundError(f"Project folder not found or blocked: {target}")
        os.startfile(str(target))  # type: ignore[attr-defined]
        return str(target)

    def _assemble_project_files(
        self,
        project_name: str,
        slug: str,
        prompt: str,
        artifacts: dict[str, dict[str, Any]],
        team_steps: list[dict[str, Any]],
        is_game: bool,
        is_ai: bool,
    ) -> dict[str, str]:
        route = slug.replace("_", "-")
        credits = "\n".join(f"- **{s['name']}** — {s['role']} ({s['deliverable']})" for s in team_steps)
        files: dict[str, str] = {
            "README.md": (
                f"# {project_name}\n\n"
                f"> Generated autonomously by **NEXUS (Master Orchestrator)** and the Project Elysium AI Dev Team.\n\n"
                f"## Original Prompt\n{prompt}\n\n"
                f"## AI Team Credits\n{credits}\n\n"
                f"## Quick Start\n```powershell\n"
                f"python app/main.py\n"
                f"# Open http://127.0.0.1:8080 in your browser\n"
                f"pytest tests/test_app.py -v\n"
                f"```\n"
            ),
            "app/__init__.py": "",
            "app/service.py": self._template_service(project_name, slug),
            "app/main.py": self._template_server(project_name, slug, route),
            "app/schema.sql": self._template_sql(slug),
            "web/index.html": (
                self._template_snake_game_html(project_name)
                if is_game
                else self._template_web_ui(project_name, route)
            ),
            "tests/test_app.py": self._template_tests(project_name, slug),
            "Dockerfile": (
                "FROM python:3.12-slim\n"
                "WORKDIR /app\n"
                "COPY . .\n"
                "EXPOSE 8080\n"
                "CMD [\"python\", \"app/main.py\"]\n"
            ),
        }

        if "Requirements Analyst" in artifacts:
            files["docs/requirements.md"] = artifacts["Requirements Analyst"]["reply"] + "\n"
        if "Software Architect" in artifacts:
            files["docs/architecture.md"] = artifacts["Software Architect"]["reply"] + "\n"
        if "Cybersecurity Engineer" in artifacts:
            files["docs/security_review.md"] = artifacts["Cybersecurity Engineer"]["reply"] + "\n"
        if is_ai:
            files["app/ml_pipeline.py"] = (
                f'"""Starter AI/ML pipeline for {project_name} (by Lina — AI/ML Engineer)."""\n\n'
                "def answer_with_context(query: str, documents: list[str]) -> dict:\n"
                "    q_terms = {w.lower() for w in query.split() if len(w) >= 3}\n"
                "    ranked = sorted(\n"
                "        documents,\n"
                "        key=lambda d: sum(1 for t in q_terms if t in d.lower()),\n"
                "        reverse=True,\n"
                "    )\n"
                "    top = [d for d in ranked[:3] if d.strip()]\n"
                "    return {'query': query, 'matches': top, 'count': len(top)}\n"
            )
        return files

    @staticmethod
    def _template_service(project_name: str, slug: str) -> str:
        prefix = re.sub(r"[^A-Z]", "", slug.upper())[:3] or "APP"
        return (
            f'"""Core domain service for {project_name} (by Mira — Software Developer)."""\n\n'
            "from __future__ import annotations\n\n"
            "import json\n"
            "from dataclasses import asdict, dataclass, field\n"
            "from datetime import datetime\n"
            "from pathlib import Path\n"
            "from typing import Any\n\n\n"
            "@dataclass\n"
            "class Item:\n"
            "    item_id: str\n"
            "    title: str\n"
            "    done: bool = False\n"
            "    notes: str = ''\n"
            "    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec='seconds'))\n\n\n"
            "class AppService:\n"
            "    def __init__(self, storage_path: Path | None = None) -> None:\n"
            "        self.storage_path = storage_path\n"
            "        self._items: dict[str, Item] = {}\n"
            "        self._seq = 1\n"
            "        if self.storage_path and self.storage_path.exists():\n"
            "            self._load()\n\n"
            "    def add(self, title: str, notes: str = '') -> dict[str, Any]:\n"
            "        clean = str(title).strip()\n"
            "        if not clean:\n"
            "            raise ValueError('Title cannot be empty.')\n"
            f"        item_id = f'{prefix}-{{self._seq:04d}}'\n"
            "        self._seq += 1\n"
            "        item = Item(item_id=item_id, title=clean[:160], notes=str(notes)[:500])\n"
            "        self._items[item_id] = item\n"
            "        self._save()\n"
            "        return asdict(item)\n\n"
            "    def list_all(self) -> list[dict[str, Any]]:\n"
            "        return [asdict(i) for i in self._items.values()]\n\n"
            "    def toggle(self, item_id: str) -> dict[str, Any]:\n"
            "        if item_id not in self._items:\n"
            "            raise KeyError(f'Item not found: {item_id}')\n"
            "        self._items[item_id].done = not self._items[item_id].done\n"
            "        self._save()\n"
            "        return asdict(self._items[item_id])\n\n"
            "    def delete(self, item_id: str) -> None:\n"
            "        if item_id not in self._items:\n"
            "            raise KeyError(f'Item not found: {item_id}')\n"
            "        del self._items[item_id]\n"
            "        self._save()\n\n"
            "    def _save(self) -> None:\n"
            "        if not self.storage_path:\n"
            "            return\n"
            "        self.storage_path.parent.mkdir(parents=True, exist_ok=True)\n"
            "        data = {'seq': self._seq, 'items': self.list_all()}\n"
            "        self.storage_path.write_text(json.dumps(data, indent=2), encoding='utf-8')\n\n"
            "    def _load(self) -> None:\n"
            "        raw = json.loads(self.storage_path.read_text(encoding='utf-8'))\n"
            "        self._seq = int(raw.get('seq', 1))\n"
            "        for row in raw.get('items', []):\n"
            "            item = Item(**row)\n"
            "            self._items[item.item_id] = item\n"
        )

    @staticmethod
    def _template_server(project_name: str, slug: str, route: str) -> str:
        return (
            f'"""Zero-dependency HTTP API & web server for {project_name} (by Omar — Backend Engineer)."""\n\n'
            "from __future__ import annotations\n\n"
            "import json\n"
            "import sys\n"
            "from http import HTTPStatus\n"
            "from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer\n"
            "from pathlib import Path\n"
            "from urllib.parse import urlparse\n\n"
            "ROOT = Path(__file__).resolve().parent.parent\n"
            "if str(ROOT) not in sys.path:\n"
            "    sys.path.insert(0, str(ROOT))\n\n"
            "from app.service import AppService\n\n"
            "WEB_DIR = ROOT / 'web'\n"
            f"SERVICE = AppService(ROOT / 'data' / '{slug}.json')\n\n\n"
            "class AppHandler(SimpleHTTPRequestHandler):\n"
            "    def __init__(self, *args, **kwargs):\n"
            "        super().__init__(*args, directory=str(WEB_DIR), **kwargs)\n\n"
            "    def _json(self, payload, status=HTTPStatus.OK):\n"
            "        body = json.dumps(payload).encode('utf-8')\n"
            "        self.send_response(status)\n"
            "        self.send_header('Content-Type', 'application/json')\n"
            "        self.send_header('Content-Length', str(len(body)))\n"
            "        self.end_headers()\n"
            "        self.wfile.write(body)\n\n"
            "    def _body(self):\n"
            "        length = int(self.headers.get('Content-Length', '0'))\n"
            "        return json.loads(self.rfile.read(length).decode('utf-8')) if length > 0 else {}\n\n"
            "    def do_GET(self):\n"
            "        path = urlparse(self.path).path\n"
            f"        if path in ('/api/items', '/api/{route}'):\n"
            "            self._json({'items': SERVICE.list_all()})\n"
            "            return\n"
            "        if path == '/':\n"
            "            self.path = '/index.html'\n"
            "        super().do_GET()\n\n"
            "    def do_POST(self):\n"
            "        path = urlparse(self.path).path\n"
            "        try:\n"
            "            data = self._body()\n"
            f"            if path in ('/api/items', '/api/{route}'):\n"
            "                self._json(SERVICE.add(data.get('title', ''), data.get('notes', '')), HTTPStatus.CREATED)\n"
            "            elif path == '/api/toggle':\n"
            "                self._json(SERVICE.toggle(str(data['item_id'])))\n"
            "            elif path == '/api/delete':\n"
            "                SERVICE.delete(str(data['item_id']))\n"
            "                self._json({'ok': True})\n"
            "            else:\n"
            "                self._json({'error': 'Not found'}, HTTPStatus.NOT_FOUND)\n"
            "        except (KeyError, ValueError, json.JSONDecodeError) as exc:\n"
            "            self._json({'error': str(exc)}, HTTPStatus.BAD_REQUEST)\n\n\n"
            "if __name__ == '__main__':\n"
            "    server = ThreadingHTTPServer(('127.0.0.1', 8080), AppHandler)\n"
            f"    print('{project_name} running at http://127.0.0.1:8080')\n"
            "    try:\n"
            "        server.serve_forever()\n"
            "    except KeyboardInterrupt:\n"
            "        server.server_close()\n"
        )

    @staticmethod
    def _template_sql(slug: str) -> str:
        table = re.sub(r"[^a-z0-9_]", "_", slug.lower()) or "items"
        return (
            f"-- PostgreSQL Schema for {table} (by Omar — Backend Engineer)\n"
            f"CREATE TABLE IF NOT EXISTS {table} (\n"
            "    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n"
            "    title VARCHAR(160) NOT NULL,\n"
            "    notes TEXT NOT NULL DEFAULT '',\n"
            "    done BOOLEAN NOT NULL DEFAULT FALSE,\n"
            "    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()\n"
            ");\n"
            f"CREATE INDEX IF NOT EXISTS idx_{table}_done_created ON {table} (done, created_at DESC);\n"
        )

    @staticmethod
    def _template_web_ui(project_name: str, route: str) -> str:
        return (
            "<!DOCTYPE html>\n<html lang='en'>\n<head>\n"
            "  <meta charset='UTF-8' />\n"
            "  <meta name='viewport' content='width=device-width, initial-scale=1.0' />\n"
            f"  <title>{project_name}</title>\n"
            "  <style>\n"
            "    body { font-family: system-ui, sans-serif; background:#0b1120; color:#e2e8f0; margin:0; padding:32px; display:flex; justify-content:center; }\n"
            "    .card { width:100%; max-width:620px; background:#111827; border:1px solid #38bdf844; border-radius:14px; padding:24px; box-shadow:0 12px 32px #0008; }\n"
            "    h1 { margin:0 0 6px; font-size:1.5rem; }\n"
            "    .sub { color:#94a3b8; font-size:0.86rem; margin-bottom:18px; }\n"
            "    form { display:flex; gap:8px; margin-bottom:18px; }\n"
            "    input { flex:1; padding:10px 12px; border-radius:8px; border:1px solid #334155; background:#0f172a; color:#f8fafc; }\n"
            "    button { padding:10px 16px; border-radius:8px; border:none; background:#0ea5e9; color:#fff; font-weight:600; cursor:pointer; }\n"
            "    ul { list-style:none; padding:0; margin:0; display:flex; flex-direction:column; gap:8px; }\n"
            "    li { display:flex; align-items:center; justify-content:space-between; background:#0f172a; border:1px solid #1e293b; border-radius:8px; padding:10px 12px; }\n"
            "    .done { text-decoration:line-through; color:#64748b; }\n"
            "    .actions { display:flex; gap:6px; }\n"
            "    .btn-sm { padding:5px 9px; font-size:0.76rem; background:#334155; }\n"
            "  </style>\n</head>\n<body>\n"
            "  <main class='card'>\n"
            f"    <h1>{project_name}</h1>\n"
            "    <p class='sub'>Built by NEXUS &amp; the Project Elysium AI Dev Team (UI by Riya • API by Omar)</p>\n"
            "    <form id='add-form'>\n"
            "      <input id='title' type='text' placeholder='Add a new item...' required />\n"
            "      <button type='submit'>Add</button>\n"
            "    </form>\n"
            "    <ul id='list'></ul>\n"
            "  </main>\n"
            "  <script>\n"
            f"    const API = '/api/{route}';\n"
            "    async function load() {\n"
            "      const res = await fetch(API);\n"
            "      const data = await res.json();\n"
            "      const list = document.getElementById('list');\n"
            "      list.innerHTML = '';\n"
            "      (data.items || []).forEach((item) => {\n"
            "        const li = document.createElement('li');\n"
            "        const span = document.createElement('span');\n"
            "        span.textContent = item.title;\n"
            "        if (item.done) span.className = 'done';\n"
            "        const actions = document.createElement('div');\n"
            "        actions.className = 'actions';\n"
            "        const tog = document.createElement('button');\n"
            "        tog.className = 'btn-sm'; tog.textContent = item.done ? 'Undo' : 'Done';\n"
            "        tog.onclick = async () => { await fetch('/api/toggle', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ item_id: item.item_id }) }); load(); };\n"
            "        const del = document.createElement('button');\n"
            "        del.className = 'btn-sm'; del.textContent = 'Delete';\n"
            "        del.onclick = async () => { await fetch('/api/delete', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ item_id: item.item_id }) }); load(); };\n"
            "        actions.append(tog, del);\n"
            "        li.append(span, actions);\n"
            "        list.appendChild(li);\n"
            "      });\n"
            "    }\n"
            "    document.getElementById('add-form').addEventListener('submit', async (e) => {\n"
            "      e.preventDefault();\n"
            "      const input = document.getElementById('title');\n"
            "      await fetch(API, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ title: input.value }) });\n"
            "      input.value = ''; load();\n"
            "    });\n"
            "    load();\n"
            "  </script>\n</body>\n</html>\n"
        )

    @staticmethod
    def _template_snake_game_html(project_name: str) -> str:
        return (
            "<!DOCTYPE html>\n<html lang='en'>\n<head>\n"
            "  <meta charset='UTF-8' />\n"
            f"  <title>{project_name}</title>\n"
            "  <style>\n"
            "    body { margin:0; background:#070b14; color:#e2e8f0; font-family:system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; justify-content:center; height:100vh; gap:12px; }\n"
            "    canvas { background:#0f172a; border:2px solid #38bdf8; border-radius:10px; box-shadow:0 0 28px #38bdf844; }\n"
            "    .hud { display:flex; gap:18px; font-weight:700; }\n"
            "    button { padding:6px 14px; border-radius:8px; border:none; background:#0ea5e9; color:#fff; font-weight:600; cursor:pointer; }\n"
            "  </style>\n</head>\n<body>\n"
            f"  <h2>{project_name}</h2>\n"
            "  <div class='hud'><span>Score: <span id='score'>0</span></span><button id='restart'>Restart</button></div>\n"
            "  <canvas id='game' width='400' height='400'></canvas>\n"
            "  <small>Use Arrow Keys or WASD to play • Built by Dev (Game Developer) &amp; NEXUS</small>\n"
            "  <script>\n"
            "    const canvas = document.getElementById('game'), ctx = canvas.getContext('2d');\n"
            "    const GRID = 20, CELL = 20;\n"
            "    let snake, dir, food, score, alive;\n"
            "    function reset() {\n"
            "      snake = [{x:10,y:10},{x:9,y:10},{x:8,y:10}];\n"
            "      dir = {x:1,y:0}; score = 0; alive = true; spawnFood();\n"
            "      document.getElementById('score').textContent = '0';\n"
            "    }\n"
            "    function spawnFood() { food = { x: Math.floor(Math.random()*GRID), y: Math.floor(Math.random()*GRID) }; }\n"
            "    window.addEventListener('keydown', (e) => {\n"
            "      if ((e.key==='ArrowUp'||e.key==='w') && dir.y===0) dir={x:0,y:-1};\n"
            "      if ((e.key==='ArrowDown'||e.key==='s') && dir.y===0) dir={x:0,y:1};\n"
            "      if ((e.key==='ArrowLeft'||e.key==='a') && dir.x===0) dir={x:-1,y:0};\n"
            "      if ((e.key==='ArrowRight'||e.key==='d') && dir.x===0) dir={x:1,y:0};\n"
            "    });\n"
            "    document.getElementById('restart').onclick = reset;\n"
            "    function tick() {\n"
            "      if (alive) {\n"
            "        const head = { x: snake[0].x + dir.x, y: snake[0].y + dir.y };\n"
            "        if (head.x<0||head.x>=GRID||head.y<0||head.y>=GRID||snake.some(s=>s.x===head.x&&s.y===head.y)) { alive=false; }\n"
            "        else {\n"
            "          snake.unshift(head);\n"
            "          if (head.x===food.x && head.y===food.y) { score++; document.getElementById('score').textContent=score; spawnFood(); }\n"
            "          else snake.pop();\n"
            "        }\n"
            "      }\n"
            "      ctx.fillStyle='#0f172a'; ctx.fillRect(0,0,400,400);\n"
            "      ctx.fillStyle='#f43f5e'; ctx.fillRect(food.x*CELL+2, food.y*CELL+2, CELL-4, CELL-4);\n"
            "      ctx.fillStyle='#38bdf8'; snake.forEach((s,i)=>{ ctx.globalAlpha=i===0?1:0.78; ctx.fillRect(s.x*CELL+1, s.y*CELL+1, CELL-2, CELL-2); });\n"
            "      ctx.globalAlpha=1;\n"
            "      if (!alive) { ctx.fillStyle='#f8fafc'; ctx.font='bold 24px system-ui'; ctx.fillText('Game Over — Click Restart', 52, 204); }\n"
            "    }\n"
            "    reset(); setInterval(tick, 120);\n"
            "  </script>\n</body>\n</html>\n"
        )

    @staticmethod
    def _template_tests(project_name: str, slug: str) -> str:
        return (
            f'"""Automated QA suite for {project_name} (by Kiran — QA Tester)."""\n\n'
            "import sys\n"
            "from pathlib import Path\n\n"
            "import pytest\n\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n"
            "from app.service import AppService\n\n\n"
            "def test_crud_and_persistence(tmp_path):\n"
            f"    svc = AppService(tmp_path / '{slug}.json')\n"
            "    created = svc.add('First item', 'notes')\n"
            "    assert created['title'] == 'First item'\n"
            "    assert created['done'] is False\n\n"
            "    toggled = svc.toggle(created['item_id'])\n"
            "    assert toggled['done'] is True\n\n"
            f"    reloaded = AppService(tmp_path / '{slug}.json')\n"
            "    assert len(reloaded.list_all()) == 1\n\n"
            "    reloaded.delete(created['item_id'])\n"
            "    assert reloaded.list_all() == []\n\n\n"
            "def test_validation_and_missing_id():\n"
            "    svc = AppService()\n"
            "    with pytest.raises(ValueError):\n"
            "        svc.add('   ')\n"
            "    with pytest.raises(KeyError):\n"
            "        svc.toggle('MISSING-999')\n"
        )
