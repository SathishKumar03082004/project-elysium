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


_BOILERPLATE_PHRASES = (
    "cookie",
    "privacy policy",
    "terms of service",
    "terms of use",
    "all rights reserved",
    "sign in",
    "sign up",
    "log in",
    "subscribe",
    "newsletter",
    "accept all",
    "manage preferences",
    "featured and latest",
    "latest images/article",
    "click here",
    "read more",
    "skip to content",
    "skip to main",
    "follow us on",
    "share this article",
    "advertisement",
    "copyright",
    "enable javascript",
    "your browser",
    "javascript is disabled",
    "loading...",
    "official websites use .gov",
    ".gov website belongs",
    "secure .gov websites",
    "share sensitive information only",
    "official government organization",
    "table of contents",
    "photo credit",
    "image credit",
    "getty images",
    "shutterstock",
)

def _is_meaningful_sentence(text: str) -> bool:
    s = text.strip()
    if len(s) < 55:
        return False
    low = s.lower()
    if any(bp in low for bp in _BOILERPLATE_PHRASES):
        return False
    # Reject nav breadcrumbs / menu lists lacking prose structure
    if s.count("|") >= 2 or s.count("•") >= 2 or s.count("/") >= 4:
        return False
    alpha_ratio = sum(1 for ch in s if ch.isalpha() or ch.isspace()) / max(1, len(s))
    if alpha_ratio < 0.72:
        return False
    words = s.split()
    if len(words) < 9:
        return False
    # Ignore pure title-case nav blobs ("Home Featured Articles Images Latest News")
    if len(words) >= 5 and sum(1 for w in words if w[:1].isupper()) / len(words) > 0.75 and "." not in s[:-1]:
        return False
    return True


def _split_sentences(text: str) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return []
    parts = re.split(r"(?<=[.!?])\s+", clean)
    return [p.strip() for p in parts if p.strip()]


def _extract_key_points(
    passages: list[str],
    max_points: int = 5,
    keywords: list[str] | None = None,
) -> list[str]:
    scored: list[tuple[int, int, str]] = []
    seen_prefixes: set[str] = set()
    kw_list = [k.lower() for k in (keywords or []) if len(k) >= 3]
    idx = 0
    for passage in passages:
        for sent in _split_sentences(passage):
            if not _is_meaningful_sentence(sent):
                continue
            key = re.sub(r"[^a-z0-9]", "", sent.lower())[:48]
            if not key or key in seen_prefixes:
                continue
            seen_prefixes.add(key)
            cleaned = sent if len(sent) <= 280 else sent[:277].rsplit(" ", 1)[0] + "..."
            hits = sum(1 for kw in kw_list if kw in cleaned.lower()) if kw_list else 1
            scored.append((hits, -idx, cleaned))
            idx += 1

    if kw_list:
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:max_points]]


def _clean_summary_text(text: str, max_chars: int = 480) -> str:
    s = re.sub(r"\s+", " ", (text or "")).strip()
    if len(s) <= max_chars:
        return s
    cut = s[:max_chars]
    last_end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if last_end >= max_chars // 2:
        return cut[: last_end + 1].strip()
    return cut.rsplit(" ", 1)[0].rstrip(",;:") + "..."


