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

        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(prompt_payload)},
                ],
                response_format={"type": "json_object"},
                temperature=0.75,
                max_tokens=220,
            )
            content = response.choices[0].message.content
            if not content:
                return None
            return json.loads(content)
        except Exception as exc:
            logger.debug("LLM decision fallback triggered: %s", exc)
            return None
