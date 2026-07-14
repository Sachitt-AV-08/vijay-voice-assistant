"""Web search capability — Google, DuckDuckGo, Brave search."""

import json
import urllib.parse
import urllib.request

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("web")
class WebSearch(BaseTool):
    tool_id = "web"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="web",
            description="Search the web for information",
            priority=70,
            timeout_seconds=20,
            metadata={"keywords": ["search", "google", "look up", "find online", "search web"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        query = ""
        t = text.lower()
        for prefix in ["search for ", "search ", "look up ", "google ", "find ", "what is "]:
            if t.startswith(prefix):
                query = text[len(prefix):].strip()
                break
        if not query:
            query = text
        if not query or len(query) < 3:
            return ToolResult(success=False, output="What should I search for?")

        result = _search_duckduckgo(query)
        if result:
            return result
        result = _search_brave(query)
        if result:
            return result
        return _search_fallback(query)


def _search_duckduckgo(query: str) -> ToolResult | None:
    try:
        url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1"
        req = urllib.request.Request(url, headers={"User-Agent": "VIJAY/1.0"})
        r = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read())
        abstract = data.get("AbstractText", "")
        source = data.get("AbstractSource", "")
        answer = data.get("Answer", "")
        results = []

        if abstract:
            results.append(abstract)
        if answer and answer not in abstract:
            results.append(f"Answer: {answer}")

        related = data.get("RelatedTopics", [])
        for topic in related[:3]:
            if "Text" in topic:
                results.append(topic["Text"])

        if results:
            lines = [f"Results for '{query}':"]
            for r_text in results[:5]:
                lines.append(f"  - {r_text[:200]}")
            if source:
                lines.append(f"(Source: {source})")
            return ToolResult(success=True, output="\n".join(lines))
        return None
    except Exception:
        return None


def _search_brave(query: str) -> ToolResult | None:
    try:
        brave_key = _get_brave_api_key()
        if not brave_key:
            return None
        url = f"https://api.search.brave.com/res/v1/web/search?q={urllib.parse.quote(query)}&count=5"
        req = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "gzip", "X-Subscription-Token": brave_key})
        r = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read())
        results = data.get("web", {}).get("results", [])
        if results:
            lines = [f"Search results for '{query}':"]
            for res in results[:5]:
                title = res.get("title", "")
                desc = res.get("description", "")
                url_r = res.get("url", "")
                lines.append(f"  - {title}: {desc[:150]}")
            return ToolResult(success=True, output="\n".join(lines))
        return None
    except Exception:
        return None


def _search_fallback(query: str) -> ToolResult:
    try:
        url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        r = urllib.request.urlopen(req, timeout=10)
        html = r.read().decode("utf-8", errors="replace")
        import re
        snippets = re.findall(r'<span[^>]*>(.*?)</span>', html)
        snippets = [s for s in snippets if 30 < len(s) < 300][:5]
        if snippets:
            lines = [f"Results for '{query}':"]
            for s in snippets:
                clean = re.sub(r'<[^>]+>', '', s)
                lines.append(f"  - {clean[:200]}")
            return ToolResult(success=True, output="\n".join(lines))
        return ToolResult(success=True, output=f"Searched for '{query}' — open browser to view results")
    except Exception as e:
        return ToolResult(success=False, output=f"Search failed: {e}")


def _get_brave_api_key() -> str | None:
    try:
        from vijay.config import _VIJAV_DIR
        key_file = _VIJAV_DIR / "brave_api_key.txt"
        if key_file.exists():
            return key_file.read_text().strip()
    except Exception:
        pass
    return None
