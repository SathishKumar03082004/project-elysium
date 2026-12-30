"""Permission-gated local Windows Laptop AI Agent with allowlisted tools, confirmations, and audit log."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import ROOT_DIR


class LaptopAgent:
    """Executes user-requested laptop tasks safely with confirmation gates for risky actions."""

    MAX_LOG_ITEMS = 100

    APP_ALLOWLIST: dict[str, tuple[str, list[str]]] = {
        "notepad": ("Notepad", ["notepad.exe"]),
        "calculator": ("Calculator", ["calc.exe"]),
        "calc": ("Calculator", ["calc.exe"]),
        "paint": ("Paint", ["mspaint.exe"]),
        "mspaint": ("Paint", ["mspaint.exe"]),
        "explorer": ("File Explorer", ["explorer.exe"]),
        "file explorer": ("File Explorer", ["explorer.exe"]),
        "files": ("File Explorer", ["explorer.exe"]),
        "task manager": ("Task Manager", ["taskmgr.exe"]),
        "cmd": ("Command Prompt", ["cmd.exe"]),
        "terminal": ("Windows Terminal", ["wt.exe"]),
        "powershell": ("PowerShell", ["powershell.exe"]),
        "vscode": ("VS Code", ["cmd.exe", "/c", "start", "", "code"]),
        "vs code": ("VS Code", ["cmd.exe", "/c", "start", "", "code"]),
        "visual studio code": ("VS Code", ["cmd.exe", "/c", "start", "", "code"]),
        "chrome": ("Google Chrome", ["cmd.exe", "/c", "start", "", "chrome"]),
        "edge": ("Microsoft Edge", ["cmd.exe", "/c", "start", "", "msedge"]),
        "browser": ("Default Browser", ["__URL__", "https://www.google.com"]),
        "settings": ("Windows Settings", ["cmd.exe", "/c", "start", "", "ms-settings:"]),
    }

    SITE_ALLOWLIST: dict[str, str] = {
        "youtube": "https://www.youtube.com",
        "google": "https://www.google.com",
        "github": "https://github.com",
        "gmail": "https://mail.google.com",
        "chatgpt": "https://chatgpt.com",
        "reddit": "https://www.reddit.com",
        "stackoverflow": "https://stackoverflow.com",
        "stack overflow": "https://stackoverflow.com",
        "wikipedia": "https://en.wikipedia.org",
        "linkedin": "https://www.linkedin.com",
        "spotify": "https://open.spotify.com",
        "notion": "https://www.notion.so",
    }

    # Always blocked even with user confirmation
    HARD_BLOCK_PATTERNS: tuple[str, ...] = (
        r"\bformat\s+[a-z]:",
        r"\bdiskpart\b",
        r"\bbcdedit\b",
        r"\bcipher\s+/w",
        r"\breg\s+delete\s+hklm",
        r"\bremove-item\b.*\bc:\\windows",
        r"\brm\s+-rf\s+/\b",
        r"\brmdir\s+/s\s+/q\s+c:\\",
        r"\bdel\s+/f\s+/s\s+/q\s+c:\\",
        r"\bstop-computer\b",
        r"\brestart-computer\b",
        r"\bshutdown\s+/[sr]\b",
        r"\.env\b",
    )

    SENSITIVE_FILENAMES = {".env", "id_rsa", "id_ed25519", "credentials.json", "secrets.json"}
    SAFE_READ_EXTS = {".txt", ".md", ".csv", ".json", ".py", ".log", ".yaml", ".yml", ".html", ".css", ".js"}

    def __init__(
        self,
        log_path: Path | None = None,
        dry_run: bool = False,
        allowed_roots: list[Path] | None = None,
    ) -> None:
        self.log_path = log_path
        self.dry_run = dry_run
        home = Path.home()
        self.allowed_roots = [
            p.resolve()
            for p in (
                allowed_roots
                if allowed_roots is not None
                else [ROOT_DIR, home / "Desktop", home / "Documents", home / "Downloads"]
            )
        ]
        self.screenshot_dir = ROOT_DIR / "data" / "screenshots"
        self.history: list[dict[str, Any]] = []
        self.pending: dict[str, dict[str, Any]] = {}
        self._counter = 1
        if self.log_path is not None and self.log_path.exists():
            self._load_log()

    def _next_id(self) -> str:
        action_id = f"ACT-{self._counter:04d}"
        self._counter += 1
        return action_id

    def _now_iso(self) -> str:
        return datetime.now().isoformat(timespec="seconds")

    def _record(self, entry: dict[str, Any]) -> dict[str, Any]:
        self.history.insert(0, entry)
        self.history = self.history[: self.MAX_LOG_ITEMS]
        self._save_log()
        return entry

    def _save_log(self) -> None:
        if self.log_path is None:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "counter": self._counter,
            "history": self.history[: self.MAX_LOG_ITEMS],
            "pending": self.pending,
        }
        tmp = self.log_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False)
        tmp.replace(self.log_path)

    def _load_log(self) -> None:
        if self.log_path is None or not self.log_path.exists():
            return
        try:
            with open(self.log_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            self._counter = max(1, int(data.get("counter", 1)))
            self.history = list(data.get("history", []))[: self.MAX_LOG_ITEMS]
            self.pending = dict(data.get("pending", {}))
        except Exception:
            self.history = []
            self.pending = {}

    def get_history(self, limit: int = 25) -> list[dict[str, Any]]:
        return list(self.history[:limit])

    def get_pending(self) -> list[dict[str, Any]]:
        return list(self.pending.values())

    @classmethod
    def _is_hard_blocked(cls, text: str) -> bool:
        low = text.lower()
        return any(re.search(pattern, low) for pattern in cls.HARD_BLOCK_PATTERNS)

    def _resolve_folder_alias(self, label: str) -> Path:
        low = label.lower().strip()
        home = Path.home()
        if "desktop" in low:
            return (home / "Desktop").resolve()
        if "document" in low:
            return (home / "Documents").resolve()
        if "download" in low:
            return (home / "Downloads").resolve()
        if "elysium" in low or "project" in low or "workspace" in low:
            return ROOT_DIR.resolve()
        return (self.allowed_roots[0] if self.allowed_roots else ROOT_DIR).resolve()

    def _is_allowed_path(self, target: Path) -> bool:
        try:
            resolved = target.resolve()
        except OSError:
            return False
        if resolved.name.lower() in self.SENSITIVE_FILENAMES:
            return False
        return any(resolved == root or root in resolved.parents for root in self.allowed_roots)

    @staticmethod
    def _clean_filename(raw: str) -> str | None:
        name = raw.strip().strip("\"'")
        name = re.sub(r'[<>:"/\\|?*]', "", name).strip()
        if not name or ".." in name:
            return None
        return name[:80]

    def parse_task(self, message: str) -> dict[str, Any] | None:
        """Detect whether a user message asks for a laptop task and return a structured spec."""
        text = message.strip()
        low = text.lower()

        # 1. Explicit shell/PowerShell command request (ALWAYS requires confirmation!)
        m_cmd = re.match(
            r"^(?:run|execute|powershell|shell|terminal)\s+(?:command|cmd|ps)?\s*:?\s*(.+)$",
            text,
            flags=re.IGNORECASE,
        )
        if m_cmd and len(m_cmd.group(1).strip()) >= 2:
            raw_cmd = m_cmd.group(1).strip().strip("`")
            if self._is_hard_blocked(raw_cmd):
                return {"tool": "blocked", "command": raw_cmd, "reason": "Blocked for safety (destructive or sensitive command)."}
            return {"tool": "run_command", "command": raw_cmd, "risk": "high"}

        # 2. Dangerous system power words (blocked/confirmation)
        if any(p in low for p in ("shut down my laptop", "shutdown my pc", "shutdown laptop", "restart my laptop", "reboot my pc", "format c:", "delete system32")):
            return {"tool": "blocked", "command": text, "reason": "Power/destructive system operations are blocked for your safety."}

        if any(p in low for p in ("lock my laptop", "lock my screen", "lock the screen", "lock pc")):
            return {"tool": "lock_screen", "risk": "high"}

        # 3. Close application (confirmation required so unsaved work isn't lost)
        m_close = re.match(r"^(?:close|quit|exit|kill)\s+([a-zA-Z0-9 ._-]+?)(?:\s+app|\s+please)?$", low)
        if m_close:
            app_name = m_close.group(1).strip()
            if app_name in {"notepad", "calculator", "calc", "paint", "mspaint", "chrome", "edge", "explorer"}:
                return {"tool": "close_app", "app": app_name, "risk": "high"}

        # 4. Screenshot
        if any(p in low for p in ("take a screenshot", "take screenshot", "capture screen", "screenshot my screen", "save screenshot")):
            return {"tool": "screenshot", "risk": "low"}

        # 5. System status (battery, CPU, RAM, disk, clock)
        if any(p in low for p in ("check battery", "battery status", "battery level", "my battery", "check cpu", "cpu usage", "check ram", "ram usage", "memory usage", "disk space", "check disk", "system info", "laptop status", "pc status", "computer status", "system status")):
            return {"tool": "system_info", "query": low, "risk": "low"}

        # 6. Clipboard
        if any(p in low for p in ("read clipboard", "what is in my clipboard", "what's in my clipboard", "show clipboard", "check clipboard")):
            return {"tool": "clipboard_read", "risk": "low"}
        m_clip = re.match(r"^(?:copy|set clipboard(?: to)?)\s+(.+?)(?:\s+to clipboard)?$", text, flags=re.IGNORECASE)
        if m_clip and ("clipboard" in low or low.startswith("copy ")):
            val = m_clip.group(1).strip().strip("\"'")
            if val:
                return {"tool": "clipboard_write", "value": val[:1000], "risk": "low"}

        # 7. Volume controls
        if any(p in low for p in ("mute volume", "mute audio", "mute sound", "unmute")):
            return {"tool": "media_key", "key": "mute", "risk": "low"}
        if any(p in low for p in ("volume up", "turn up volume", "increase volume", "louder")):
            return {"tool": "media_key", "key": "volume_up", "risk": "low"}
        if any(p in low for p in ("volume down", "turn down volume", "decrease volume", "quieter")):
            return {"tool": "media_key", "key": "volume_down", "risk": "low"}

        # 8. Open YouTube / Google search in browser
        m_yt = re.match(r"^(?:search|play)\s+(?:on\s+)?youtube\s+(?:for\s+)?(.+)$", text, flags=re.IGNORECASE)
        if m_yt:
            return {"tool": "open_url", "url": f"https://www.youtube.com/results?search_query={m_yt.group(1).strip().replace(' ', '+')}", "label": f"YouTube search: {m_yt.group(1).strip()}", "risk": "low"}
        m_gg = re.match(r"^(?:open google and search|google in browser|search in browser for|search browser for)\s+(.+)$", text, flags=re.IGNORECASE)
        if m_gg:
            return {"tool": "open_url", "url": f"https://www.google.com/search?q={m_gg.group(1).strip().replace(' ', '+')}", "label": f"Google search: {m_gg.group(1).strip()}", "risk": "low"}

        # 9. Open allowlisted app, site, or direct URL
        m_open = re.match(r"^(?:open|launch|start)\s+(.+?)(?:\s+please|\s+for me)?$", text, flags=re.IGNORECASE)
        if m_open:
            target = m_open.group(1).strip().strip("\"'")
            t_low = target.lower()
            if t_low.startswith(("http://", "https://")):
                return {"tool": "open_url", "url": target, "label": target, "risk": "low"}
            if t_low in self.SITE_ALLOWLIST:
                return {"tool": "open_url", "url": self.SITE_ALLOWLIST[t_low], "label": target.title(), "risk": "low"}
            if t_low in self.APP_ALLOWLIST:
                return {"tool": "open_app", "app": t_low, "risk": "low"}
            if t_low in {"desktop", "downloads", "documents", "project folder", "elysium folder"}:
                folder = self._resolve_folder_alias(t_low)
                return {"tool": "open_folder", "path": str(folder), "risk": "low"}

        # 10. Create folder
        m_mkdir = re.match(
            r"^(?:create|make)\s+(?:a\s+)?folder\s+(?:named\s+|called\s+)?([^\s\"']+|\"[^\"]+\")\s+(?:on|in)\s+(?:my\s+)?(desktop|documents|downloads|project|elysium)$",
            text,
            flags=re.IGNORECASE,
        )
        if m_mkdir:
            folder_name = self._clean_filename(m_mkdir.group(1))
            base = self._resolve_folder_alias(m_mkdir.group(2))
            if folder_name:
                return {"tool": "create_folder", "path": str(base / folder_name), "risk": "low"}

        # 11. Create / write note or text file
        m_note = re.match(
            r"^(?:create|write|save)\s+(?:a\s+)?(?:note|file|text file)\s+(?:named\s+|called\s+)?([a-zA-Z0-9._-]+)(?:\s+(?:on|in)\s+(?:my\s+)?(desktop|documents|downloads|project|elysium))?\s+(?:saying|with|content|text)\s*:?\s*(.+)$",
            text,
            flags=re.IGNORECASE,
        )
        if m_note:
            fname = self._clean_filename(m_note.group(1))
            base = self._resolve_folder_alias(m_note.group(2) or "desktop")
            content = m_note.group(3).strip()
            if fname:
                if Path(fname).suffix.lower() not in {".txt", ".md", ".csv", ".log", ".json"}:
                    fname += ".txt"
                return {"tool": "write_note", "path": str(base / fname), "content": content, "risk": "low"}

        # 12. List / find files in safe folders
        m_list = re.match(
            r"^(?:list|show)\s+(?:all\s+)?files\s+(?:on|in)\s+(?:my\s+)?(desktop|documents|downloads|project|elysium)(?:\s+folder)?$",
            low,
        )
        if m_list:
            return {"tool": "list_files", "path": str(self._resolve_folder_alias(m_list.group(1))), "risk": "low"}

        m_find = re.match(
            r"^(?:find|search)\s+([a-zA-Z0-9.*_-]+)\s+files\s+(?:on|in)\s+(?:my\s+)?(desktop|documents|downloads|project|elysium)$",
            low,
        )
        if m_find:
            return {
                "tool": "find_files",
                "pattern": m_find.group(1).strip(),
                "path": str(self._resolve_folder_alias(m_find.group(2))),
                "risk": "low",
            }

        # 13. Read safe text file inside allowed roots
        m_read = re.match(
            r"^(?:read|open|show)\s+(?:the\s+)?file\s+(.+)$",
            text,
            flags=re.IGNORECASE,
        )
        if m_read:
            raw_path = m_read.group(1).strip().strip("\"'")
            if raw_path.lower().startswith(("http://", "https://")):
                return None  # Let ChatEngine handle web URLs
            target = Path(raw_path)
            if not target.is_absolute():
                target = ROOT_DIR / target
            return {"tool": "read_file", "path": str(target), "risk": "low"}

        return None

    def handle_message(
        self,
        message: str,
        citizen_name: str,
        allow_agent: bool = False,
    ) -> dict[str, Any] | None:
        """Detect a laptop task in `message`; execute low-risk ones or queue high-risk for confirmation."""
        spec = self.parse_task(message)
        if spec is None:
            return None

        action_id = self._next_id()
        ts = self._now_iso()

        if not allow_agent:
            return self._record({
                "action_id": action_id,
                "citizen_name": citizen_name,
                "instruction": message,
                "tool": spec["tool"],
                "status": "blocked",
                "risk": spec.get("risk", "low"),
                "requires_confirmation": False,
                "summary": "Laptop Agent is currently turned OFF.",
                "output": "Enable the 'Laptop Agent' toggle in the chat header (or pass --agent in CLI) to allow me to perform tasks on your laptop.",
                "timestamp": ts,
            })

        if spec["tool"] == "blocked":
            return self._record({
                "action_id": action_id,
                "citizen_name": citizen_name,
                "instruction": message,
                "tool": "blocked",
                "status": "blocked",
                "risk": "high",
                "requires_confirmation": False,
                "summary": spec["reason"],
                "output": spec.get("command", ""),
                "timestamp": ts,
            })

        if spec.get("risk") == "high":
            desc = self._describe_pending(spec)
            entry = {
                "action_id": action_id,
                "citizen_name": citizen_name,
                "instruction": message,
                "tool": spec["tool"],
                "status": "needs_confirmation",
                "risk": "high",
                "requires_confirmation": True,
                "summary": desc,
                "output": spec.get("command") or spec.get("app") or spec["tool"],
                "spec": spec,
                "timestamp": ts,
            }
            self.pending[action_id] = entry
            self._record({k: v for k, v in entry.items() if k != "spec"})
            return {k: v for k, v in entry.items() if k != "spec"}

        return self._run_spec(action_id, citizen_name, message, spec, ts)

    def execute_pending(self, action_id: str, approved: bool = True) -> dict[str, Any]:
        """Approve or cancel a queued high-risk laptop task."""
        pending_entry = self.pending.pop(action_id, None)
        if pending_entry is None:
            raise KeyError(f"Pending action {action_id} not found.")

        ts = self._now_iso()
        if not approved:
            return self._record({
                "action_id": action_id,
                "citizen_name": pending_entry["citizen_name"],
                "instruction": pending_entry["instruction"],
                "tool": pending_entry["tool"],
                "status": "cancelled",
                "risk": "high",
                "requires_confirmation": False,
                "summary": f"Cancelled: {pending_entry['summary']}",
                "output": "",
                "timestamp": ts,
            })

        return self._run_spec(
            action_id=action_id,
            citizen_name=pending_entry["citizen_name"],
            instruction=pending_entry["instruction"],
            spec=pending_entry["spec"],
            ts=ts,
        )

    @staticmethod
    def _describe_pending(spec: dict[str, Any]) -> str:
        tool = spec["tool"]
        if tool == "run_command":
            return f"Run PowerShell command: {spec['command']}"
        if tool == "lock_screen":
            return "Lock your Windows screen"
        if tool == "close_app":
            return f"Force-close application: {spec['app']}"
        return f"Execute {tool}"

    def _run_spec(
        self,
        action_id: str,
        citizen_name: str,
        instruction: str,
        spec: dict[str, Any],
        ts: str,
    ) -> dict[str, Any]:
        tool = spec["tool"]
        try:
            summary, output = self._dispatch(spec)
            status = "executed"
        except Exception as exc:
            summary = f"Could not complete {tool}: {exc}"
            output = str(exc)
            status = "failed"

        return self._record({
            "action_id": action_id,
            "citizen_name": citizen_name,
            "instruction": instruction,
            "tool": tool,
            "status": status,
            "risk": spec.get("risk", "low"),
            "requires_confirmation": False,
            "summary": summary,
            "output": output[:1800],
            "timestamp": ts,
        })

    def _dispatch(self, spec: dict[str, Any]) -> tuple[str, str]:
        tool = spec["tool"]

        if tool == "open_app":
            label, cmd = self.APP_ALLOWLIST[spec["app"]]
            if self.dry_run:
                return f"[dry-run] Would open {label}.", f"Command: {' '.join(cmd)}"
            if cmd[0] == "__URL__":
                webbrowser.open(cmd[1])
            else:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Opened {label}.", f"Launched {label}."

        if tool == "open_url":
            url = spec["url"]
            if not url.startswith(("http://", "https://")):
                raise ValueError("Only http/https URLs can be opened.")
            if self.dry_run:
                return f"[dry-run] Would open {spec.get('label', url)}.", url
            webbrowser.open(url)
            return f"Opened {spec.get('label', url)} in your browser.", url

        if tool == "open_folder":
            folder = Path(spec["path"])
            if not self._is_allowed_path(folder):
                raise PermissionError(f"Folder is outside allowed directories: {folder}")
            if self.dry_run:
                return f"[dry-run] Would open folder {folder}.", str(folder)
            os.startfile(str(folder))  # type: ignore[attr-defined]
            return f"Opened folder {folder.name}.", str(folder)

        if tool == "create_folder":
            folder = Path(spec["path"])
            if not self._is_allowed_path(folder):
                raise PermissionError(f"Folder is outside allowed directories: {folder}")
            folder.mkdir(parents=True, exist_ok=True)
            return f"Created folder '{folder.name}'.", str(folder)

        if tool == "write_note":
            target = Path(spec["path"])
            if not self._is_allowed_path(target):
                raise PermissionError(f"File is outside allowed directories: {target}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(spec["content"], encoding="utf-8")
            return f"Saved note '{target.name}'.", f"Path: {target}\nContent: {spec['content'][:300]}"

        if tool == "list_files":
            folder = Path(spec["path"])
            if not self._is_allowed_path(folder) or not folder.exists():
                raise PermissionError(f"Cannot access folder: {folder}")
            entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:30]
            lines = [f"{'[DIR] ' if p.is_dir() else '      '}{p.name}" for p in entries]
            return f"Listed {len(entries)} item(s) in {folder.name}.", "\n".join(lines) or "(empty folder)"

        if tool == "find_files":
            folder = Path(spec["path"])
            if not self._is_allowed_path(folder) or not folder.exists():
                raise PermissionError(f"Cannot access folder: {folder}")
            pat = spec["pattern"]
            if not pat.startswith("*"):
                pat = f"*.{pat.lstrip('.')}" if "." not in pat else f"*{pat}*"
            matches = [p.name for p in folder.glob(pat)][:25]
            return f"Found {len(matches)} matching file(s) in {folder.name}.", "\n".join(matches) or f"No files matched {pat}"

        if tool == "read_file":
            target = Path(spec["path"])
            if not self._is_allowed_path(target):
                raise PermissionError("Reading that path or sensitive file is blocked for safety.")
            if not target.exists() or not target.is_file():
                raise FileNotFoundError(f"File not found: {target}")
            if target.suffix.lower() not in self.SAFE_READ_EXTS:
                raise PermissionError(f"Unsupported file type: {target.suffix}")
            content = target.read_text(encoding="utf-8", errors="replace")[:1500]
            return f"Read '{target.name}'.", content

        if tool == "screenshot":
            self.screenshot_dir.mkdir(parents=True, exist_ok=True)
            out_path = self.screenshot_dir / f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            if self.dry_run:
                return f"[dry-run] Would capture screenshot to {out_path.name}.", str(out_path)
            ps_script = (
                "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
                "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
                "$g=[System.Drawing.Graphics]::FromImage($bmp); "
                "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size); "
                f"$bmp.Save('{str(out_path).replace(chr(39), chr(39)*2)}',[System.Drawing.Imaging.ImageFormat]::Png); "
                "$g.Dispose(); $bmp.Dispose();"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True, timeout=12)
            return f"Captured screenshot to {out_path.name}.", str(out_path)

        if tool == "system_info":
            if self.dry_run:
                return "[dry-run] Collected laptop system status.", f"OS: {platform.system()} {platform.release()}"
            return "Checked your laptop status.", self._collect_system_info()

        if tool == "clipboard_read":
            if self.dry_run:
                return "[dry-run] Read clipboard.", "(dry-run clipboard)"
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                capture_output=True,
                text=True,
                timeout=6,
            )
            return "Read your clipboard.", (res.stdout or "(clipboard is empty)").strip()[:1000]

        if tool == "clipboard_write":
            if self.dry_run:
                return "[dry-run] Copied text to clipboard.", spec["value"]
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $input"],
                input=spec["value"],
                text=True,
                check=True,
                timeout=6,
            )
            return "Copied text to your clipboard.", spec["value"][:300]

        if tool == "media_key":
            vk_map = {"mute": 173, "volume_down": 174, "volume_up": 175}
            vk = vk_map[spec["key"]]
            if self.dry_run:
                return f"[dry-run] Pressed media key: {spec['key']}.", spec["key"]
            ps_script = (
                "$w=New-Object -ComObject WScript.Shell; "
                f"$w.SendKeys([char]{vk})"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True, timeout=6)
            return f"Adjusted system audio ({spec['key'].replace('_', ' ')}).", spec["key"]

        if tool == "lock_screen":
            if self.dry_run:
                return "[dry-run] Would lock Windows screen.", "LockWorkStation"
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=True, timeout=6)
            return "Locked your screen.", "LockWorkStation"

        if tool == "close_app":
            exe_map = {
                "notepad": "notepad.exe",
                "calculator": "CalculatorApp.exe",
                "calc": "CalculatorApp.exe",
                "paint": "mspaint.exe",
                "mspaint": "mspaint.exe",
                "chrome": "chrome.exe",
                "edge": "msedge.exe",
                "explorer": "explorer.exe",
            }
            exe = exe_map[spec["app"]]
            if self.dry_run:
                return f"[dry-run] Would close {spec['app']}.", exe
            res = subprocess.run(["taskkill", "/IM", exe], capture_output=True, text=True, timeout=8)
            return f"Sent close signal to {spec['app']}.", (res.stdout or res.stderr).strip()[:400]

        if tool == "run_command":
            cmd = spec["command"]
            if self._is_hard_blocked(cmd):
                raise PermissionError("Command blocked by safety policy.")
            if self.dry_run:
                return f"[dry-run] Would run PowerShell command.", cmd
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=15,
            )
            combined = ((res.stdout or "") + ("\n" + res.stderr if res.stderr else "")).strip()
            return f"Executed command (exit {res.returncode}).", combined[:1500] or "(no output)"

        raise ValueError(f"Unsupported tool: {tool}")

    @staticmethod
    def _collect_system_info() -> str:
        lines = [f"OS: {platform.system()} {platform.release()} ({platform.machine()})"]
        try:
            total, used, free = shutil.disk_usage(Path.home().anchor or "C:\\")
            lines.append(f"Disk ({Path.home().anchor}): {free / (1024**3):.1f} GB free / {total / (1024**3):.1f} GB total")
        except OSError:
            pass

        ps = (
            "$b = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue; "
            "$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue; "
            "$cpu = (Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Measure-Object -Property LoadPercentage -Average).Average; "
            "if ($b) { 'Battery: ' + $b.EstimatedChargeRemaining + '% (Status ' + $b.BatteryStatus + ')' } else { 'Battery: Desktop / AC Power' }; "
            "if ($cpu -ne $null) { 'CPU Load: ' + [math]::Round($cpu, 1) + '%' }; "
            "if ($os) { 'RAM Free: ' + [math]::Round($os.FreePhysicalMemory/1MB, 2) + ' GB / ' + [math]::Round($os.TotalVisibleMemorySize/1MB, 2) + ' GB' }"
        )
        try:
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=8)
            if res.stdout.strip():
                lines.extend(line.strip() for line in res.stdout.splitlines() if line.strip())
        except Exception:
            pass
        return "\n".join(lines)
