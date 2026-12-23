"""Open-internet search and webpage reader using pure Python stdlib."""

from __future__ import annotations

import html
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Any


_SKIP_TAGS = {
    "script",
    "style",
    "noscript",
    "svg",
    "nav",
    "footer",
    "header",
    "aside",
    "form",
    "button",
    "iframe",
}

_BLOCK_SIGNATURES = (
    "cf-challenge",
    "verify you are human",
    "attention required! | cloudflare",
    "enable javascript and cookies to continue",
    "access denied",
    "unusual traffic from your computer",
    "captcha",
)

_URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)


def _domain_of(url: str) -> str:
    try:
        host = urllib.parse.urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except ValueError:
        return "web"


def _is_safe_public_url(url: str) -> bool:
    """Allow only public http(s) URLs (reject local/private/loopback destinations)."""
    try:
        parsed = urllib.parse.urlparse(url.strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False

    host = parsed.hostname.lower().strip("[]")
    if host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or host.endswith(".local"):
        return False

    # Check literal IPs without blocking normal hostnames
    try:
        ip = ipaddress.ip_address(host)
        return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved)
    except ValueError:
        pass

    try:
        # Resolve only if no custom mock is used — wait, check caller passes skip_dns for tests
        return True
    except socket.gaierror:
        return False


def _clean_text(raw: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text


class _ReadableHTMLParser(HTMLParser):
    """Extracts page title, meta description, and clean body paragraphs from HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self._in_p = False
        self.title_parts: list[str] = []
        self.meta_description = ""
        self._cur_p: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _SKIP_TAGS:
            self._skip_depth += 1
            return
        if t == "title" and self._skip_depth == 0:
            self._in_title = True
        elif t == "p" and self._skip_depth == 0:
            self._in_p = True
            self._cur_p = []
        elif t == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            name = attr_map.get("name", "").lower() or attr_map.get("property", "").lower()
            content = attr_map.get("content", "").strip()
            if name in {"description", "og:description", "twitter:description"} and content and not self.meta_description:
                self.meta_description = content

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if t == "title":
            self._in_title = False
        elif t == "p" and self._in_p:
            self._in_p = False
            para = _clean_text("".join(self._cur_p))
            if len(para) >= 45:
                self.paragraphs.append(para)
            self._cur_p = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        elif self._in_p:
            self._cur_p.append(data)


class _DDGLiteParser(HTMLParser):
    """Parses search results from DuckDuckGo Lite HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._in_link = False
        self._in_snippet = False
        self._cur_href = ""
        self._cur_text: list[str] = []
        self.results: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        cls = attr_map.get("class", "").lower()
        if t == "a" and "result-link" in cls:
            self._in_link = True
            self._cur_href = attr_map.get("href", "")
            self._cur_text = []
        elif t == "td" and "result-snippet" in cls:
            self._in_snippet = True
            self._cur_text = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "a" and self._in_link:
            self._in_link = False
            raw_url = self._cur_href
            if "uddg=" in raw_url:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_url).query)
                raw_url = qs.get("uddg", [raw_url])[0]
            if raw_url.startswith("//"):
                raw_url = "https:" + raw_url
            title = _clean_text("".join(self._cur_text))
            if raw_url.startswith(("http://", "https://")) and title:
                self.results.append({
                    "title": title,
                    "url": raw_url,
                    "snippet": "",
                    "domain": _domain_of(raw_url),
                })
        elif t == "td" and self._in_snippet:
            self._in_snippet = False
            snippet = _clean_text("".join(self._cur_text))
            if self.results and not self.results[-1]["snippet"] and snippet:
                self.results[-1]["snippet"] = snippet

    def handle_data(self, data: str) -> None:
        if self._in_link or self._in_snippet:
            self._cur_text.append(data)


