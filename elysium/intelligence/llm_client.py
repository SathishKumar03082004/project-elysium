"""OpenAI LLM wrapper for autonomous citizen reasoning."""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


class LLMClient:
    """Thin wrapper around the OpenAI SDK for structured citizen decision-making."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        timeout: float = 8.0,
        client: Any | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.timeout = timeout
        self._client = client

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key) or self._client is not None

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.api_key, timeout=self.timeout)
        return self._client

    def choose_action(self, prompt_payload: dict[str, Any]) -> dict[str, Any] | None:
        """Query the LLM for a citizen's next activity, location, goal, and thought."""
        if not self.is_configured:
            return None

        system_prompt = (
            "You are the inner mind of an autonomous AI citizen in Project Elysium. "
            "Given the citizen's identity, personality (0-100), needs (0-100 where "
            "hunger and social are higher=worse, while energy/happiness/health/comfort "
            "are higher=better), current time, location, recent memories, and valid "
            "activities, choose the most natural next action.\n"
            "Respond ONLY with valid JSON containing keys: "
            '"activity" (one of the allowed activities), '
            '"location" (one of the allowed locations), '
            '"goal" (2-5 words), and '
            '"thought" (short first-person sentence under 120 chars).'
        )

        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(prompt_payload)},
                ],
                response_format={"type": "json_object"},
                temperature=0.7,
                max_tokens=160,
            )
            content = response.choices[0].message.content
            if not content:
                return None
            return json.loads(content)
        except Exception as exc:
            logger.debug("LLM decision fallback triggered: %s", exc)
            return None
