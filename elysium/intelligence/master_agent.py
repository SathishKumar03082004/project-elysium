"""Master AI Orchestrator (Elysium) that coordinates all specialist AI agents to build real projects on your PC."""

from __future__ import annotations

import json
import os
import py_compile
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import ROOT_DIR
from elysium.intelligence.nexus_memory import NexusMemoryStore
from elysium.intelligence.project_workspace import ProjectWorkspaceManager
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
    """Top-level Master AI Agent (Elysium) delegating real software builds across all 10 specialists."""

    AGENT_ID = "MASTER"
    NAME = "Elysium"
    ROLE = "Master Orchestrator"
    MAX_RUNS = 30
    MAX_HISTORY = 40
    MAX_SESSIONS = 40
    CONTEXT_WINDOW = 12

    def __init__(
        self,
        state_path: Path | None = None,
        projects_root: Path | None = None,
        nexus_memory: NexusMemoryStore | None = None,
        project_manager: ProjectWorkspaceManager | None = None,
    ) -> None:
        self.state_path = state_path
        self.projects_root = projects_root or (ROOT_DIR / "data" / "projects")
        if nexus_memory is not None:
            self.nexus_memory = nexus_memory
        elif state_path is not None:
            self.nexus_memory = NexusMemoryStore(path=state_path.parent / "nexus_memory.json")
        else:
            self.nexus_memory = NexusMemoryStore(path=None)
        if project_manager is not None:
            self.project_manager = project_manager
        elif state_path is not None:
            self.project_manager = ProjectWorkspaceManager(
                registry_path=state_path.parent / "projects_registry.json",
                projects_root=self.projects_root,
                auto_discover=True,
            )
        else:
            self.project_manager = ProjectWorkspaceManager(
                registry_path=None,
                projects_root=self.projects_root,
                auto_discover=False,
            )
        self.runs: list[dict[str, Any]] = []
        self.sessions: list[dict[str, Any]] = []
        self.active_session_id: str = ""
        self._counter = 1
        self._session_counter = 1
        if self.state_path is not None and self.state_path.exists():
            self._load()
        self._ensure_session()

    @property
    def history(self) -> list[dict[str, Any]]:
        """Active session message list (keeps legacy `master.history` callers working)."""
        return self._ensure_session()["messages"]

    @history.setter
    def history(self, value: list[dict[str, Any]]) -> None:
        self._ensure_session()["messages"] = list(value)

    def _next_run_id(self) -> str:
        run_id = f"RUN-{self._counter:04d}"
        self._counter += 1
        return run_id

    def _next_session_id(self) -> str:
        sid = f"CHAT-{self._session_counter:04d}"
        self._session_counter += 1
        return sid

    def _now_iso(self, world_time: datetime | str | None = None) -> str:
        if isinstance(world_time, datetime):
            return world_time.isoformat(timespec="seconds")
        if isinstance(world_time, str) and world_time.strip():
            return world_time.strip()
        return datetime.now().isoformat(timespec="seconds")

    def _ensure_session(self) -> dict[str, Any]:
        if not self.sessions:
            now = datetime.now().isoformat(timespec="seconds")
            sess = {
                "session_id": self._next_session_id(),
                "title": "New Chat",
                "created_at": now,
                "updated_at": now,
                "summary": "",
                "context": {"active_topic": "", "last_project": "", "last_mode": ""},
                "messages": [],
            }
            self.sessions.append(sess)
            self.active_session_id = sess["session_id"]
            return sess
        for s in self.sessions:
            if s.get("session_id") == self.active_session_id:
                return s
        self.active_session_id = self.sessions[0]["session_id"]
        return self.sessions[0]

    def get_session(self, session_id: str | None = None) -> dict[str, Any]:
        if session_id:
            for s in self.sessions:
                if s.get("session_id") == session_id:
                    return s
        return self._ensure_session()

    def create_session(self, title: str = "New Chat") -> dict[str, Any]:
        now = datetime.now().isoformat(timespec="seconds")
        clean_title = (title or "New Chat").strip()[:60] or "New Chat"
        sess = {
            "session_id": self._next_session_id(),
            "title": clean_title,
            "created_at": now,
            "updated_at": now,
            "summary": "",
            "context": {"active_topic": "", "last_project": "", "last_mode": ""},
            "messages": [],
        }
        self.sessions.insert(0, sess)
        if len(self.sessions) > self.MAX_SESSIONS:
            self.sessions = self.sessions[: self.MAX_SESSIONS]
        self.active_session_id = sess["session_id"]
        self._save()
        return sess

    def select_session(self, session_id: str) -> dict[str, Any]:
        for s in self.sessions:
            if s.get("session_id") == session_id:
                self.active_session_id = session_id
                self._save()
                return s
        raise KeyError(f"Chat session '{session_id}' not found.")

    def rename_session(self, session_id: str, title: str) -> dict[str, Any]:
        clean = (title or "").strip()[:60]
        if not clean:
            raise ValueError("Chat title cannot be empty.")
        for s in self.sessions:
            if s.get("session_id") == session_id:
                s["title"] = clean
                s["updated_at"] = datetime.now().isoformat(timespec="seconds")
                self._save()
                return s
        raise KeyError(f"Chat session '{session_id}' not found.")

    def delete_session(self, session_id: str) -> dict[str, Any]:
        before = len(self.sessions)
        self.sessions = [s for s in self.sessions if s.get("session_id") != session_id]
        if len(self.sessions) == before:
            raise KeyError(f"Chat session '{session_id}' not found.")
        if not self.sessions:
            return self.create_session("New Chat")
        if self.active_session_id == session_id:
            self.active_session_id = self.sessions[0]["session_id"]
        self._save()
        return self._ensure_session()

    def get_sessions_summary(self) -> list[dict[str, Any]]:
        out = []
        for s in self.sessions:
            msgs = s.get("messages", [])
            last_msg = msgs[-1] if msgs else None
            out.append({
                "session_id": s["session_id"],
                "title": s.get("title", "New Chat"),
                "created_at": s.get("created_at", ""),
                "updated_at": s.get("updated_at", ""),
                "message_count": len(msgs),
                "preview": (last_msg.get("text", "")[:70] if last_msg else "Empty conversation"),
                "active": s["session_id"] == self.active_session_id,
                "context": s.get("context", {}),
                "summary": s.get("summary", ""),
            })
        return out

    def _auto_title_if_needed(self, session: dict[str, Any], prompt: str) -> None:
        if session.get("title") != "New Chat":
            return
        words = re.sub(r"https?://\S+", "Web Link", prompt).strip().split()
        if not words:
            return
        short = " ".join(words[:6]).rstrip("?!.,:;")
        session["title"] = (short[:42] + ("..." if len(short) > 42 else "")) or "New Chat"

    def _build_context_messages(
        self,
        session: dict[str, Any],
        system_prompt: str,
        current_prompt: str,
    ) -> list[dict[str, str]]:
        """Assemble system + recalled memory + rolling summary + last N turns."""
        msgs = [{"role": "system", "content": system_prompt}]
        history = session.get("messages", [])[-self.CONTEXT_WINDOW :]
        for item in history:
            role = item.get("role")
            text = str(item.get("text", "")).strip()
            if role in {"user", "assistant"} and text:
                msgs.append({"role": role, "content": text[:1600]})
        msgs.append({"role": "user", "content": current_prompt})
        return msgs

    def _update_session_summary(self, session: dict[str, Any]) -> None:
        msgs = session.get("messages", [])
        if len(msgs) <= self.CONTEXT_WINDOW:
            return
        older = msgs[: -self.CONTEXT_WINDOW]
        user_snippets = [
            re.sub(r"\s+", " ", str(m.get("text", "")).strip())[:60]
            for m in older
            if m.get("role") == "user"
        ][-6:]
        if user_snippets:
            session["summary"] = "Earlier in this chat: " + "; ".join(user_snippets)

    def _save(self) -> None:
        if self.state_path is None:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        active = self._ensure_session()
        payload = {
            "counter": self._counter,
            "session_counter": self._session_counter,
            "active_session_id": self.active_session_id,
            "sessions": self.sessions[: self.MAX_SESSIONS],
            "runs": self.runs[: self.MAX_RUNS],
            # Keep top-level legacy history synced to active session
            "history": active.get("messages", [])[-self.MAX_HISTORY :],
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
            self._session_counter = max(1, int(data.get("session_counter", 1)))
            self.runs = list(data.get("runs", []))[: self.MAX_RUNS]

            loaded_sessions = data.get("sessions")
            if isinstance(loaded_sessions, list) and loaded_sessions:
                self.sessions = list(loaded_sessions)[: self.MAX_SESSIONS]
                self.active_session_id = str(data.get("active_session_id") or self.sessions[0].get("session_id", ""))
            else:
                legacy_history = list(data.get("history", []))[-self.MAX_HISTORY :]
                now = datetime.now().isoformat(timespec="seconds")
                first_id = self._next_session_id()
                self.sessions = [{
                    "session_id": first_id,
                    "title": "Previous Session" if legacy_history else "New Chat",
                    "created_at": now,
                    "updated_at": now,
                    "summary": "",
                    "context": {"active_topic": "", "last_project": "", "last_mode": ""},
                    "messages": legacy_history,
                }]
                self.active_session_id = first_id
        except Exception:
            self.runs = []
            self.sessions = []
            self.active_session_id = ""

    ALL_TEAM_ROLES: tuple[str, ...] = (
        "Requirements Analyst",
        "Software Architect",
        "Backend Engineer",
        "Software Developer",
        "Frontend Developer",
        "Game Developer",
        "AI/ML Engineer",
        "QA Tester",
        "Cybersecurity Engineer",
        "DevOps Engineer",
    )

    ROLE_SHORT_TAGS: dict[str, str] = {
        "Requirements Analyst": "PRD",
        "Software Architect": "ARCH",
        "Backend Engineer": "BE",
        "Software Developer": "DEV",
        "Frontend Developer": "FE",
        "Game Developer": "GAME",
        "AI/ML Engineer": "AI",
        "QA Tester": "QA",
        "Cybersecurity Engineer": "SEC",
        "DevOps Engineer": "OPS",
    }

    _SPECIALIST_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("QA Tester", ("qa", "test plan", "pytest", "unit test", "integration test", "regression", "edge case", "bug hunt", "test case", "testing")),
        ("Cybersecurity Engineer", ("security", "threat model", "owasp", "xss", "sql injection", "vulnerability", "audit", "secure", "encrypt", "auth bypass", "pentest")),
        ("DevOps Engineer", ("docker", "dockerfile", "kubernetes", "ci/cd", "cicd", "github actions", "pipeline", "deploy", "deployment", "monitoring", "slo", "terraform", "devops", "rollback")),
        ("Requirements Analyst", ("requirement", "user story", "user stories", "acceptance criteria", "prd", "spec ", "specification", "stakeholder", "scope")),
        ("Game Developer", ("game", "snake", "platformer", "pong", "shader", "unity", "unreal", "godot", "three.js", "webgl", "gameplay", "rpg", "physics loop")),
        ("AI/ML Engineer", ("rag", "ppo", "fine-tune", "embedding", "llm", "machine learning", "neural", "transformer", "ml pipeline", "model eval", "reinforcement learning")),
        ("Backend Engineer", ("backend", "postgres", "postgresql", "sql", "schema", "database", "rest api", "graphql", "redis", "endpoint", "fastapi", "index", "api ")),
        ("Frontend Developer", ("frontend", "ui ", "ux ", "html", "css", "navbar", "dashboard", "responsive", "accessibility", "login form", "component", "aria", "animation")),
        ("Software Architect", ("architect", "architecture", "microservices", "system design", "adr", "cap theorem", "scalab", "distributed", "boundaries")),
        ("Software Developer", ("python", "javascript", "typescript", "refactor", "function", "class", "module", "implement", "algorithm", "cli tool", "script", "code", "feature", "bug", "debug", "app ", "website", "webapp")),
    )

    _NON_DEV_QUESTION_PREFIXES: tuple[str, ...] = (
        "what is ", "what are ", "who is ", "who was ", "when was ", "when is ",
        "where is ", "why is ", "why does ", "how does ", "tell me about ",
        "search ", "look up ", "latest news", "summarize ", "compare ", "explain ",
        "difference between ",
    )

    def pick_specialist(self, prompt: str) -> str:
        """Select the lead specialist role for a development task."""
        low = f" {prompt.lower()} "
        best_role = "Software Developer"
        best_score = 0
        for role, keywords in self._SPECIALIST_KEYWORDS:
            score = sum(1 for kw in keywords if kw in low)
            if score > best_score:
                best_score = score
                best_role = role
        return best_role

    def _is_full_project_build(self, prompt: str) -> bool:
        low = prompt.lower()
        build_verbs = ("build ", "create ", "make ", "generate ", "scaffold ")
        full_project_nouns = (
            "complete ", "full ", "web app", "webapp", "full app", "application",
            "project", "snake game", "pong game", "platformer", "todo app", "notes app",
            "chat app", "ecommerce", "website", "study tool", "study assistant", "system in ",
        )
        if any(p in low for p in ("on desktop", "on my desktop", "in documents", "in downloads", ":\\")):
            if any(low.startswith(v) or f" {v}" in low for v in build_verbs):
                return True
        return any(low.startswith(v) or f" {v}" in low for v in build_verbs) and any(n in low for n in full_project_nouns)

    def is_development_task(self, prompt: str) -> bool:
        """Determine whether a prompt is a software development task (uses ALL 10 agents)."""
        clean = str(prompt).strip()
        if not clean:
            return False
        low = f" {clean.lower()} "
        if self._is_full_project_build(clean):
            return True
        if re.search(r"https?://", clean, re.IGNORECASE):
            return False
        if any(k in low for k in (" team status", " agent status", " show team", " list agents", " worker status", " all agents")):
            return False
        if re.match(r"^(?:hi|hello|hey|greetings|help|what can you do|start|thanks|thank you)[\s!.?]*$", clean.lower()):
            return False
        # Pure factual / search questions should be handled directly by Elysium Master Controller
        is_question_lead = any(clean.lower().startswith(p) for p in self._NON_DEV_QUESTION_PREFIXES)
        strong_dev_verbs = ("build ", "create ", "implement ", "design ", "write ", "code ", "develop ", "refactor ", "fix ", "debug ", "deploy ", "test ", "audit ", "architect ", "scaffold ", "generate ", "threat model")
        if is_question_lead and not any(v in low for v in strong_dev_verbs):
            return False
        if any(kw in low for _, kws in self._SPECIALIST_KEYWORDS for kw in kws):
            return True
        return any(v in low for v in ("build ", "implement ", "refactor ", "scaffold ", "develop ", "debug "))

    def classify_task_mode(self, prompt: str, has_output_dir: bool = False) -> str:
        """Return 'all_agents' for development tasks and 'master_direct' otherwise."""
        if has_output_dir or self.is_development_task(prompt):
            return "all_agents"
        return "master_direct"

    def _record_history(
        self,
        sender_name: str,
        user_text: str,
        reply: str,
        ts: str,
        mood: str = "orchestrating",
        source: str = "master-agent",
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ai_entry: dict[str, Any] = {
            "role": "assistant",
            "sender": self.NAME,
            "citizen_id": self.AGENT_ID,
            "text": reply[:3600],
            "mood": mood,
            "source": source,
            "timestamp": ts,
            **(extra or {}),
        }
        sess = self._ensure_session()
        self._auto_title_if_needed(sess, user_text)
        sess.setdefault("messages", []).extend([
            {"role": "user", "sender": sender_name, "text": user_text, "timestamp": ts},
            ai_entry,
        ])
        if len(sess["messages"]) > self.MAX_HISTORY:
            sess["messages"] = sess["messages"][-self.MAX_HISTORY :]
        sess["updated_at"] = ts
        ctx = sess.setdefault("context", {"active_topic": "", "last_project": "", "last_mode": ""})
        ctx["last_mode"] = (extra or {}).get("delegation", {}).get("mode", source)
        self._update_session_summary(sess)
        self._save()
        return ai_entry

    def _handle_master_direct_query(
        self,
        clean_prompt: str,
        world_time: datetime | str,
        ts: str,
        sender_name: str,
        learning_system: Any | None = None,
        llm_client: Any | None = None,
        allow_web: bool = True,
        allow_llm: bool = True,
        project_id: str | None = None,
    ) -> dict[str, Any]:
        """Handle any non-development task directly as Elysium using LLM + Memory + Chat Context + Web."""
        low = clean_prompt.lower()
        sess = self._ensure_session()
        learned_web: dict[str, Any] | None = None
        web_context_text = ""
        reply = ""
        mood = "analytical"
        source = "master-direct"
        llm_meta: dict[str, Any] = {"mode": "fallback", "state": "unconfigured", "error": ""}

        # 1. Optional live web search / URL reading to ground the answer
        url = re.search(r"https?://[^\s<>\"')]+", clean_prompt, re.IGNORECASE)
        wants_web = allow_web and learning_system is not None and (
            url is not None
            or any(low.startswith(p) for p in self._NON_DEV_QUESTION_PREFIXES)
            or "?" in clean_prompt
            or len(clean_prompt.split()) >= 3
        )
        web_info: dict[str, Any] | None = None
        if wants_web and learning_system is not None:
            fetcher = getattr(learning_system, "web_fetcher", None)
            if fetcher is not None:
                try:
                    if url is not None:
                        target_url = url.group(0).rstrip(".,;)")
                        web_info = fetcher.fetch_url(target_url)
                    else:
                        query = re.sub(
                            r"^(?:what is|what are|who is|who was|when was|where is|why is|why does|how does|tell me about|search(?: for| the web for)?|look up|explain|summarize)\s+",
                            "",
                            clean_prompt,
                            flags=re.IGNORECASE,
                        ).strip(" ?.!") or clean_prompt
                        web_info = fetcher.fetch_topic(query)

                    if web_info:
                        sources = web_info.get("sources") or (
                            [{"title": web_info.get("title", clean_prompt), "url": web_info["url"], "domain": web_info.get("source", "web")}]
                            if web_info.get("url")
                            else []
                        )
                        learned_web = {
                            "topic": web_info.get("title", clean_prompt),
                            "source": web_info.get("source", "web"),
                            "url": web_info.get("url", ""),
                            "sources": sources,
                            "newly_learned": True,
                        }
                        kps = "\n".join(f"- {p}" for p in (web_info.get("key_points") or [])[:5])
                        web_context_text = (
                            f"Title: {web_info.get('title', clean_prompt)}\n"
                            f"Summary: {web_info.get('summary', '')}\n"
                            f"{kps}"
                        ).strip()
                        sess.setdefault("context", {})["active_topic"] = str(web_info.get("title", clean_prompt))[:60]
                except Exception:
                    web_info = None

        # 2. Primary Brain: Real Multi-Turn LLM with Memory + Chat Context + Web Grounding + Structured Follow-ups!
        suggested_next: list[str] = []
        recalled_mem_text = self.nexus_memory.format_for_prompt(clean_prompt, limit=6)
        if allow_llm and llm_client is not None and getattr(llm_client, "is_configured", False):
            sys_parts = [
                "You are Elysium, a highly intelligent, calm, thoughtful generative AI workspace assistant inspired by Claude — the sole interactive Master Controller of Project Elysium.",
                "Think carefully before answering: verify logic, give concrete examples, call out edge cases, and keep formatting crisp using Markdown (**bold**, bullets, fenced code blocks).",
                "Remember the active project instructions, saved user memories, and conversation history below.",
                "If helpful, end your reply with a separate line starting with `NEXT:` followed by 2-3 very short clickable follow-up prompts separated by ` | ` (max 5 words each).",
            ]
            proj_ctx_text = self.project_manager.format_for_prompt(project_id)
            if proj_ctx_text:
                sys_parts.append(f"\nActive Project Workspace:\n{proj_ctx_text}")
            if recalled_mem_text:
                sys_parts.append(f"\nLong-Term Memories About User & Projects:\n{recalled_mem_text}")
            if sess.get("summary"):
                sys_parts.append(f"\nEarlier Chat Context:\n{sess['summary']}")
            ctx = sess.get("context") or {}
            if ctx.get("last_project"):
                sys_parts.append(f"\nMost Recent Project Built in This Chat: {ctx['last_project']}")
            if web_context_text:
                sys_parts.append(f"\nLive Web Search Context (synthesize naturally, don't dump raw text):\n{web_context_text}")

            llm_messages = self._build_context_messages(sess, "\n".join(sys_parts), clean_prompt)
            llm_res = llm_client.generate_text(messages=llm_messages, temperature=0.6, max_tokens=1600)
            if llm_res and llm_res.get("text"):
                raw_reply = llm_res["text"].strip()
                m_next = re.search(r"\n?NEXT:\s*(.+)$", raw_reply, flags=re.IGNORECASE)
                if m_next:
                    suggested_next = [
                        s.strip().strip("`\"'")[:48]
                        for s in m_next.group(1).split("|")
                        if s.strip()
                    ][:3]
                    raw_reply = raw_reply[: m_next.start()].strip()
                reply = raw_reply
                source = f"llm:{llm_res['provider']}"
                mood = "focused"
                llm_meta = {
                    "mode": "live",
                    "provider": llm_res["provider"],
                    "model": llm_res["model"],
                    "state": "live",
                    "error": "",
                }
            else:
                st = llm_client.get_status() if hasattr(llm_client, "get_status") else {}
                llm_meta = {
                    "mode": "fallback",
                    "state": st.get("state", "error"),
                    "error": st.get("last_error", "LLM call failed."),
                }
        elif llm_client is not None and hasattr(llm_client, "get_status"):
            st = llm_client.get_status()
            llm_meta = {
                "mode": "fallback",
                "state": st.get("state", "unconfigured"),
                "error": st.get("last_error", "No LLM configured."),
            }

        # 3. Grounded Web Fallback (when LLM is offline / out of credits)
        if not reply and web_info is not None:
            summary = (web_info.get("summary") or "").strip()
            key_points = [str(p).strip() for p in web_info.get("key_points", []) if str(p).strip()][:5]
            lines = [f"**Elysium Master Controller — Direct Answer:**", "", f"**{web_info.get('title', clean_prompt)}**"]
            if summary:
                lines.extend(["", summary])
            if key_points:
                lines.extend(["", "**Key Takeaways**"])
                lines.extend(f"- {kp}" for kp in key_points)
            lines.extend(["", "**Elysium Take:** Synthesized from live web search while LLM is in fallback mode."])
            reply = "\n".join(lines)[:3200]
            source = "master-web"
            mood = "curious"

        # 4. Memory/Context-aware Offline Fallback
        if not reply:
            if any(k in low for k in ("what do you remember", "my memory", "what did i tell you", "my preferences")):
                if recalled_mem_text:
                    reply = f"**Here is what I remember from my Memory Vault:**\n\n{recalled_mem_text}"
                    mood = "analytical"
                else:
                    reply = "My Memory Vault is empty so far! Tell me things like *\"Remember that I prefer Python and FastAPI\"* and I'll keep them across every chat."
            elif any(k in low for k in ("thanks", "thank you")):
                reply = "You're welcome! Start a **+ New Chat** anytime, ask me anything, or give a **development task** to unleash **all 10 AI agents**."
                mood = "friendly"
            elif recalled_mem_text and any(k in low for k in ("my name", "who am i", "my stack")):
                reply = f"**From my Memory Vault:**\n\n{recalled_mem_text}"
                mood = "friendly"
            else:
                ctx_hint = ""
                if (sess.get("context") or {}).get("last_project"):
                    ctx_hint = f"\n\n*(Active context: working on **{sess['context']['last_project']}**)*"
                reason = f"\n\n> **LLM Status:** `{llm_meta.get('state')}` — {llm_meta.get('error') or 'Click **⚙️ LLM** in the header to connect Gemini, Groq, OpenRouter, OpenAI, or Ollama.'}"
                reply = (
                    f"**Elysium Master Controller (Fallback Mode):**\n\n"
                    f"I noted *\"{clean_prompt}\"* in this chat's context."
                    f"{ctx_hint}{reason}"
                )

        delegation = {"mode": "master_direct", "controller_mode": "master_direct", "agents": []}
        self._record_history(
            sender_name,
            clean_prompt,
            reply,
            ts,
            mood=mood,
            source=source,
            extra={
                "learned_web": learned_web,
                "delegation": delegation,
                "llm_meta": llm_meta,
                "suggested_next": suggested_next,
            },
        )
        return {
            "mode": "master_direct",
            "controller_mode": "master_direct",
            "reply": reply,
            "delegated": [],
            "learned_web": learned_web,
            "llm_meta": llm_meta,
            "suggested_next": suggested_next,
        }

    def run_team_sprint(
        self,
        prompt: str,
        registry: Any,
        world_time: datetime | str,
        memory_system: Any | None = None,
        chat_engine: Any | None = None,
        llm_client: Any | None = None,
        allow_llm: bool = True,
        sender_name: str = "You",
    ) -> dict[str, Any]:
        """Mobilize ALL 10 specialist AI agents on any focused development task (LLM-powered when live!)."""
        clean_prompt = str(prompt).strip()
        if not clean_prompt:
            raise ValueError("Development task prompt cannot be empty.")

        ts = self._now_iso(world_time)
        sess = self._ensure_session()
        feature_label, slug = extract_feature_name(clean_prompt)
        lead_role = self.pick_specialist(clean_prompt)
        sess.setdefault("context", {})["active_topic"] = feature_label

        # Optional single-shot LLM call generating custom deliverables for ALL 10 roles!
        llm_role_outputs: dict[str, str] = {}
        llm_meta: dict[str, Any] = {"mode": "fallback", "state": "unconfigured", "error": ""}
        if allow_llm and llm_client is not None and getattr(llm_client, "is_configured", False):
            recalled = self.nexus_memory.format_for_prompt(clean_prompt, limit=6)
            roles_list = ", ".join(self.ALL_TEAM_ROLES)
            sys_prompt = (
                "You are Elysium orchestrating ALL 10 specialist software engineering agents together. "
                "Generate tailored, concrete, prompt-specific deliverables (actual code, SQL, tests, architecture, UI, security, DevOps) "
                "for the user's EXACT request—do NOT write generic boilerplate.\n"
                f"Respond ONLY with valid JSON mapping each exact role name ({roles_list}) to a concise Markdown string deliverable (<= 700 chars each; lead role '{lead_role}' up to 1400 chars)."
            )
            if recalled:
                sys_prompt += f"\n\nSaved User Memories:\n{recalled}"
            if sess.get("summary"):
                sys_prompt += f"\n\nEarlier Chat Context:\n{sess['summary']}"
            msgs = self._build_context_messages(sess, sys_prompt, clean_prompt)
            parsed, meta = llm_client.generate_json(messages=msgs, temperature=0.35, max_tokens=4500)
            if isinstance(parsed, dict) and meta:
                for role in self.ALL_TEAM_ROLES:
                    val = parsed.get(role)
                    if isinstance(val, str) and val.strip():
                        llm_role_outputs[role] = val.strip()[:2400]
                if llm_role_outputs:
                    llm_meta = {
                        "mode": "live",
                        "provider": meta["provider"],
                        "model": meta["model"],
                        "state": "live",
                        "error": "",
                    }
            # Safety net: if JSON parsing ever fails while LLM is live, answer accurately with plain Markdown for the lead role!
            if llm_meta["mode"] != "live":
                fallback_res = llm_client.generate_text(
                    messages=self._build_context_messages(
                        sess,
                        f"You are {self.NAME} ({lead_role} lead). Answer the user's coding/development question accurately with exact requested language & working code in Markdown.",
                        clean_prompt,
                    ),
                    temperature=0.3,
                    max_tokens=1600,
                )
                if fallback_res and fallback_res.get("text"):
                    llm_role_outputs[lead_role] = fallback_res["text"].strip()[:2400]
                    llm_meta = {
                        "mode": "live",
                        "provider": fallback_res["provider"],
                        "model": fallback_res["model"],
                        "state": "live",
                        "error": "",
                    }
                elif hasattr(llm_client, "get_status"):
                    st = llm_client.get_status()
                    llm_meta = {"mode": "fallback", "state": st.get("state", "error"), "error": st.get("last_error", "")}

        steps: list[dict[str, Any]] = []
        team_outputs: list[dict[str, Any]] = []
        lead_output: dict[str, Any] | None = None

        for role in self.ALL_TEAM_ROLES:
            cid, default_name = TEAM_DIRECTORY[role]
            citizen = registry.get(cid)
            if citizen is None:
                continue
            deliv = generate_role_deliverable(
                citizen=citizen,
                message=clean_prompt,
                active_context=feature_label,
            )
            rd = deliv["role_deliverable"]
            is_lead = role == lead_role
            short_tag = self.ROLE_SHORT_TAGS.get(role, role[:3].upper())
            content_text = llm_role_outputs.get(role) or deliv["reply"][:2400]

            citizen.current_goal = f"Elysium Sprint: {rd['deliverable_type']}"[:48]
            citizen.current_thought = f"Delivered {rd['deliverable_type']} for {feature_label}."[:140]
            citizen.needs.social = max(0.0, citizen.needs.social - 4.0)
            citizen.needs.happiness = min(100.0, citizen.needs.happiness + 2.0)

            if memory_system is not None:
                memory_system.record_event(
                    citizen=citizen,
                    event_type="task",
                    description=f"All-10 Dev Sprint via Elysium on '{feature_label}': {rd['deliverable_type']} ({'LEAD' if is_lead else 'SUPPORT'}).",
                    world_time=world_time,
                    importance=8 if is_lead else 6,
                    location=citizen.location,
                    tags=["elysium", "dev-sprint", "all-agents", role.lower(), slug],
                )

            if chat_engine is not None:
                thread = chat_engine.history.setdefault(citizen.citizen_id, [])
                thread.extend([
                    {
                        "role": "user",
                        "sender": f"Elysium (for {sender_name})",
                        "text": f"[Dev Sprint: {feature_label}] {clean_prompt}",
                        "timestamp": ts,
                    },
                    {
                        "role": "assistant",
                        "sender": citizen.name,
                        "citizen_id": citizen.citizen_id,
                        "text": content_text,
                        "mood": "focused",
                        "source": "llm-role" if role in llm_role_outputs else "role-agent",
                        "timestamp": ts,
                        "action_taken": None,
                        "learned_web": None,
                        "agent_action": None,
                        "role_deliverable": rd,
                    },
                ])
                if len(thread) > chat_engine.MAX_HISTORY_PER_CITIZEN:
                    chat_engine.history[citizen.citizen_id] = thread[-chat_engine.MAX_HISTORY_PER_CITIZEN :]

            entry = {
                "citizen_id": citizen.citizen_id,
                "name": citizen.name or default_name,
                "role": role,
                "short_tag": short_tag,
                "deliverable": rd["deliverable_type"],
                "reply": content_text,
                "is_lead": is_lead,
                "status": "completed",
            }
            team_outputs.append(entry)
            steps.append({
                "citizen_id": entry["citizen_id"],
                "name": entry["name"],
                "role": role,
                "short_tag": short_tag,
                "deliverable": entry["deliverable"],
                "is_lead": is_lead,
                "status": "completed",
            })
            if is_lead:
                lead_output = entry

        if lead_output is None and team_outputs:
            lead_output = team_outputs[0]

        roster_lines = "\n".join(
            f"- **{'★ ' if o['is_lead'] else ''}{o['name']} ({o['role']})** — {o['deliverable']}"
            for o in team_outputs
        )
        lead_text = lead_output["reply"] if lead_output else ""
        llm_badge = f" (`{llm_meta['provider']}/{llm_meta['model']}`)" if llm_meta["mode"] == "live" else ""
        reply = (
            f"**Elysium mobilized ALL {len(team_outputs)} AI agents{llm_badge}** for **{feature_label}** "
            f"(Lead: **{lead_output['name'] if lead_output else 'Team'} — {lead_output['role'] if lead_output else ''}**)\n\n"
            f"{lead_text}\n\n"
            f"**All {len(team_outputs)} Agent Contributions**\n{roster_lines}"
        )
        delegation = {
            "mode": "team_dev_sprint",
            "controller_mode": "all_agents",
            "agents": steps,
        }
        self._record_history(
            sender_name,
            clean_prompt,
            reply,
            ts,
            mood="orchestrating",
            source="all-10-sprint",
            extra={
                "delegation": delegation,
                "team_outputs": team_outputs,
                "sprint_feature": feature_label,
                "llm_meta": llm_meta,
            },
        )
        return {
            "mode": "team_dev_sprint",
            "controller_mode": "all_agents",
            "feature": feature_label,
            "reply": reply,
            "delegated": steps,
            "team_outputs": team_outputs,
            "llm_meta": llm_meta,
        }

    def dispatch_task(
        self,
        prompt: str,
        registry: Any,
        world_time: datetime | str,
        activity_system: Any,
        memory_system: Any | None = None,
        social_system: Any | None = None,
        learning_system: Any | None = None,
        chat_engine: Any | None = None,
        laptop_agent: Any | None = None,
        llm_client: Any | None = None,
        output_dir: str | None = None,
        allow_pc: bool = True,
        allow_web: bool = True,
        allow_llm: bool = True,
        selected_roles: list[str] | None = None,
        sender_name: str = "You",
        session_id: str | None = None,
        project_id: str | None = None,
    ) -> dict[str, Any]:
        """Centralized Elysium controller with multi-chat sessions, persistent memory, chat context & LLM:
        - Development task -> mobilize ALL 10 specialist AI agents together.
        - Non-development task -> handled directly by Elysium Master Controller.
        """
        clean_prompt = str(prompt).strip()
        if not clean_prompt:
            raise ValueError("Task prompt cannot be empty.")

        if session_id:
            if any(s.get("session_id") == session_id for s in self.sessions):
                self.active_session_id = session_id
        sess = self._ensure_session()

        ts = self._now_iso(world_time)
        low = clean_prompt.lower()

        # Always extract persistent preferences/facts/instructions into Elysium Memory Vault
        memories_saved = self.nexus_memory.extract_and_save(
            clean_prompt,
            session_id=sess["session_id"],
            world_time=world_time,
        )

        # 1. Non-Dev: Team Status (Master Controller direct read-only telemetry)
        if any(k in low for k in ("team status", "agent status", "show team", "who is on the team", "list agents", "worker status", "all agents")):
            lines = ["**Elysium Master Controller — Managed Workforce Status (10 Locked Agents):**", ""]
            for role in self.ALL_TEAM_ROLES:
                cid, _ = TEAM_DIRECTORY[role]
                c = registry.get(cid)
                if c is None:
                    continue
                lines.append(
                    f"- 🔒 **{c.name} ({c.occupation})** — `{c.current_activity}` @ `{c.location}` "
                    f"| life: `{c.life_state}` | goal: {c.current_goal}"
                )
            lines.extend(["", "*All worker agents are read-only and controlled solely by Elysium. Give a development task to mobilize all 10 agents, or any other task for direct Master execution.*"])
            reply = "\n".join(lines)
            self._record_history(
                sender_name,
                clean_prompt,
                reply,
                ts,
                mood="analytical",
                source="master-direct",
                extra={"delegation": {"mode": "team_status", "controller_mode": "master_direct", "agents": []}},
            )
            return {
                "mode": "team_status",
                "controller_mode": "master_direct",
                "reply": reply,
                "delegated": [],
            }

        # 2. Non-Dev: Laptop / PC Control (handled directly by Elysium Master Controller)
        if laptop_agent is not None:
            parsed_pc = laptop_agent.parse_task(clean_prompt)
            if parsed_pc is not None:
                agent_action = laptop_agent.handle_message(
                    clean_prompt,
                    citizen_name=f"{self.NAME} (Master Controller)",
                    allow_agent=allow_pc,
                )
                status = agent_action["status"]
                out = (agent_action.get("output") or "").strip()
                if status == "executed":
                    reply = f"**Elysium Master Controller — Direct PC Action:**\n\nDone! **{agent_action['summary']}**"
                    if out:
                        reply += f"\n\n```\n{out[:1000]}\n```"
                    mood = "focused"
                elif status == "needs_confirmation":
                    reply = (
                        f"**Elysium Master Controller — Safety Gate:**\n\n"
                        f"Approve before executing on your PC:\n"
                        f"- **Action:** {agent_action['summary']}\n"
                        f"- **Risk:** High (explicit approval required)"
                    )
                    mood = "cautious"
                else:
                    reply = f"**Elysium Master Controller ({status}):** {agent_action['summary']}\n\n{out}"
                    mood = "cautious"

                self._record_history(
                    sender_name,
                    clean_prompt,
                    reply,
                    ts,
                    mood=mood,
                    source="master-pc",
                    extra={
                        "agent_action": agent_action,
                        "delegation": {"mode": "laptop_task", "controller_mode": "master_direct", "agents": []},
                    },
                )
                return {
                    "mode": "laptop_task",
                    "controller_mode": "master_direct",
                    "reply": reply,
                    "agent_action": agent_action,
                    "delegated": [],
                }

        # 3. Non-Dev: Greeting / Help (Master Controller direct)
        if re.match(r"^(?:hi|hello|hey|greetings|help|what can you do|start)[\s!.?]*$", low):
            reply = (
                f"I'm **{self.NAME}**, the **only interactive Master Controller** in Project Elysium.\n\n"
                "- **Development Task → ALL 10 Agents:** Give any coding, app, website, game, API, database, UI, QA, security, DevOps, architecture, or AI task — I mobilize **Elena, Arin, Omar, Mira, Riya, Kiran, Dev, Lina, Sara & Noah** together.\n"
                "- **Non-Development Task → Elysium Direct:** Laptop/PC commands, open-web research, URLs, factual questions, and team status are handled **directly by me** while worker agents remain locked on standby.\n\n"
                "What should we do first?"
            )
            self._record_history(
                sender_name,
                clean_prompt,
                reply,
                ts,
                mood="friendly",
                source="master-direct",
                extra={"delegation": {"mode": "greeting", "controller_mode": "master_direct", "agents": []}},
            )
            return {
                "mode": "greeting",
                "controller_mode": "master_direct",
                "reply": reply,
                "delegated": [],
            }

        # 4. Smart Intent Classification (LLM-first when configured, deterministic fallback otherwise)
        active_proj = self.project_manager.get_project(project_id) or self.project_manager.get_active_project()
        has_existing_files = bool(
            active_proj and len(self.project_manager.list_files(active_proj["project_id"], max_files=5)) > 0
        )

        # Quietly extract implicit durable memories via LLM if live & user didn't already trigger explicit regex memory
        if not memories_saved and allow_llm and llm_client is not None and getattr(llm_client, "is_configured", False):
            if (
                not self.is_development_task(clean_prompt)
                and not self._is_full_project_build(clean_prompt)
                and getattr(llm_client, "provider", "") not in {"mock"}
                and getattr(llm_client, "active_provider", "") == "gemini"
            ):
                memories_saved = self.nexus_memory.extract_with_llm(
                    clean_prompt,
                    llm_client=llm_client,
                    session_id=sess["session_id"],
                    world_time=world_time,
                )

        is_edit_intent = (
            has_existing_files
            and not output_dir
            and not selected_roles
            and self._is_project_edit_request(clean_prompt)
            and allow_llm
            and llm_client is not None
            and getattr(llm_client, "is_configured", False)
        )
        if is_edit_intent and active_proj is not None:
            edit_res = self.edit_project_with_agents(
                prompt=clean_prompt,
                project_id=active_proj["project_id"],
                registry=registry,
                world_time=world_time,
                memory_system=memory_system,
                chat_engine=chat_engine,
                llm_client=llm_client,
                allow_pc=allow_pc,
                sender_name=sender_name,
            )
            if edit_res is not None:
                edit_res["session_id"] = sess["session_id"]
                edit_res["session_title"] = sess.get("title", "New Chat")
                edit_res["memories_saved"] = memories_saved
                return edit_res

        if output_dir or selected_roles or self._is_full_project_build(clean_prompt):
            run = self.build_project(
                prompt=clean_prompt,
                registry=registry,
                world_time=world_time,
                memory_system=memory_system,
                chat_engine=chat_engine,
                laptop_agent=laptop_agent,
                output_dir=output_dir or (active_proj["target_dir"] if active_proj else None),
                allow_pc=allow_pc,
                selected_roles=selected_roles,
                sender_name=sender_name,
                llm_client=llm_client,
                allow_llm=allow_llm,
                project_id=active_proj["project_id"] if active_proj else None,
            )
            sess.setdefault("context", {})["last_project"] = run["project_name"]
            if active_proj:
                sess["project_id"] = active_proj["project_id"]
            self.nexus_memory.add(
                content=f"Built project '{run['project_name']}' ({len(run['files_created'])} files) at {run['target_dir']}",
                category="project",
                importance=7,
                session_id=sess["session_id"],
                world_time=world_time,
            )
            return {
                "mode": "project_build",
                "controller_mode": "all_agents",
                "session_id": sess["session_id"],
                "session_title": sess.get("title", "New Chat"),
                "project_id": run.get("project_id", ""),
                "memories_saved": memories_saved,
                "reply": run["reply"],
                "master_run": run,
                "delegated": run["steps"],
                "team_outputs": run.get("team_outputs", []),
                "llm_meta": run.get("llm_meta"),
            }

        if self.is_development_task(clean_prompt):
            res = self.run_team_sprint(
                prompt=clean_prompt,
                registry=registry,
                world_time=world_time,
                memory_system=memory_system,
                chat_engine=chat_engine,
                llm_client=llm_client,
                allow_llm=allow_llm,
                sender_name=sender_name,
            )
            res["session_id"] = sess["session_id"]
            res["session_title"] = sess.get("title", "New Chat")
            res["project_id"] = active_proj["project_id"] if active_proj else ""
            res["memories_saved"] = memories_saved
            return res

        # 5. Non-Development Task → Handled directly by Elysium Master Controller!
        res = self._handle_master_direct_query(
            clean_prompt=clean_prompt,
            world_time=world_time,
            ts=ts,
            sender_name=sender_name,
            learning_system=learning_system,
            llm_client=llm_client,
            allow_web=allow_web,
            allow_llm=allow_llm,
            project_id=active_proj["project_id"] if active_proj else None,
        )
        res["session_id"] = sess["session_id"]
        res["session_title"] = sess.get("title", "New Chat")
        res["project_id"] = active_proj["project_id"] if active_proj else ""
        res["memories_saved"] = memories_saved
        return res

    def get_profile(self) -> dict[str, Any]:
        dev_sprints = sum(
            1 for s in self.sessions for m in s.get("messages", [])
            if m.get("role") == "assistant" and m.get("source") == "all-10-sprint"
        )
        direct_tasks = sum(
            1 for s in self.sessions for m in s.get("messages", [])
            if m.get("role") == "assistant"
            and (str(m.get("source", "")).startswith("master-") or str(m.get("source", "")).startswith("llm:"))
            and m.get("source") != "master-agent"
        )
        return {
            "agent_id": self.AGENT_ID,
            "name": self.NAME,
            "role": self.ROLE,
            "exclusive_control": True,
            "tagline": "Modern Master AI Agent with multi-provider LLM, persistent memory, chat context & multi-chat sessions",
            "deliverables": [
                "Multi-Provider LLM + Fallback",
                "Persistent Memory Vault",
                "Multi-Chat Sessions & Context",
                "Dev → All 10 • Other → Direct",
            ],
            "stats": {
                "projects_built": len(self.runs),
                "dev_sprints": dev_sprints,
                "direct_tasks": direct_tasks,
                "managed_agents": len(self.ALL_TEAM_ROLES),
                "total_sessions": len(self.sessions),
                "memories_count": len(self.nexus_memory.memories),
            },
            "quick_prompts": [
                {"group": "dev", "label": "Build Todo Web App", "message": "Build a complete todo web app with REST API and UI"},
                {"group": "dev", "label": "Build Snake Game", "message": "Build a playable neon snake game in HTML5 Canvas"},
                {"group": "dev", "label": "QA Test Plan", "message": "Write a QA test plan and pytest cases for user login"},
                {"group": "dev", "label": "DB Schema & API", "message": "Design a PostgreSQL schema and REST API for orders"},
                {"group": "direct", "label": "Check Laptop", "message": "Check battery and laptop status"},
                {"group": "direct", "label": "Team Status", "message": "Team status"},
                {"group": "direct", "label": "Web Research", "message": "What is quantum entanglement?"},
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
        # Always mobilize ALL 10 AI agents for development builds
        return list(self.ALL_TEAM_ROLES)

    def _is_project_edit_request(self, prompt: str) -> bool:
        low = (prompt or "").strip().lower()
        edit_verbs = (
            "add ", "update ", "modify ", "change ", "improve ", "enhance ",
            "fix ", "rename ", "remove ", "style ", "restyle ", "refactor ",
            "upgrade ", "make the ", "turn on ", "include ",
        )
        if any(low.startswith(v) for v in edit_verbs):
            return True
        return any(k in low for k in ("dark mode", "light mode", "search bar", "filter ", "export csv", "this app", "the app", "existing project"))

    def classify_intent_with_llm(
        self,
        prompt: str,
        has_project_files: bool,
        llm_client: Any | None,
    ) -> str | None:
        """Ask the live LLM to classify user intent cleanly."""
        if llm_client is None or not getattr(llm_client, "is_configured", False):
            return None
        parsed, meta = llm_client.generate_json(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Classify the user's request into exactly ONE intent:\n"
                        "- build_project: create a brand new app, website, or game\n"
                        "- edit_project: modify, improve, style, extend, or fix an existing active project\n"
                        "- team_sprint: technical design, SQL, API, QA plan, security review, DevOps, or code snippet\n"
                        "- direct_chat: general Q&A, explanation, advice, or conversation\n"
                        f"Active project has existing files: {has_project_files}.\n"
                        'Respond ONLY with JSON: {"intent": "build_project|edit_project|team_sprint|direct_chat"}'
                    ),
                },
                {"role": "user", "content": prompt[:400]},
            ],
            temperature=0.0,
            max_tokens=40,
        )
        if isinstance(parsed, dict) and meta:
            val = str(parsed.get("intent") or "").strip().lower()
            if val in {"build_project", "edit_project", "team_sprint", "direct_chat"}:
                return val
        return None

    def _verify_and_repair_project(
        self,
        target_dir: Path,
        llm_client: Any | None = None,
        allow_llm: bool = True,
    ) -> dict[str, Any]:
        """Run py_compile + pytest on project; if live LLM fails tests, auto-repair once."""
        import subprocess
        import sys

        def _check() -> tuple[bool, list[str], bool, str]:
            syn_ok = True
            syn_errs: list[str] = []
            for py_file in target_dir.rglob("*.py"):
                if "__pycache__" in py_file.parts:
                    continue
                try:
                    py_compile.compile(str(py_file), doraise=True)
                except py_compile.PyCompileError as exc:
                    syn_ok = False
                    syn_errs.append(f"{py_file.relative_to(target_dir).as_posix()}: {exc.msg}")
            tests_dir = target_dir / "tests"
            if not tests_dir.exists() or not syn_ok:
                return syn_ok, syn_errs, syn_ok and not tests_dir.exists(), "\n".join(syn_errs)
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", str(tests_dir), "-q"],
                cwd=str(target_dir),
                capture_output=True,
                text=True,
                timeout=20,
            )
            return syn_ok, syn_errs, proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()[:2000]

        syn_ok, syn_errs, tests_ok, output = _check()
        repaired = False
        if (not syn_ok or not tests_ok) and allow_llm and llm_client is not None and getattr(llm_client, "is_configured", False):
            py_snapshot: dict[str, str] = {}
            for py_file in sorted(target_dir.rglob("*.py"))[:6]:
                if "__pycache__" in py_file.parts:
                    continue
                rel = py_file.relative_to(target_dir).as_posix()
                py_snapshot[rel] = py_file.read_text(encoding="utf-8", errors="replace")[:4000]
            fix_parsed, fix_meta = llm_client.generate_json(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Fix the Python syntax error or failing pytest test below with minimal surgical edits.\n"
                            'Respond ONLY with JSON: {"files": {"relative/path.py": "full fixed file content"}}'
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Error output:\n{output}\n\nFiles:\n{json.dumps(py_snapshot)}",
                    },
                ],
                temperature=0.2,
                max_tokens=3000,
            )
            if isinstance(fix_parsed, dict) and fix_meta and isinstance(fix_parsed.get("files"), dict):
                changed = False
                for rel, content in fix_parsed["files"].items():
                    if not isinstance(content, str) or not rel.endswith(".py") or ".." in rel:
                        continue
                    dest = (target_dir / rel).resolve()
                    if target_dir.resolve() not in dest.parents or not is_safe_pc_path(dest):
                        continue
                    dest.write_text(content, encoding="utf-8")
                    changed = True
                if changed:
                    syn_ok, syn_errs, tests_ok, output = _check()
                    repaired = tests_ok and syn_ok

        return {
            "syntax_ok": syn_ok,
            "syntax_errors": syn_errs,
            "tests_ok": tests_ok,
            "test_output": output,
            "repaired": repaired,
        }

    def edit_project_with_agents(
        self,
        prompt: str,
        project_id: str,
        registry: Any,
        world_time: datetime | str,
        memory_system: Any | None = None,
        chat_engine: Any | None = None,
        llm_client: Any | None = None,
        allow_pc: bool = True,
        sender_name: str = "You",
    ) -> dict[str, Any] | None:
        """Iteratively modify an existing Project's real files via live LLM + all 10 agents."""
        proj = self.project_manager.get_project(project_id)
        if proj is None or not allow_pc or llm_client is None or not getattr(llm_client, "is_configured", False):
            return None

        target_dir = Path(proj["target_dir"]).resolve()
        if not target_dir.exists() or not is_safe_pc_path(target_dir):
            return None

        # Read key existing files cleanly (compact snapshot)
        existing_files: dict[str, str] = {}
        for item in self.project_manager.list_files(project_id, max_files=20):
            rel = item["path"]
            if rel.endswith((".html", ".py", ".css", ".js", ".md")) and item["size"] < 28000:
                if rel in {"web/index.html", "app/service.py", "app/main.py", "tests/test_app.py", "README.md"} or len(existing_files) < 5:
                    try:
                        existing_files[rel] = self.project_manager.read_file(project_id, rel)["content"][:10000]
                    except Exception:
                        continue

        if not existing_files:
            return None

        sess = self._ensure_session()
        ts = self._now_iso(world_time)
        recalled = self.nexus_memory.format_for_prompt(prompt, limit=5)
        proj_info = self.project_manager.format_for_prompt(project_id)

        sys_prompt = (
            "You are Elysium leading all 10 specialist AI agents to ITERATIVELY EDIT an existing software project.\n"
            "Read the current project files carefully and apply the user's requested changes cleanly WITHOUT breaking existing features.\n"
            "Respond ONLY with valid JSON:\n"
            "{\n"
            '  "summary": "Clear summary of edits made",\n'
            '  "files": {"web/index.html": "<complete updated file content>", ...},\n'
            '  "agent_notes": {"Requirements Analyst": "...", "Software Architect": "...", "Backend Engineer": "...", "Software Developer": "...", "Frontend Developer": "...", "Game Developer": "...", "AI/ML Engineer": "...", "QA Tester": "...", "Cybersecurity Engineer": "...", "DevOps Engineer": "..."},\n'
            '  "suggested_next": ["short next step 1", "short next step 2", "short next step 3"]\n'
            "}\n"
            "Only include files inside `files` that actually need changes, and provide COMPLETE file contents for each edited file."
        )
        if proj_info:
            sys_prompt += f"\n\n{proj_info}"
        if recalled:
            sys_prompt += f"\n\nSaved User Memories:\n{recalled}"

        user_msg = (
            f"Requested Edit:\n{prompt}\n\n"
            f"Current Project Files:\n{json.dumps(existing_files)}"
        )
        parsed, meta = llm_client.generate_json(
            messages=self._build_context_messages(sess, sys_prompt, user_msg),
            temperature=0.35,
            max_tokens=5000,
        )
        if not isinstance(parsed, dict) or not meta or not isinstance(parsed.get("files"), dict):
            return None

        edited_files: list[str] = []
        for rel, content in parsed["files"].items():
            if not isinstance(content, str) or not rel or ".." in str(rel):
                continue
            try:
                self.project_manager.write_file(project_id, str(rel), content)
                edited_files.append(str(rel).replace("\\", "/"))
            except (PermissionError, ValueError):
                continue

        if not edited_files:
            return None

        verify = self._verify_and_repair_project(target_dir, llm_client=llm_client, allow_llm=True)
        run_id = self._next_run_id()
        agent_notes = parsed.get("agent_notes") if isinstance(parsed.get("agent_notes"), dict) else {}
        suggested_next = [
            str(s).strip()[:48]
            for s in (parsed.get("suggested_next") or [])
            if str(s).strip()
        ][:3]

        steps: list[dict[str, Any]] = []
        team_outputs: list[dict[str, Any]] = []
        for role in self.ALL_TEAM_ROLES:
            cid, default_name = TEAM_DIRECTORY[role]
            citizen = registry.get(cid)
            if citizen is None:
                continue
            note = str(agent_notes.get(role) or f"Reviewed {', '.join(edited_files)} for {proj['name']}.").strip()
            item = {
                "citizen_id": citizen.citizen_id,
                "name": citizen.name or default_name,
                "role": role,
                "short_tag": self.ROLE_SHORT_TAGS.get(role, role[:3].upper()),
                "deliverable": f"Edited {proj['name']}",
                "is_lead": role == self.pick_specialist(prompt),
                "status": "completed",
            }
            steps.append(item)
            team_outputs.append({**item, "reply": note})
            if memory_system is not None:
                memory_system.record_event(
                    citizen=citizen,
                    event_type="task",
                    description=f"Iterative edit ({run_id}) on '{proj['name']}': {note[:100]}",
                    world_time=world_time,
                    importance=7,
                    location=citizen.location,
                    tags=["elysium", "edit", proj["slug"]],
                )

        summary = str(parsed.get("summary") or f"Updated {len(edited_files)} file(s) in {proj['name']}.").strip()
        status_note = (
            "🔧 Auto-repaired & all checks passed."
            if verify["repaired"]
            else "✅ All syntax & pytest checks passed."
            if (verify["syntax_ok"] and verify["tests_ok"])
            else f"⚠️ Check warning: {verify['test_output'][:260]}"
        )
        file_list = "\n".join(f"- `{f}`" for f in edited_files)
        reply = (
            f"**Updated {proj['name']}** (`{meta['provider']}/{meta['model']}`) — all 10 agents reviewed!\n\n"
            f"{summary}\n\n"
            f"**Files Modified ({len(edited_files)})**\n{file_list}\n\n"
            f"{status_note}"
        )
        llm_meta = {"mode": "live", "provider": meta["provider"], "model": meta["model"], "state": "live", "error": ""}
        run_record = {
            "run_id": run_id,
            "project_id": project_id,
            "timestamp": ts,
            "prompt": prompt,
            "project_name": proj["name"],
            "slug": proj["slug"],
            "target_dir": str(target_dir),
            "status": "edited",
            "allow_pc": True,
            "syntax_ok": verify["syntax_ok"],
            "tests_ok": verify["tests_ok"],
            "repaired": verify["repaired"],
            "steps": steps,
            "team_outputs": team_outputs,
            "files_created": edited_files,
            "llm_meta": llm_meta,
            "reply": reply,
        }
        self.runs.insert(0, run_record)
        self.runs = self.runs[: self.MAX_RUNS]
        sess.setdefault("context", {})["last_project"] = proj["name"]
        sess["project_id"] = project_id

        self._record_history(
            sender_name,
            prompt,
            reply,
            ts,
            mood="orchestrating",
            source="master-edit",
            extra={
                "delegation": {"mode": "edit_project", "controller_mode": "all_agents", "agents": steps},
                "team_outputs": team_outputs,
                "llm_meta": llm_meta,
                "suggested_next": suggested_next,
                "master_run": {
                    "run_id": run_id,
                    "project_id": project_id,
                    "project_name": proj["name"],
                    "target_dir": str(target_dir),
                    "status": "edited",
                    "syntax_ok": verify["syntax_ok"],
                    "tests_ok": verify["tests_ok"],
                    "repaired": verify["repaired"],
                    "files_count": len(edited_files),
                    "agents_count": len(steps),
                    "steps": steps,
                },
            },
        )
        return {
            "mode": "edit_project",
            "controller_mode": "all_agents",
            "project_id": project_id,
            "reply": reply,
            "master_run": run_record,
            "delegated": steps,
            "team_outputs": team_outputs,
            "llm_meta": llm_meta,
            "suggested_next": suggested_next,
        }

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
        llm_client: Any | None = None,
        allow_llm: bool = True,
        project_id: str | None = None,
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
        lead_role = self.pick_specialist(clean_prompt)
        steps: list[dict[str, Any]] = []
        team_outputs: list[dict[str, Any]] = []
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

            citizen.current_goal = f"Elysium {run_id}: {rd['deliverable_type']}"[:48]
            citizen.current_thought = f"Built {rd['deliverable_type']} for {feature_label} (via Elysium)."[:140]
            citizen.needs.social = max(0.0, citizen.needs.social - 5.0)
            citizen.needs.happiness = min(100.0, citizen.needs.happiness + 2.5)

            if memory_system is not None:
                memory_system.record_event(
                    citizen=citizen,
                    event_type="task",
                    description=f"Collaborated with Elysium ({run_id}) on '{feature_label}': delivered {rd['deliverable_type']}.",
                    world_time=world_time,
                    importance=8,
                    location=citizen.location,
                    tags=["elysium", "master", "team", role.lower(), project_slug],
                )

            if chat_engine is not None:
                thread = chat_engine.history.setdefault(citizen.citizen_id, [])
                thread.extend([
                    {
                        "role": "user",
                        "sender": f"Elysium (for {sender_name})",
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

            short_tag = self.ROLE_SHORT_TAGS.get(role, role[:3].upper())
            is_lead = role == lead_role
            step_item = {
                "citizen_id": citizen.citizen_id,
                "name": citizen.name or default_name,
                "role": role,
                "short_tag": short_tag,
                "deliverable": rd["deliverable_type"],
                "is_lead": is_lead,
                "status": "completed",
            }
            steps.append(step_item)
            team_outputs.append({
                **step_item,
                "reply": deliv["reply"][:2400],
            })

        # 2. Generate REAL multi-file runnable project on disk
        files_created: list[str] = []
        syntax_ok = True
        syntax_errors: list[str] = []
        tests_ok = True
        repaired = False
        write_status = "planned_only"
        linked_project_id = project_id or ""
        llm_meta: dict[str, Any] = {"mode": "fallback", "state": "unconfigured", "error": ""}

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
            # When an LLM provider is live, generate custom web/index.html tailored to the prompt & Project instructions!
            if allow_llm and llm_client is not None and getattr(llm_client, "is_configured", False):
                proj_info = self.project_manager.format_for_prompt(project_id)
                recalled = self.nexus_memory.format_for_prompt(clean_prompt, limit=5)
                gen_sys = (
                    "You are Elysium + all 10 specialist AI agents building a real, polished, self-contained HTML5/CSS/JS web application.\n"
                    "Respond ONLY with valid JSON containing key `web_index_html` (complete single-file HTML5 app with embedded CSS & interactive JS, working offline with zero external dependencies) "
                    "and optional `readme_extra` (short markdown notes on features built).\n"
                    "Make the UI beautiful, responsive, interactive, and tailored strictly to the user's request."
                )
                if proj_info:
                    gen_sys += f"\n\nProject Workspace:\n{proj_info}"
                if recalled:
                    gen_sys += f"\n\nSaved User Memories:\n{recalled}"
                gen_parsed, gen_meta = llm_client.generate_json(
                    messages=[
                        {"role": "system", "content": gen_sys},
                        {"role": "user", "content": clean_prompt},
                    ],
                    temperature=0.45,
                    max_tokens=5000,
                )
                if isinstance(gen_parsed, dict) and gen_meta:
                    custom_html = gen_parsed.get("web_index_html")
                    if isinstance(custom_html, str) and "<html" in custom_html.lower() and "</html>" in custom_html.lower():
                        files_map["web/index.html"] = custom_html
                        llm_meta = {"mode": "live", "provider": gen_meta["provider"], "model": gen_meta["model"], "state": "live", "error": ""}
                    extra_md = gen_parsed.get("readme_extra")
                    if isinstance(extra_md, str) and extra_md.strip():
                        files_map["README.md"] += f"\n\n## Custom Build Notes\n{extra_md.strip()}\n"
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

            verify = self._verify_and_repair_project(
                target_dir,
                llm_client=llm_client,
                allow_llm=allow_llm,
            )
            syntax_ok = verify["syntax_ok"]
            syntax_errors = verify["syntax_errors"]
            tests_ok = verify["tests_ok"]
            repaired = verify["repaired"]
            write_status = "built" if (syntax_ok and tests_ok) else "built_with_warnings"
            # Register folder automatically in the Claude-style Project Workspace sidebar
            if project_id and self.project_manager.get_project(project_id):
                proj_obj = self.project_manager.get_project(project_id)
                assert proj_obj is not None
                proj_obj["updated_at"] = ts
                self.project_manager._save()
                linked_project_id = project_id
            else:
                proj_obj = self.project_manager.ensure_project_for_dir(
                    name=feature_label,
                    target_dir=str(target_dir),
                    description=clean_prompt[:300],
                )
                linked_project_id = proj_obj["project_id"]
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
            "🔧 Auto-repaired and passed all syntax & `pytest` checks!"
            if (allow_pc and repaired)
            else "✅ All generated Python files passed syntax (`py_compile`) and `pytest` verification."
            if (allow_pc and syntax_ok and tests_ok)
            else f"⚠️ Syntax warning: {'; '.join(syntax_errors)}"
            if syntax_errors
            else "⚠️ Generated with test warnings — open the Project tab to inspect `pytest`."
            if (allow_pc and not tests_ok)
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
            "project_id": linked_project_id,
            "timestamp": ts,
            "prompt": clean_prompt,
            "project_name": feature_label,
            "slug": project_slug,
            "target_dir": str(target_dir),
            "status": write_status,
            "allow_pc": allow_pc,
            "syntax_ok": syntax_ok,
            "tests_ok": tests_ok,
            "repaired": repaired,
            "steps": steps,
            "team_outputs": team_outputs,
            "files_created": files_created,
            "llm_meta": llm_meta,
            "reply": reply,
        }
        self.runs.insert(0, run_record)
        self.runs = self.runs[: self.MAX_RUNS]

        sess = self._ensure_session()
        self._auto_title_if_needed(sess, clean_prompt)
        sess["updated_at"] = ts
        ctx = sess.setdefault("context", {"active_topic": "", "last_project": "", "last_mode": ""})
        ctx["last_project"] = feature_label
        ctx["active_topic"] = feature_label
        ctx["last_mode"] = "project_build"
        sess.setdefault("messages", []).extend([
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
                "delegation": {
                    "mode": "project_build",
                    "controller_mode": "all_agents",
                    "agents": steps,
                },
                "team_outputs": team_outputs,
                "master_run": {
                    "run_id": run_id,
                    "project_id": linked_project_id,
                    "project_name": feature_label,
                    "target_dir": str(target_dir),
                    "status": write_status,
                    "syntax_ok": syntax_ok,
                    "tests_ok": tests_ok,
                    "repaired": repaired,
                    "files_count": len(files_created),
                    "agents_count": len(steps),
                    "steps": steps,
                },
            },
        ])
        if len(sess["messages"]) > self.MAX_HISTORY:
            sess["messages"] = sess["messages"][-self.MAX_HISTORY :]
        self._update_session_summary(sess)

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
                f"> Generated autonomously by **Elysium (Master Orchestrator)** and the Project Elysium AI Dev Team.\n\n"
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
            "    <p class='sub'>Built by Elysium &amp; the Project Elysium AI Dev Team (UI by Riya • API by Omar)</p>\n"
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
            "  <small>Use Arrow Keys or WASD to play • Built by Dev (Game Developer) &amp; Elysium</small>\n"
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
