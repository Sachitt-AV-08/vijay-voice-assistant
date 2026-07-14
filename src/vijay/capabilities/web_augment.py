"""Web augmentation — page fetch, readability, summarization."""

import json
import re
import urllib.request
from html.parser import HTMLParser

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


class _HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self._text = []
    def handle_data(self, data):
        self._text.append(data)
    def get_text(self):
        return " ".join(self._text)


@ToolRegistry.register("web_augment")
class WebAugment(BaseTool):
    tool_id = "web_augment"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="web_augment",
            description="Fetch and summarize web page content",
            priority=40,
            timeout_seconds=30,
            metadata={"keywords": ["fetch page", "summarize", "get content", "read page"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        url = _extract_url(text)
        if not url:
            return ToolResult(success=False, output="Provide a URL to fetch")
        return _fetch_page(url)


def _extract_url(text: str) -> str | None:
    url_match = re.search(r'https?://[^\s<>"\'\)]+', text)
    if url_match:
        return url_match.group(0)
    for word in text.split():
        if "." in word and not word.startswith(("what", "who", "how", "is", "are")):
            word = word.strip(".,!?;:")
            if not word.startswith("http"):
                word = "https://" + word
            return word
    return None


def _fetch_page(url: str) -> ToolResult:
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        r = urllib.request.urlopen(req, timeout=15)
        html = r.read().decode("utf-8", errors="replace")
        stripper = _HTMLStripper()
        stripper.feed(html)
        text = stripper.get_text()
        text = re.sub(r'\s+', ' ', text).strip()
        if len(text) > 2000:
            text = text[:2000] + "..."
        if not text:
            return ToolResult(success=False, output="No readable content found on page")
        return ToolResult(success=True, output=text)
    except Exception as e:
        return ToolResult(success=False, output=f"Failed to fetch {url}: {e}")
