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

    def _fetch_wiki_summary(self, title: str) -> dict[str, Any] | None:
        clean = title.strip()
        if clean:
            clean = clean[0].upper() + clean[1:]
        wiki_slug = urllib.parse.quote(clean.replace(" ", "_"))
        wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_slug}"
        try:
            data = self._get_json(wiki_url)
            if str(data.get("type", "")).lower() == "disambiguation":
                return None
            extract = str(data.get("extract", "")).strip()
            if extract:
                page_url = (
                    data.get("content_urls", {})
                    .get("desktop", {})
                    .get("page", wiki_url)
                )
                return {
                    "title": str(data.get("title", title)),
                    "summary": extract,
                    "url": page_url,
                    "source": "wikipedia",
                }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            return None
        return None

    def _search_wiki_titles(self, query: str, limit: int = 3) -> list[str]:
        encoded = urllib.parse.quote_plus(query.strip())
        search_url = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=search"
            f"&srsearch={encoded}&format=json&srlimit={limit}"
        )
        try:
            data = self._get_json(search_url)
            hits = data.get("query", {}).get("search", [])
            return [str(h.get("title", "")).strip() for h in hits if h.get("title")]
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            return []

    def fetch_topic(self, topic: str) -> dict[str, Any]:
        """Fetch a summary for `topic` via Wikipedia REST, Wikipedia Search, or DuckDuckGo."""
        clean_topic = topic.strip()
        if not clean_topic:
            raise ValueError("Topic cannot be empty.")

        # 1. Exact Wikipedia article summary
        direct = self._fetch_wiki_summary(clean_topic)
        if direct is not None:
            return direct

        # 2. Wikipedia full-text search fallback (handles natural-language queries & disambiguation)
        for candidate_title in self._search_wiki_titles(clean_topic, limit=3):
            if candidate_title.lower() == clean_topic.lower():
                continue
            found = self._fetch_wiki_summary(candidate_title)
            if found is not None:
                return found

        # 3. DuckDuckGo Instant Answer API fallback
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
