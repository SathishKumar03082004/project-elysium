"""Claude-style Project Workspace manager storing real multi-file apps built by Elysium & all 10 agents."""

from __future__ import annotations

import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import ROOT_DIR


_BLOCKED_PARTS = {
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

_SENSITIVE_FILES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
    "secrets.json",
    "ntuser.dat",
}

_IGNORED_DIRS = {"__pycache__", ".pytest_cache", ".git", ".venv", "node_modules"}
_BINARY_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".exe", ".dll", ".zip", ".pdf", ".pyc"}


def _slugify(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (name or "").strip().lower()).strip("_")
    return cleaned[:40] or "elysium_project"


def _is_safe_dir(target: Path) -> bool:
    try:
        resolved = target.resolve()
    except OSError:
        return False
    if resolved.name.lower() in _SENSITIVE_FILES:
        return False
    if {p.lower() for p in resolved.parts} & _BLOCKED_PARTS:
        return False
    if resolved == resolved.anchor or len(resolved.parts) <= 1:
        return False
    return True


def _resolve_project_file(root: Path, rel_path: str) -> Path:
    clean_rel = str(rel_path or "").replace("\\", "/").lstrip("/")
    if not clean_rel or ".." in clean_rel.split("/"):
        raise ValueError(f"Invalid relative path: {rel_path}")
    resolved_root = root.resolve()
    dest = (resolved_root / clean_rel).resolve()
    if resolved_root not in dest.parents:
        raise PermissionError(f"Path escapes project folder: {rel_path}")
    if dest.name.lower() in _SENSITIVE_FILES:
        raise PermissionError(f"Access to sensitive file blocked: {dest.name}")
    return dest