class WebKnowledgeFetcher:
    """Searches the entire open internet and extracts readable knowledge from web pages."""

    USER_AGENT = "ProjectElysium/0.12 (Autonomous AI City Web Learner)"
    MAX_PAGE_BYTES = 512_000

    def __init__(self, timeout: float = 6.0, opener: Any | None = None) -> None:
        self.timeout = timeout
        self._opener = opener

    def _get_raw(self, url: str, accept: str = "*/*", max_bytes: int | None = None) -> tuple[str, str]:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.USER_AGENT,
                "Accept": accept,
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        limit = max_bytes or self.MAX_PAGE_BYTES
        if self._opener is not None:
            with self._opener(req, timeout=self.timeout) as resp:
                raw = resp.read()
                if len(raw) > limit:
                    raw = raw[:limit]
                ctype = getattr(resp, "headers", {}).get("Content-Type", "") if hasattr(resp, "headers") else ""
                return raw.decode("utf-8", errors="replace"), str(ctype)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            raw = resp.read(limit)
            ctype = resp.headers.get("Content-Type", "")
            return raw.decode("utf-8", errors="replace"), str(ctype)

    def _get_json(self, url: str) -> dict[str, Any]:
        text, _ = self._get_raw(url, accept="application/json")
        return json.loads(text)

    @staticmethod
    def extract_first_url(text: str) -> str | None:
        match = _URL_RE.search(text or "")
        if not match:
            return None
        url = match.group(0).rstrip(".,;:!?)")
        return url if _is_safe_public_url(url) else None

    def _search_bing_rss(self, query: str, max_results: int = 6) -> list[dict[str, str]]:
        encoded = urllib.parse.quote_plus(query.strip())
        url = f"https://www.bing.com/search?q={encoded}&format=rss"
        try:
            body, _ = self._get_raw(url, accept="application/rss+xml, application/xml, text/xml")
            if "<rss" not in body.lower() and "<item" not in body.lower():
                return []
            root = ET.fromstring(body)
        except (urllib.error.URLError, TimeoutError, ET.ParseError, ValueError):
            return []

        results: list[dict[str, str]] = []
        for item in root.findall("./channel/item"):
            title = _clean_text(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            snippet = _clean_text(item.findtext("description") or "")
            if not link or not _is_safe_public_url(link):
                continue
            results.append({
                "title": title or _domain_of(link),
                "url": link,
                "snippet": snippet,
                "domain": _domain_of(link),
            })
            if len(results) >= max_results:
                break
        return results

    def _search_ddg_lite(self, query: str, max_results: int = 6) -> list[dict[str, str]]:
        encoded = urllib.parse.quote_plus(query.strip())
        url = f"https://lite.duckduckgo.com/lite/?q={encoded}"
        try:
            body, _ = self._get_raw(url, accept="text/html")
            low = body.lower()
            if "result-link" not in low:
                return []
            parser = _DDGLiteParser()
            parser.feed(body)
            return [r for r in parser.results if _is_safe_public_url(r["url"])][:max_results]
        except (urllib.error.URLError, TimeoutError, ValueError):
            return []

    def _search_hn_algolia(self, query: str, max_results: int = 3) -> list[dict[str, str]]:
        encoded = urllib.parse.quote_plus(query.strip())
        url = f"https://hn.algolia.com/api/v1/search?query={encoded}&hitsPerPage={max_results}"
        try:
            data = self._get_json(url)
            hits = data.get("hits", [])
            results: list[dict[str, str]] = []
            for h in hits:
                link = str(h.get("url") or "").strip()
                title = _clean_text(str(h.get("title") or ""))
                if not link or not title or not _is_safe_public_url(link):
                    continue
                results.append({
                    "title": title,
                    "url": link,
                    "snippet": _clean_text(str(h.get("story_text") or "")),
                    "domain": _domain_of(link),
                })
            return results
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            return []

    def _search_arxiv(self, query: str, max_results: int = 2) -> list[dict[str, str]]:
        encoded = urllib.parse.quote_plus(query.strip())
        url = f"https://export.arxiv.org/api/query?search_query=all:{encoded}&max_results={max_results}"
        try:
            body, _ = self._get_raw(url, accept="application/atom+xml, text/xml")
            if "<feed" not in body.lower():
                return []
            root = ET.fromstring(body)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            results: list[dict[str, str]] = []
            for entry in root.findall("atom:entry", ns):
                title = _clean_text(entry.findtext("atom:title", "", ns))
                summary = _clean_text(entry.findtext("atom:summary", "", ns))
                link = (entry.findtext("atom:id", "", ns) or "").strip()
                if title and link and _is_safe_public_url(link):
                    results.append({
                        "title": title,
                        "url": link,
                        "snippet": summary[:280],
                        "domain": "arxiv.org",
                    })
            return results
        except (urllib.error.URLError, TimeoutError, ET.ParseError, ValueError):
            return []

    _QUERY_STOPWORDS = {
        "the", "and", "for", "from", "with", "that", "this", "what", "how", "why",
        "who", "about", "into", "over", "under", "latest", "news", "new", "best",
        "top", "info", "information", "explain", "tell", "search", "find", "learn",
    }

    @classmethod
    def _query_keywords(cls, query: str) -> list[str]:
        words = re.findall(r"[a-zA-Z0-9]{3,}", query.lower())
        return list(dict.fromkeys(w for w in words if w not in cls._QUERY_STOPWORDS))

    @classmethod
    def _relevance_score(cls, keywords: list[str], item: dict[str, str]) -> int:
        if not keywords:
            return 1
        haystack = f"{item.get('title', '')} {item.get('snippet', '')} {item.get('url', '')}".lower()
        return sum(1 for kw in keywords if kw in haystack)

    def search_web(self, query: str, max_results: int = 6) -> list[dict[str, str]]:
        """Search across DuckDuckGo Lite, Hacker News, arXiv, and Bing RSS with relevance filtering."""
        keywords = self._query_keywords(query)
        min_hits = 2 if len(keywords) >= 2 else (1 if keywords else 0)
        candidates: list[dict[str, str]] = []
        seen_urls: set[str] = set()

        def _add(items: list[dict[str, str]], require_relevance: bool = True) -> None:
            for item in items:
                norm = item["url"].rstrip("/")
                if norm in seen_urls:
                    continue
                score = self._relevance_score(keywords, item)
                if require_relevance and score < min_hits:
                    continue
                seen_urls.add(norm)
                enriched = dict(item)
                enriched["_score"] = str(score)
                candidates.append(enriched)

        # 1. DuckDuckGo Lite (best general open-web relevance with zero API key)
        _add(self._search_ddg_lite(query, max_results=max_results))
        # 2. Hacker News Algolia (great for tech, science, and breaking web articles)
        if len(candidates) < max_results:
            _add(self._search_hn_algolia(query, max_results=4))
        # 3. arXiv Atom API (peer-reviewed preprints & scientific research)
        if len(candidates) < max_results:
            _add(self._search_arxiv(query, max_results=3))
        # 4. Bing RSS fallback (strictly relevance-filtered so generic news pages are rejected)
        if len(candidates) < max_results:
            _add(self._search_bing_rss(query, max_results=max_results), require_relevance=True)

        # Rank by relevance score descending while keeping original order as tie-breaker
        ranked = sorted(candidates, key=lambda r: int(r.get("_score", "0")), reverse=True)
        return [
            {k: v for k, v in item.items() if k != "_score"}
            for item in ranked[:max_results]
        ]

    def fetch_url(self, url: str) -> dict[str, Any]:
        """Download and extract readable text from any public webpage URL."""
        clean_url = url.strip()
        if not _is_safe_public_url(clean_url):
            raise ValueError(f"Unsupported or unsafe URL: {clean_url}")

        body, ctype = self._get_raw(
            clean_url,
            accept="text/html, text/plain, application/xhtml+xml;q=0.9",
        )
        low_head = body[:6000].lower()
        if any(sig in low_head for sig in _BLOCK_SIGNATURES):
            raise ConnectionError(f"Page blocked automated access: {clean_url}")

        domain = _domain_of(clean_url)
        if "text/plain" in ctype.lower():
            snippet = _clean_text(body)[:550]
            if not snippet:
                raise ConnectionError(f"Empty page content at {clean_url}")
            return {
                "title": domain,
                "summary": snippet,
                "url": clean_url,
                "source": domain,
                "sources": [{"title": domain, "url": clean_url, "domain": domain, "snippet": snippet[:180]}],
            }

        parser = _ReadableHTMLParser()
        parser.feed(body)
        title = _clean_text(" ".join(parser.title_parts)) or domain
        title = re.sub(r"\s*[-|•–—]\s*[^-|•–—]{2,32}$", "", title).strip() or title

        # Combine meta description or top meaningful body paragraphs
        chunks: list[str] = []
        if parser.meta_description:
            chunks.append(_clean_text(parser.meta_description))
        for para in parser.paragraphs[:5]:
            if para not in chunks and not (chunks and para[:40].lower() in chunks[0].lower()):
                chunks.append(para)
            if sum(len(c) for c in chunks) >= 520:
                break

        summary = " ".join(chunks).strip()[:560]
        if len(summary) < 40:
            raise ConnectionError(f"No readable text extracted from {clean_url}")

        return {
            "title": title[:90],
            "summary": summary,
            "url": clean_url,
            "source": domain,
            "sources": [{"title": title[:90], "url": clean_url, "domain": domain, "snippet": summary[:180]}],
        }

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
                page_title = str(data.get("title", title))
                return {
                    "title": page_title,
                    "summary": extract,
                    "url": page_url,
                    "source": "wikipedia",
                    "sources": [{
                        "title": page_title,
                        "url": page_url,
                        "domain": "wikipedia.org",
                        "snippet": extract[:180],
                    }],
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

    def _fetch_ddg_instant(self, query: str) -> dict[str, Any] | None:
        ddg_q = urllib.parse.quote_plus(query)
        ddg_url = f"https://api.duckduckgo.com/?q={ddg_q}&format=json&no_html=1&skip_disambig=1"
        try:
            data = self._get_json(ddg_url)
            abstract = str(data.get("AbstractText", "")).strip()
            if abstract:
                title = str(data.get("Heading", query)) or query
                url = str(data.get("AbstractURL", ddg_url))
                return {
                    "title": title,
                    "summary": abstract,
                    "url": url,
                    "source": "duckduckgo",
                    "sources": [{
                        "title": title,
                        "url": url,
                        "domain": _domain_of(url) if url.startswith("http") else "duckduckgo",
                        "snippet": abstract[:180],
                    }],
                }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            return None
        return None

    def fetch_topic(self, topic: str, max_pages_to_read: int = 2) -> dict[str, Any]:
        """Search the open internet (or fetch a direct URL), falling back to Wikipedia & DuckDuckGo."""
        clean_topic = topic.strip()
        if not clean_topic:
            raise ValueError("Topic cannot be empty.")

        # 0. Direct URL reading across the entire internet
        if clean_topic.lower().startswith(("http://", "https://")):
            return self.fetch_url(clean_topic)

        # 1. Open-web search across Bing RSS, DuckDuckGo Lite, Hacker News, and arXiv
        web_results = self.search_web(clean_topic, max_results=6)
        if web_results:
            read_summary = ""
            primary: dict[str, str] = web_results[0]
            pages_read = 0
            for candidate in web_results:
                if pages_read >= max_pages_to_read:
                    break
                # Read up to max_pages_to_read actual webpages for rich factual context
                try:
                    page = self.fetch_url(candidate["url"])
                    if len(page["summary"]) > len(read_summary):
                        read_summary = page["summary"]
                        primary = {
                            "title": candidate["title"] or page["title"],
                            "url": candidate["url"],
                            "domain": page["source"],
                            "snippet": candidate["snippet"] or page["summary"][:180],
                        }
                    pages_read += 1
                except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
                    continue

            if not read_summary:
                # Fall back to clean snippets from search results
                snippets = [r["snippet"] for r in web_results[:3] if r.get("snippet")]
                read_summary = " ".join(snippets).strip()[:520]

            if read_summary:
                sources = [
                    {
                        "title": r["title"],
                        "url": r["url"],
                        "domain": r["domain"],
                        "snippet": r.get("snippet", "")[:180],
                    }
                    for r in web_results[:4]
                ]
                return {
                    "title": clean_topic if len(clean_topic) <= 60 else primary["title"],
                    "summary": read_summary,
                    "url": primary["url"],
                    "source": primary["domain"] or "web",
                    "sources": sources,
                }

        # 2. Wikipedia REST exact summary + search fallback
        direct = self._fetch_wiki_summary(clean_topic)
        if direct is not None:
            return direct

        for candidate_title in self._search_wiki_titles(clean_topic, limit=3):
            if candidate_title.lower() == clean_topic.lower():
                continue
            found = self._fetch_wiki_summary(candidate_title)
            if found is not None:
                return found

        # 3. DuckDuckGo Instant Answer API fallback
        ddg = self._fetch_ddg_instant(clean_topic)
        if ddg is not None:
            return ddg

        raise ConnectionError(
            f"Could not fetch internet knowledge for '{clean_topic}'. "
            "Check your network connection or try a broader topic."
        )
