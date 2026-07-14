"""News headlines capability."""

import json
import urllib.request
from datetime import datetime

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("news")
class NewsTool(BaseTool):
    tool_id = "news"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="news",
            description="Get latest news headlines",
            priority=35,
            timeout_seconds=15,
            metadata={"keywords": ["news", "headlines", "latest", "current events"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()
        category = ""
        for cat in ("technology", "business", "science", "health", "entertainment", "sports", "world"):
            if cat in text:
                category = cat
                break
        return _fetch_news(category)


def _fetch_news(category: str) -> ToolResult:
    sources = [
        "https://newsapi.org/v2/top-headlines?country=us&pageSize=5&apiKey=demo",
        "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
    ]
    try:
        req = urllib.request.Request(sources[0], headers={"User-Agent": "VIJAY/1.0"})
        r = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read())
        articles = data.get("articles", [])
        if articles:
            lines = [f"Top {category or 'news'} headlines ({datetime.now().strftime('%b %d')}):"]
            for a in articles[:5]:
                title = a.get("title", "")
                source = a.get("source", {}).get("name", "")
                lines.append(f"  - {title} ({source})")
            return ToolResult(success=True, output="\n".join(lines))
        return ToolResult(success=False, output="No news articles available right now")
    except Exception:
        return _fetch_rss_fallback()


def _fetch_rss_fallback() -> ToolResult:
    try:
        import xml.etree.ElementTree as ET
        req = urllib.request.Request(
            "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
            headers={"User-Agent": "VIJAY/1.0"},
        )
        r = urllib.request.urlopen(req, timeout=10)
        tree = ET.parse(r)
        items = tree.findall(".//item")[:5]
        lines = [f"Top headlines ({datetime.now().strftime('%b %d')}):"]
        for item in items:
            title = item.findtext("title", "")
            lines.append(f"  - {title}")
        return ToolResult(success=True, output="\n".join(lines) if len(lines) > 1 else "No headlines found")
    except Exception:
        return ToolResult(success=False, output="Could not fetch news — no API key configured")