class ProjectWorkspaceManager:
    """Manages named Projects, custom instructions, real PC folders, file editing, previews, and pytest runs."""

    MAX_PROJECTS = 40
    MAX_FILE_BYTES = 200_000

    def __init__(
        self,
        registry_path: Path | None = None,
        projects_root: Path | None = None,
        auto_discover: bool = True,
    ) -> None:
        self.registry_path = registry_path
        self.projects_root = (projects_root or (ROOT_DIR / "data" / "projects")).resolve()
        self.projects: list[dict[str, Any]] = []
        self.active_project_id: str = ""
        self._counter = 1
        if self.registry_path is not None and self.registry_path.exists():
            self._load()
        if auto_discover:
            self.discover_existing_folders()

    def _next_id(self) -> str:
        pid = f"PRJ-{self._counter:04d}"
        self._counter += 1
        return pid

    def _now(self) -> str:
        return datetime.now().isoformat(timespec="seconds")

    def _save(self) -> None:
        if self.registry_path is None:
            return
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "counter": self._counter,
            "active_project_id": self.active_project_id,
            "projects": self.projects[: self.MAX_PROJECTS],
        }
        tmp = self.registry_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)
        tmp.replace(self.registry_path)

    def _load(self) -> None:
        if self.registry_path is None or not self.registry_path.exists():
            return
        try:
            with open(self.registry_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            self._counter = max(1, int(data.get("counter", 1)))
            self.projects = list(data.get("projects", []))[: self.MAX_PROJECTS]
            self.active_project_id = str(data.get("active_project_id") or "")
        except Exception:
            self.projects = []
            self.active_project_id = ""

    def discover_existing_folders(self) -> int:
        """Auto-register pre-existing built folders in projects_root."""
        if not self.projects_root.exists():
            return 0
        known_paths = {str(Path(p["target_dir"]).resolve()).lower() for p in self.projects if p.get("target_dir")}
        added = 0
        for child in sorted(self.projects_root.iterdir()):
            if not child.is_dir() or child.name in _IGNORED_DIRS:
                continue
            resolved = str(child.resolve()).lower()
            if resolved in known_paths:
                continue
            nice_name = child.name.replace("_", " ").replace("-", " ").title()
            now = self._now()
            self.projects.append({
                "project_id": self._next_id(),
                "name": nice_name,
                "slug": child.name,
                "description": "Imported existing project workspace.",
                "instructions": "",
                "tech_stack": "Python + HTML/JS",
                "target_dir": str(child.resolve()),
                "created_at": now,
                "updated_at": now,
            })
            known_paths.add(resolved)
            added += 1
        if added:
            if not self.active_project_id and self.projects:
                self.active_project_id = self.projects[0]["project_id"]
            self._save()
        return added

    def _resolve_target_dir(self, slug: str, explicit_dir: str | None = None) -> Path:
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
            return p.resolve() if p.is_absolute() else (self.projects_root / p).resolve()
        return (self.projects_root / slug).resolve()

    def create_project(
        self,
        name: str,
        description: str = "",
        instructions: str = "",
        tech_stack: str = "Python + HTML/CSS/JS",
        target_dir: str | None = None,
    ) -> dict[str, Any]:
        clean_name = (name or "").strip()[:80]
        if not clean_name:
            raise ValueError("Project name cannot be empty.")
        slug = _slugify(clean_name)
        folder = self._resolve_target_dir(slug, explicit_dir=target_dir)
        if not _is_safe_dir(folder):
            raise PermissionError(f"Blocked unsafe or protected system path: {folder}")
        # Ensure unique slug/folder when creating under projects_root
        if not target_dir and folder.exists() and any(p.get("target_dir") == str(folder) for p in self.projects):
            suffix = 2
            while (self.projects_root / f"{slug}_{suffix}").exists():
                suffix += 1
            slug = f"{slug}_{suffix}"
            folder = (self.projects_root / slug).resolve()

        folder.mkdir(parents=True, exist_ok=True)
        now = self._now()
        project = {
            "project_id": self._next_id(),
            "name": clean_name,
            "slug": slug,
            "description": (description or "").strip()[:500],
            "instructions": (instructions or "").strip()[:2000],
            "tech_stack": (tech_stack or "Python + HTML/CSS/JS").strip()[:120],
            "target_dir": str(folder),
            "created_at": now,
            "updated_at": now,
        }
        self.projects.insert(0, project)
        self.projects = self.projects[: self.MAX_PROJECTS]
        self.active_project_id = project["project_id"]
        self._save()
        return self._enrich(project)

    def get_project(self, project_id: str | None) -> dict[str, Any] | None:
        if not project_id:
            return None
        for p in self.projects:
            if p.get("project_id") == project_id:
                return p
        return None

    def get_active_project(self) -> dict[str, Any] | None:
        return self.get_project(self.active_project_id)

    def select_project(self, project_id: str | None) -> dict[str, Any] | None:
        if not project_id:
            self.active_project_id = ""
            self._save()
            return None
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        self.active_project_id = project_id
        self._save()
        return self._enrich(proj)

    def update_project(
        self,
        project_id: str,
        name: str | None = None,
        description: str | None = None,
        instructions: str | None = None,
        tech_stack: str | None = None,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        if name is not None and name.strip():
            proj["name"] = name.strip()[:80]
        if description is not None:
            proj["description"] = description.strip()[:500]
        if instructions is not None:
            proj["instructions"] = instructions.strip()[:2000]
        if tech_stack is not None and tech_stack.strip():
            proj["tech_stack"] = tech_stack.strip()[:120]
        proj["updated_at"] = self._now()
        self._save()
        return self._enrich(proj)

    def delete_project(self, project_id: str, delete_files: bool = False) -> bool:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        self.projects = [p for p in self.projects if p.get("project_id") != project_id]
        if self.active_project_id == project_id:
            self.active_project_id = self.projects[0]["project_id"] if self.projects else ""
        if delete_files:
            folder = Path(proj["target_dir"]).resolve()
            if _is_safe_dir(folder) and self.projects_root in folder.parents and folder.exists():
                shutil.rmtree(folder, ignore_errors=True)
        self._save()
        return True

    def ensure_project_for_dir(self, name: str, target_dir: str, description: str = "") -> dict[str, Any]:
        """Return existing project for folder or create a registry entry automatically."""
        resolved = str(Path(target_dir).resolve())
        for p in self.projects:
            if str(Path(p["target_dir"]).resolve()).lower() == resolved.lower():
                p["updated_at"] = self._now()
                self.active_project_id = p["project_id"]
                self._save()
                return p
        now = self._now()
        project = {
            "project_id": self._next_id(),
            "name": (name or Path(target_dir).name).strip()[:80],
            "slug": _slugify(name or Path(target_dir).name),
            "description": (description or "")[:500],
            "instructions": "",
            "tech_stack": "Python + HTML/CSS/JS",
            "target_dir": resolved,
            "created_at": now,
            "updated_at": now,
        }
        self.projects.insert(0, project)
        self.projects = self.projects[: self.MAX_PROJECTS]
        self.active_project_id = project["project_id"]
        self._save()
        return project

    def list_files(self, project_id: str, max_files: int = 200) -> list[dict[str, Any]]:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        root = Path(proj["target_dir"]).resolve()
        if not root.exists():
            return []
        items: list[dict[str, Any]] = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in _IGNORED_DIRS)
            for fname in sorted(filenames):
                if fname.lower() in _SENSITIVE_FILES:
                    continue
                full = Path(dirpath) / fname
                rel = full.relative_to(root).as_posix()
                try:
                    size = full.stat().st_size
                except OSError:
                    size = 0
                items.append({
                    "path": rel,
                    "name": fname,
                    "ext": full.suffix.lower(),
                    "size": size,
                    "is_previewable": full.suffix.lower() in {".html", ".htm"},
                })
                if len(items) >= max_files:
                    return items
        return items

    def read_file(self, project_id: str, rel_path: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        root = Path(proj["target_dir"]).resolve()
        dest = _resolve_project_file(root, rel_path)
        if not dest.exists() or not dest.is_file():
            raise FileNotFoundError(f"File not found: {rel_path}")
        if dest.suffix.lower() in _BINARY_EXTS:
            return {"path": rel_path, "content": f"[Binary file: {dest.name}]", "binary": True}
        content = dest.read_text(encoding="utf-8", errors="replace")[: self.MAX_FILE_BYTES]
        return {
            "project_id": project_id,
            "path": dest.relative_to(root).as_posix(),
            "ext": dest.suffix.lower(),
            "content": content,
            "binary": False,
        }

    def write_file(self, project_id: str, rel_path: str, content: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        root = Path(proj["target_dir"]).resolve()
        dest = _resolve_project_file(root, rel_path)
        if not _is_safe_dir(dest):
            raise PermissionError(f"Blocked unsafe file path: {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        syntax_ok = True
        syntax_error = ""
        if dest.suffix.lower() == ".py":
            try:
                py_compile.compile(str(dest), doraise=True)
            except py_compile.PyCompileError as exc:
                syntax_ok = False
                syntax_error = exc.msg
        proj["updated_at"] = self._now()
        self._save()
        return {
            "project_id": project_id,
            "path": dest.relative_to(root).as_posix(),
            "size": len(content.encode("utf-8")),
            "syntax_ok": syntax_ok,
            "syntax_error": syntax_error,
        }

    def run_project_tests(self, project_id: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        root = Path(proj["target_dir"]).resolve()
        tests_dir = root / "tests"
        if not tests_dir.exists():
            return {"ok": False, "returncode": -1, "output": "No tests/ folder found in this project yet."}
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(tests_dir), "-v"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=25,
        )
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "output": (proc.stdout + "\n" + proc.stderr).strip()[:4000],
        }

    def open_folder(self, project_id: str) -> str:
        proj = self.get_project(project_id)
        if proj is None:
            raise KeyError(f"Project '{project_id}' not found.")
        folder = Path(proj["target_dir"]).resolve()
        if not _is_safe_dir(folder) or not folder.exists():
            raise FileNotFoundError(f"Project folder not found: {folder}")
        os.startfile(str(folder))  # type: ignore[attr-defined]
        return str(folder)

    def _enrich(self, proj: dict[str, Any]) -> dict[str, Any]:
        files = []
        preview_file = ""
        try:
            files = self.list_files(proj["project_id"])
            html_files = [f["path"] for f in files if f["is_previewable"]]
            preview_file = "web/index.html" if "web/index.html" in html_files else (html_files[0] if html_files else "")
        except Exception:
            files = []
        return {
            **proj,
            "file_count": len(files),
            "preview_file": preview_file,
            "files": files,
            "active": proj.get("project_id") == self.active_project_id,
        }

    def list_projects(self) -> list[dict[str, Any]]:
        return [self._enrich(p) for p in self.projects]

    def format_for_prompt(self, project_id: str | None) -> str:
        proj = self.get_project(project_id)
        if proj is None:
            return ""
        files = [f["path"] for f in self.list_files(proj["project_id"], max_files=30)]
        lines = [
            f"Active Project: {proj['name']}",
            f"Tech Stack: {proj.get('tech_stack', 'Python + HTML/CSS/JS')}",
            f"Folder: {proj['target_dir']}",
        ]
        if proj.get("description"):
            lines.append(f"Description: {proj['description']}")
        if proj.get("instructions"):
            lines.append(f"Custom Project Instructions:\n{proj['instructions']}")
        if files:
            lines.append(f"Existing Files ({len(files)}): {', '.join(files[:20])}")
        return "\n".join(lines)
