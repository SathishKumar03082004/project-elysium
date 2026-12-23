"""Live internet knowledge fetcher using public Wikipedia and DuckDuckGo JSON APIs."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class WebKnowledgeFetcher:
    """Fetches concise, structured factual summaries from public web knowledge APIs."""

    def __init__(self, timeout: float = 6.0, opener: Any | None = None) -> None:
        self.timeout = timeout
        self._opener = opener

    def _get_json(self, url: str) -> dict[str, Any]:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "ProjectElysium/0.8 (Autonomous AI City Learner)",
                "Accept": "application/json",
            },
        )
        if self._opener is not None:
            with self._opener(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def fetch_topic(self, topic: str) -> dict[str, Any]:
        """Fetch a summary for `topic` from Wikipedia REST API or DuckDuckGo Instant Answer."""
        clean_topic = topic.strip()
        if not clean_topic:
            raise ValueError("Topic cannot be empty.")

        wiki_slug = urllib.parse.quote(clean_topic.replace(" ", "_"))
        wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_slug}"

        try:
            data = self._get_json(wiki_url)
            extract = str(data.get("extract", "")).strip()
            if extract:
                page_url = (
                    data.get("content_urls", {})
                    .get("desktop", {})
                    .get("page", wiki_url)
                )
                return {
                    "title": str(data.get("title", clean_topic)),
                    "summary": extract,
                    "url": page_url,
                    "source": "wikipedia",
                }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            pass

        ddg_q = urllib.parse.quote_plus(clean_topic)
        ddg_url = f"https://api.duckduckgo.com/?q={ddg_q}&format=json&no_html=1&skip_disambig=1"
        try:
            data = self._get_json(ddg_url)
            abstract = str(data.get("AbstractText", "")).strip()
            if abstract:
                return {
                    "title": str(data.get("Heading", clean_topic)) or clean_topic,
                    "summary": abstract,
                    "url": str(data.get("AbstractURL", ddg_url)),
                    "source": "duckduckgo",
                }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            pass

        raise ConnectionError(
            f"Could not fetch internet knowledge for '{clean_topic}'. "
            "Check your network connection or try a broader topic."
        )
