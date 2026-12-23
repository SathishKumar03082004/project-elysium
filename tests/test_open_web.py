from datetime import datetime

import pytest

from elysium.agents.citizen_factory import CitizenFactory
from elysium.intelligence import ChatEngine, LearningSystem, WebKnowledgeFetcher
from elysium.intelligence.web_learner import _is_safe_public_url
from elysium.memory.memory_system import MemorySystem
from elysium.simulation.activity_system import ActivitySystem


class _MockHTTPResponse:
    def __init__(self, body: str, content_type: str = "text/html; charset=utf-8"):
        self._bytes = body.encode("utf-8")
        self.headers = {"Content-Type": content_type}

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_public_url_safety_filter():
    assert _is_safe_public_url("https://science.nasa.gov/mission/webb/") is True
    assert _is_safe_public_url("http://example.com/article") is True
    assert _is_safe_public_url("file:///etc/passwd") is False
    assert _is_safe_public_url("http://localhost:8000/api/state") is False
    assert _is_safe_public_url("http://127.0.0.1:8080/secret") is False
    assert _is_safe_public_url("http://192.168.1.5/admin") is False


def test_open_web_bing_rss_html_reader_and_block_skip():
    bing_rss = """<?xml version="1.0" encoding="utf-8"?>
    <rss version="2.0"><channel><title>Bing: JWST</title>
      <item>
        <title>Unrelated Breaking News</title>
        <link>https://irrelevant.example.com/latest</link>
        <description>Generic homepage headlines unrelated to astronomy.</description>
      </item>
      <item>
        <title>Blocked James Webb Site</title>
        <link>https://blocked.example.com/post</link>
        <description>Blocked James Webb Space Telescope snippet.</description>
      </item>
      <item>
        <title>James Webb Space Telescope - NASA Science</title>
        <link>https://science.nasa.gov/mission/webb/</link>
        <description>NASA's premier infrared space observatory.</description>
      </item>
    </channel></rss>"""

    blocked_html = "<html><head><title>Just a moment</title></head><body>Verify you are human</body></html>"
    nasa_html = """<html><head>
      <title>Webb Space Telescope - NASA</title>
      <meta name="description" content="Webb observes distant galaxies in infrared light." />
      <style>body { color: white; }</style>
      <script>console.log('ignore me');</script>
    </head><body>
      <nav>Menu links ignored here</nav>
      <p>The James Webb Space Telescope is the largest optical telescope in space, conducting infrared astronomy across cosmic history.</p>
      <footer>Copyright NASA</footer>
    </body></html>"""

    def _opener(req, timeout=6.0):
        url = req.full_url
        if "bing.com/search" in url:
            return _MockHTTPResponse(bing_rss, "application/rss+xml")
        if "blocked.example.com" in url:
            return _MockHTTPResponse(blocked_html)
        if "science.nasa.gov/mission/webb/" in url:
            return _MockHTTPResponse(nasa_html)
        return _MockHTTPResponse("", "text/plain")

    fetcher = WebKnowledgeFetcher(opener=_opener)
    res = fetcher.fetch_topic("James Webb Space Telescope")
    assert res["source"] == "science.nasa.gov"
    assert res["url"] == "https://science.nasa.gov/mission/webb/"
    assert "infrared astronomy" in res["summary"]
    assert "ignore me" not in res["summary"]
    assert "Menu links" not in res["summary"]
    assert len(res["sources"]) == 2

    # Direct URL rejected for unsafe local address
    with pytest.raises(ValueError):
        fetcher.fetch_url("http://127.0.0.1:8000/api/state")


def test_ddg_lite_unwraps_uddg_redirects():
    ddg_html = """<html><body><table>
      <tr><td><a class="result-link" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fdocs.python.org%2F3%2F">Python Documentation</a></td></tr>
      <tr><td class="result-snippet">Official documentation for the Python programming language.</td></tr>
    </table></body></html>"""

    def _opener(req, timeout=6.0):
        if "lite.duckduckgo.com" in req.full_url:
            return _MockHTTPResponse(ddg_html)
        return _MockHTTPResponse("", "text/plain")

    fetcher = WebKnowledgeFetcher(opener=_opener)
    results = fetcher._search_ddg_lite("python docs")
    assert len(results) == 1
    assert results[0]["url"] == "https://docs.python.org/3/"
    assert results[0]["domain"] == "docs.python.org"
    assert "Official documentation" in results[0]["snippet"]


def test_chat_engine_reads_direct_url_and_multi_source_web_search():
    nasa_html = """<html><head><title>Webb Mission</title></head><body>
      <p>NASA Webb studies the formation of stars, exoplanet atmospheres, and the earliest galaxies formed after the Big Bang.</p>
    </body></html>"""

    def _opener(req, timeout=6.0):
        if "science.nasa.gov/mission/webb/" in req.full_url:
            return _MockHTTPResponse(nasa_html)
        if "bing.com/search" in req.full_url:
            return _MockHTTPResponse("""<?xml version="1.0"?><rss version="2.0"><channel>
              <item><title>NASA James Webb Space Telescope</title><link>https://science.nasa.gov/mission/webb/</link><description>NASA infrared telescope discoveries.</description></item>
              <item><title>ESA James Webb Discoveries</title><link>https://esawebb.org/</link><description>ESA Webb science portal and discoveries.</description></item>
            </channel></rss>""", "application/rss+xml")
        if "esawebb.org" in req.full_url:
            return _MockHTTPResponse("<html><head><title>ESA Webb</title></head><body><p>European Space Agency portal covering infrared telescope discoveries and deep-space imagery.</p></body></html>")
        return _MockHTTPResponse("", "text/plain")

    fetcher = WebKnowledgeFetcher(opener=_opener)
    citizen = CitizenFactory.create_initial_population(count=1, world_time="Day 1")[0]
    activities = ActivitySystem()
    memories = MemorySystem(enabled=True)
    learning = LearningSystem(web_fetcher=fetcher)
    chat = ChatEngine()
    now = datetime(1, 1, 1, 14, 0, 0)

    # 1. Direct URL reading in chat
    res_url = chat.talk(
        citizen,
        "Summarize https://science.nasa.gov/mission/webb/",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=True,
    )
    assert res_url["learned_web"]["newly_learned"] is True
    assert res_url["learned_web"]["source"] == "science.nasa.gov"
    assert "exoplanet atmospheres" in res_url["reply"]

    # 2. Multi-source open-web query
    res_multi = chat.talk(
        citizen,
        "Search latest James Webb discoveries",
        now,
        activities,
        memories,
        learning_system=learning,
        allow_llm=False,
        allow_web=True,
    )
    assert res_multi["learned_web"]["newly_learned"] is True
    assert len(res_multi["learned_web"]["sources"]) == 2
    assert "2 web source(s)" in res_multi["reply"]
    assert "science.nasa.gov" in res_multi["reply"]
