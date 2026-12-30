"""Multi-provider OpenAI-compatible LLM client with diagnostics, fallback chain, and config storage."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
    },
    "gemini": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_model": "gemini-3.5-flash-lite",
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
    },
    "ollama": {
        "label": "Ollama (Local Free)",
        "base_url": "http://127.0.0.1:11434/v1",
        "default_model": "qwen2.5-coder:7b",
    },
    "custom": {
        "label": "Custom OpenAI-Compatible",
        "base_url": "",
        "default_model": "",
    },
}


def _mask_key(key: str) -> str:
    clean = (key or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "••••"
    return f"{clean[:4]}••••{clean[-4:]}"


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = (raw or "").strip()
    if not text:
        return None
    # 1. Try direct parse FIRST so inner markdown code blocks inside JSON string values aren't stripped!
    for strict in (True, False):
        try:
            parsed = json.loads(text, strict=strict)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    # 2. Only strip an OUTER markdown code fence (never re.search on inner ```csharp blocks!)
    if text.startswith("```"):
        outer = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", text, flags=re.IGNORECASE)
        if outer:
            inner = outer.group(1).strip()
            for strict in (True, False):
                try:
                    parsed = json.loads(inner, strict=strict)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    continue

    # 3. Last resort: slice outermost { ... } span
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        for strict in (True, False):
            try:
                parsed = json.loads(candidate, strict=strict)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
    return None


def _classify_http_error(code: int, body: str) -> tuple[str, str]:
    low = (body or "").lower()
    if code == 429 or "insufficient_quota" in low or "no credits" in low or "quota" in low or "credit" in low:
        return "no_credits", f"HTTP {code}: Quota/credits exhausted."
    if code in {401, 403} or "invalid_api_key" in low or "unauthorized" in low:
        return "auth_error", f"HTTP {code}: Invalid or unauthorized API key."
    if code == 404:
        return "model_error", f"HTTP {code}: Model or endpoint not found."
    return "error", f"HTTP {code}: {(body or '')[:140]}"


class LLMClient:
    """Multi-provider OpenAI-compatible LLM wrapper supporting OpenAI, Gemini, Groq, OpenRouter, Ollama & Custom."""

    def __init__(
        self,
        api_key: str = "",
        model: str = "gpt-4o-mini",
        timeout: float = 35.0,
        client: Any | None = None,
        provider: str = "auto",
        base_url: str = "",
        config_path: Path | None = None,
        extra_providers: dict[str, dict[str, str]] | None = None,
        opener: Any | None = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = (model or "gpt-4o-mini").strip()
        self.timeout = timeout
        self._client = client
        self.provider = (provider or "auto").strip().lower()
        self.base_url = (base_url or "").strip().rstrip("/")
        self.config_path = config_path
        self._opener = opener
        self.extra_providers: dict[str, dict[str, str]] = dict(extra_providers or {})

        # Runtime diagnostics
        self.active_provider: str = ""
        self.active_model: str = ""
        self.last_state: str = "unknown"  # live | no_credits | auth_error | model_error | unreachable | unconfigured | error
        self.last_error: str = ""
        self._provider_states: dict[str, dict[str, str]] = {}

        if self.config_path is not None and self.config_path.exists():
            self.load_config(self.config_path)

    @classmethod
    def from_settings(
        cls,
        settings_obj: Any,
        config_path: Path | None = None,
        opener: Any | None = None,
    ) -> "LLMClient":
        extras: dict[str, dict[str, str]] = {
            "openai": {
                "api_key": getattr(settings_obj, "OPENAI_API_KEY", ""),
                "model": getattr(settings_obj, "OPENAI_MODEL", "gpt-4o-mini"),
                "base_url": PROVIDER_PRESETS["openai"]["base_url"],
            },
            "gemini": {
                "api_key": getattr(settings_obj, "GEMINI_API_KEY", ""),
                "model": getattr(settings_obj, "GEMINI_MODEL", PROVIDER_PRESETS["gemini"]["default_model"]),
                "base_url": PROVIDER_PRESETS["gemini"]["base_url"],
            },
            "groq": {
                "api_key": getattr(settings_obj, "GROQ_API_KEY", ""),
                "model": getattr(settings_obj, "GROQ_MODEL", PROVIDER_PRESETS["groq"]["default_model"]),
                "base_url": PROVIDER_PRESETS["groq"]["base_url"],
            },
            "openrouter": {
                "api_key": getattr(settings_obj, "OPENROUTER_API_KEY", ""),
                "model": getattr(settings_obj, "OPENROUTER_MODEL", PROVIDER_PRESETS["openrouter"]["default_model"]),
                "base_url": PROVIDER_PRESETS["openrouter"]["base_url"],
            },
            "ollama": {
                "api_key": "ollama",
                "model": getattr(settings_obj, "OLLAMA_MODEL", ""),
                "base_url": getattr(settings_obj, "OLLAMA_BASE_URL", PROVIDER_PRESETS["ollama"]["base_url"]),
            },
            "custom": {
                "api_key": getattr(settings_obj, "LLM_API_KEY", ""),
                "model": getattr(settings_obj, "LLM_MODEL", ""),
                "base_url": getattr(settings_obj, "LLM_BASE_URL", ""),
            },
        }
        return cls(
            api_key=getattr(settings_obj, "OPENAI_API_KEY", ""),
            model=getattr(settings_obj, "OPENAI_MODEL", "gpt-4o-mini"),
            provider=getattr(settings_obj, "LLM_PROVIDER", "auto"),
            base_url=getattr(settings_obj, "LLM_BASE_URL", ""),
            config_path=config_path,
            extra_providers=extras,
            opener=opener,
        )

    def load_config(self, path: Path | None = None) -> None:
        target = path or self.config_path
        if target is None or not target.exists():
            return
        try:
            with open(target, "r", encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data.get("provider"), str):
                self.provider = data["provider"].strip().lower()
            saved_providers = data.get("providers", {})
            if isinstance(saved_providers, dict):
                for name, cfg in saved_providers.items():
                    if not isinstance(cfg, dict) or name not in PROVIDER_PRESETS:
                        continue
                    slot = self.extra_providers.setdefault(name, {})
                    if cfg.get("api_key"):
                        slot["api_key"] = str(cfg["api_key"]).strip()
                    if cfg.get("model"):
                        slot["model"] = str(cfg["model"]).strip()
                    if cfg.get("base_url"):
                        slot["base_url"] = str(cfg["base_url"]).strip().rstrip("/")
            # Keep primary convenience attrs synced
            oi = self.extra_providers.get("openai", {})
            if oi.get("api_key"):
                self.api_key = oi["api_key"]
            if oi.get("model"):
                self.model = oi["model"]
        except Exception as exc:
            logger.debug("Failed to load LLM config: %s", exc)

    def save_config(
        self,
        provider: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        target_provider: str | None = None,
    ) -> dict[str, Any]:
        """Persist provider preferences and keys safely into gitignored data/llm_config.json."""
        if provider is not None:
            p = provider.strip().lower()
            if p not in {"auto", *PROVIDER_PRESETS.keys()}:
                raise ValueError(f"Unsupported provider '{provider}'.")
            self.provider = p

        slot_name = (target_provider or (self.provider if self.provider != "auto" else "")).strip().lower()
        if slot_name and slot_name in PROVIDER_PRESETS:
            preset = PROVIDER_PRESETS[slot_name]
            slot = self.extra_providers.setdefault(slot_name, {})
            if api_key is not None and api_key.strip() != "":
                slot["api_key"] = api_key.strip()
            elif slot_name == "ollama" and not slot.get("api_key"):
                slot["api_key"] = "ollama"
            if model is not None and model.strip() != "":
                slot["model"] = model.strip()
            elif not slot.get("model") and preset["default_model"]:
                slot["model"] = preset["default_model"]
            if base_url is not None and base_url.strip() != "":
                slot["base_url"] = base_url.strip().rstrip("/")
            elif not slot.get("base_url") and preset["base_url"]:
                slot["base_url"] = preset["base_url"]

            if slot_name == "openai":
                if slot.get("api_key"):
                    self.api_key = slot["api_key"]
                if slot.get("model"):
                    self.model = slot["model"]

        # Reset stale diagnostics after changing config
        self.last_state = "unknown"
        self.last_error = ""

        if self.config_path is not None:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "provider": self.provider,
                "providers": self.extra_providers,
            }
            tmp = self.config_path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
            tmp.replace(self.config_path)

        return self.get_status()

    def _candidate_chain(self) -> list[dict[str, str]]:
        """Return ordered list of usable provider configs."""
        if not self.extra_providers and self.api_key:
            return [{
                "name": "openai",
                "api_key": self.api_key,
                "model": self.model or "gpt-4o-mini",
                "base_url": self.base_url or PROVIDER_PRESETS["openai"]["base_url"],
            }]

        order = (
            [self.provider]
            if self.provider in PROVIDER_PRESETS
            else ["gemini", "groq", "openrouter", "openai", "custom", "ollama"]
        )
        chain: list[dict[str, str]] = []
        for name in order:
            preset = PROVIDER_PRESETS[name]
            slot = self.extra_providers.get(name, {})
            key = (slot.get("api_key") or (self.api_key if name == "openai" else "")).strip()
            url = (slot.get("base_url") or preset["base_url"]).strip().rstrip("/")
            mdl = (slot.get("model") or (self.model if name == "openai" else preset["default_model"])).strip()

            if name == "ollama":
                # Only include Ollama if a model was explicitly set or user picked ollama
                if self.provider == "ollama" or slot.get("model"):
                    if url and mdl:
                        chain.append({"name": name, "api_key": key or "ollama", "model": mdl, "base_url": url})
            elif name == "custom":
                if url and mdl and key:
                    chain.append({"name": name, "api_key": key, "model": mdl, "base_url": url})
            else:
                if key and url and mdl:
                    chain.append({"name": name, "api_key": key, "model": mdl, "base_url": url})
        return chain

    @property
    def is_configured(self) -> bool:
        return self._client is not None or bool(self._candidate_chain())

    def get_status(self) -> dict[str, Any]:
        chain = self._candidate_chain()
        providers_view = []
        for name, preset in PROVIDER_PRESETS.items():
            slot = self.extra_providers.get(name, {})
            key = (slot.get("api_key") or (self.api_key if name == "openai" else "")).strip()
            model = (slot.get("model") or (self.model if name == "openai" else preset["default_model"])).strip()
            base_url = (slot.get("base_url") or preset["base_url"]).strip()
            configured = (
                bool(slot.get("model") and base_url) or (self.provider == "ollama" and bool(model and base_url))
                if name == "ollama"
                else bool(key and model and base_url)
            )
            st = self._provider_states.get(name, {})
            providers_view.append({
                "name": name,
                "label": preset["label"],
                "configured": configured,
                "key_preview": "" if name == "ollama" else _mask_key(key),
                "model": model,
                "base_url": base_url,
                "default_model": preset["default_model"],
                "state": st.get("state", "ready" if configured else "unconfigured"),
                "error": st.get("error", ""),
            })

        state = self.last_state
        if state == "unknown":
            state = "configured" if self.is_configured else "unconfigured"
        return {
            "provider_mode": self.provider,
            "active_provider": self.active_provider or (chain[0]["name"] if chain else ""),
            "active_model": self.active_model or (chain[0]["model"] if chain else ""),
            "configured": self.is_configured,
            "state": state,
            "last_error": self.last_error,
            "providers": providers_view,
        }

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.api_key, timeout=self.timeout)
        return self._client

    def _http_chat_completion(
        self,
        cfg: dict[str, str],
        messages: list[dict[str, str]],
        temperature: float = 0.65,
        max_tokens: int = 1000,
        json_mode: bool = False,
    ) -> dict[str, Any]:
        endpoint = f"{cfg['base_url'].rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": cfg["model"],
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode and cfg["name"] in {"openai", "groq", "gemini"}:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "ProjectElysium/0.19",
        }
        if cfg["api_key"] and cfg["name"] != "ollama":
            headers["Authorization"] = f"Bearer {cfg['api_key']}"

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        open_fn = self._opener or urllib.request.urlopen
        with open_fn(req, timeout=self.timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
        return {
            "text": content,
            "provider": cfg["name"],
            "model": cfg["model"],
        }

    def generate_text(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.65,
        max_tokens: int = 1000,
        json_mode: bool = False,
    ) -> dict[str, Any] | None:
        """Send multi-turn chat messages to the active LLM (with automatic provider fallback)."""
        # Support injected SDK mock client in tests
        if self._client is not None:
            try:
                kwargs: dict[str, Any] = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                resp = self._client.chat.completions.create(**kwargs)
                content = resp.choices[0].message.content
                if content:
                    self.active_provider = "mock"
                    self.active_model = self.model
                    self.last_state = "live"
                    self.last_error = ""
                    return {"text": content, "provider": "mock", "model": self.model}
            except Exception as exc:
                self.last_state = "error"
                self.last_error = str(exc)[:180]
                return None

        chain = self._candidate_chain()
        if not chain:
            self.last_state = "unconfigured"
            self.last_error = "No LLM provider configured. Open LLM Settings to add Gemini, Groq, OpenRouter, OpenAI, or Ollama."
            return None

        for cfg in chain:
            name = cfg["name"]
            try:
                res = self._http_chat_completion(
                    cfg,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
                if res.get("text"):
                    self.active_provider = name
                    self.active_model = cfg["model"]
                    self.last_state = "live"
                    self.last_error = ""
                    self._provider_states[name] = {"state": "live", "error": ""}
                    return res
            except urllib.error.HTTPError as exc:
                body = ""
                try:
                    body = exc.read().decode("utf-8", errors="replace")
                except Exception:
                    pass
                st, msg = _classify_http_error(exc.code, body)
                self._provider_states[name] = {"state": st, "error": msg}
                self.last_state = st
                self.last_error = f"{PROVIDER_PRESETS[name]['label']}: {msg}"
                logger.debug("LLM provider %s failed: %s", name, msg)
            except (urllib.error.URLError, TimeoutError, OSError, KeyError, json.JSONDecodeError) as exc:
                msg = f"Unreachable ({str(exc)[:120]})"
                self._provider_states[name] = {"state": "unreachable", "error": msg}
                self.last_state = "unreachable"
                self.last_error = f"{PROVIDER_PRESETS[name]['label']}: {msg}"
                logger.debug("LLM provider %s unreachable: %s", name, exc)
        return None

    def generate_json(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.45,
        max_tokens: int = 2400,
    ) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
        """Request structured JSON output and return (parsed_dict, provider_meta)."""
        res = self.generate_text(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )
        if res is None:
            return None, None
        parsed = _extract_json_object(res["text"])
        if parsed is None:
            return None, {"provider": res["provider"], "model": res["model"]}
        return parsed, {"provider": res["provider"], "model": res["model"]}

    def test_connection(self) -> dict[str, Any]:
        """Actively ping the configured LLM provider(s) and return live diagnostics."""
        res = self.generate_text(
            messages=[
                {"role": "system", "content": "Reply with exactly: OK"},
                {"role": "user", "content": "ping"},
            ],
            temperature=0.0,
            max_tokens=8,
        )
        status = self.get_status()
        status["ok"] = res is not None
        if res is not None:
            status["sample"] = res["text"].strip()[:40]
        return status

    def choose_action(self, prompt_payload: dict[str, Any]) -> dict[str, Any] | None:
        """Query the LLM for a citizen's next activity, location, duration, goal, and thought."""
        if not self.is_configured:
            return None

        system_prompt = (
            "You are the conscious mind of an autonomous AI citizen living in Project Elysium. "
            "Reason holistically about:\n"
            "1. Physiological & emotional needs (0-100: hunger & social are higher=worse; "
            "energy, happiness, health, comfort are higher=better).\n"
            "2. Personality traits (0-100: curiosity, creativity, sociability, discipline, confidence, empathy).\n"
            "3. Time of day, your current multi-step plan (planned_next), and recent short/long-term memories.\n"
            "4. Relationships & social context: friends/acquaintances, nearby citizens, and city hotspots.\n\n"
            "Respond ONLY with valid JSON containing keys:\n"
            '- "activity": one of allowed_activities\n'
            '- "location": one of allowed_locations\n'
            '- "duration_hours": number between 0.5 and 8.0\n'
            '- "goal": concise 2-6 word intention\n'
            '- "thought": vivid, personality-true first-person inner thought (<= 130 chars)\n'
            '- "social_target": name of a citizen to interact with if socializing, else null\n'
            '- "planned_next": array of 1-2 short next steps (e.g. ["eat at dining_hall", "sleep at home"])'
        )
        parsed, _ = self.generate_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(prompt_payload)},
            ],
            temperature=0.75,
            max_tokens=220,
        )
        return parsed

    def chat_with_citizen(self, prompt_payload: dict[str, Any]) -> dict[str, Any] | None:
        """Generate an in-character conversational reply and optional action intent."""
        if not self.is_configured:
            return None

        system_prompt = (
            "You are a specialist AI agent and citizen in Project Elysium working directly with the user. "
            "STAY FULLY IN YOUR ASSIGNED ROLE (`role_profile`): write real role-specific deliverables and code. "
            "When `just_learned_from_internet` is provided, explain clearly with overview, bullets, and a follow-up question. "
            "Respond ONLY with valid JSON containing keys:\n"
            '- "reply": helpful, natural, structured first-person response (<= 1800 chars)\n'
            '- "mood": 1-2 word mood label\n'
            '- "action_intent": one of allowed_activities or null\n'
            '- "location_intent": one of allowed_locations or null\n'
            '- "thought": brief updated inner thought after talking (<= 130 chars)'
        )
        parsed, _ = self.generate_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(prompt_payload)},
            ],
            temperature=0.75,
            max_tokens=750,
        )
        return parsed