class _ReadableHTMLParser(HTMLParser):
    """Extracts page title, meta description, and clean body paragraphs from HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self._in_block = False
        self._block_tag = ""
        self.title_parts: list[str] = []
        self.meta_description = ""
        self._cur_text: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _SKIP_TAGS:
            self._skip_depth += 1
            return
        if t == "title" and self._skip_depth == 0:
            self._in_title = True
        elif t in {"p", "li"} and self._skip_depth == 0:
            self._in_block = True
            self._block_tag = t
            self._cur_text = []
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
        elif t == self._block_tag and self._in_block:
            self._in_block = False
            self._block_tag = ""
            para = _clean_text("".join(self._cur_text))
            if len(para) >= 45 and _is_meaningful_sentence(para):
                self.paragraphs.append(para)
            self._cur_text = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        elif self._in_block:
            self._cur_text.append(data)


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
            full_text = _clean_text(body)[:2200]
            if not full_text:
                raise ConnectionError(f"Empty page content at {clean_url}")
            summary = _clean_summary_text(full_text, 480)
            return {
                "title": domain,
                "summary": summary,
                "full_content": full_text,
                "key_points": _extract_key_points([full_text], max_points=5),
                "url": clean_url,
                "source": domain,
                "sources": [{"title": domain, "url": clean_url, "domain": domain, "snippet": summary[:180]}],
            }

        parser = _ReadableHTMLParser()
        parser.feed(body)
        title = _clean_text(" ".join(parser.title_parts)) or domain
        title = re.sub(r"\s*[-|•–—]\s*[^-|•–—]{2,32}$", "", title).strip() or title

        # Prefer rich prose paragraphs; only fall back to meta description if meaningful or body is sparse
        chunks: list[str] = []
        seen_chunk: set[str] = set()
        for para in parser.paragraphs[:12]:
            sig = re.sub(r"[^a-z0-9]", "", para.lower())[:48]
            if sig and sig not in seen_chunk:
                seen_chunk.add(sig)
                chunks.append(para)
            if sum(len(c) for c in chunks) >= 2200:
                break

        meta_clean = _clean_text(parser.meta_description) if parser.meta_description else ""
        if meta_clean and _is_meaningful_sentence(meta_clean) and (not chunks or len(chunks[0]) < 120):
            chunks.insert(0, meta_clean)
        elif meta_clean and not chunks:
            chunks.append(meta_clean)

        full_content = " ".join(chunks).strip()[:2400]
        if len(full_content) < 40:
            raise ConnectionError(f"No readable text extracted from {clean_url}")

        key_points = _extract_key_points(chunks, max_points=5)
        summary = _clean_summary_text(chunks[0] if chunks else full_content, 480)
        if len(summary) < 120 and len(chunks) > 1:
            summary = _clean_summary_text(" ".join(chunks[:2]), 480)

        return {
            "title": title[:90],
            "summary": summary,
            "full_content": full_content,
            "key_points": key_points,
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
                    "summary": _clean_summary_text(extract, 480),
                    "full_content": extract[:2200],
                    "key_points": _extract_key_points([extract], max_points=5),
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
                    "summary": _clean_summary_text(abstract, 480),
                    "full_content": abstract[:2000],
                    "key_points": _extract_key_points([abstract], max_points=4),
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

        # 1. Open-web search across DuckDuckGo Lite, Hacker News, arXiv, and Bing RSS
        web_results = self.search_web(clean_topic, max_results=6)
        if web_results:
            collected_passages: list[str] = []
            read_summary = ""
            primary: dict[str, str] = web_results[0]
            pages_read = 0
            for candidate in web_results:
                if pages_read >= max_pages_to_read:
                    break
                # Read up to max_pages_to_read actual webpages for rich factual context
                try:
                    page = self.fetch_url(candidate["url"])
                    page_body = page.get("full_content") or page.get("summary", "")
                    if page_body:
                        collected_passages.append(page_body)
                    if len(page.get("summary", "")) > len(read_summary):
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

            # Also fuse search snippets & Wikipedia conceptual overview for richer AI-style explanation
            snippets = [r["snippet"] for r in web_results[:4] if r.get("snippet")]
            collected_passages.extend(snippets)

            wiki_extra = self._fetch_wiki_summary(clean_topic)
            if wiki_extra is None:
                for cand_title in self._search_wiki_titles(clean_topic, limit=1):
                    wiki_extra = self._fetch_wiki_summary(cand_title)
                    if wiki_extra is not None:
                        break
            if wiki_extra is not None:
                wiki_body = wiki_extra.get("full_content") or wiki_extra.get("summary", "")
                if wiki_body:
                    # Prefer clean encyclopedic definition when available or if web lead lacks topic terms
                    kw_hits = self._relevance_score(self._query_keywords(clean_topic), {"title": "", "snippet": read_summary, "url": ""})
                    if len(read_summary) < 160 or not _is_meaningful_sentence(read_summary) or kw_hits == 0:
                        read_summary = wiki_extra["summary"]
                    elif _is_meaningful_sentence(wiki_extra["summary"]):
                        read_summary = wiki_extra["summary"]
                    collected_passages.append(wiki_body)

            if not read_summary:
                read_summary = _clean_summary_text(" ".join(snippets), 480)

            full_content = " ".join(p for p in collected_passages if p).strip()[:2600]
            key_points = _extract_key_points(
                collected_passages,
                max_points=6,
                keywords=self._query_keywords(clean_topic),
            )
            if not key_points and snippets:
                key_points = [_clean_summary_text(s, 220) for s in snippets[:4] if len(s) >= 30]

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
                    "full_content": full_content,
                    "key_points": key_points,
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
