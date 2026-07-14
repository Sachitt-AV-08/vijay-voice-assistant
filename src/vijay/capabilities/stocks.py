"""Stock prices capability."""

import json
import urllib.request

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("stocks")
class StocksTool(BaseTool):
    tool_id = "stocks"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="stocks",
            description="Get stock price or market data for a ticker",
            priority=30,
            timeout_seconds=15,
            metadata={"keywords": ["stock", "stock price", "market", "ticker", "share"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").upper().strip()
        for word in text.split():
            word = word.strip(".,!?$")
            if word.isalpha() and len(word) <= 5:
                return _fetch_stock(word)
        return ToolResult(success=False, output="Which stock ticker? (e.g., 'AAPL', 'GOOGL', 'TSLA')")


def _fetch_stock(ticker: str) -> ToolResult:
    try:
        req = urllib.request.Request(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            headers={"User-Agent": "VIJAY/1.0"},
        )
        r = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read())
        result = data["chart"]["result"][0]
        meta = result["meta"]
        price = meta.get("regularMarketPrice", meta.get("previousClose", "N/A"))
        prev_close = meta.get("previousClose", "N/A")
        currency = meta.get("currency", "USD")
        change = ""
        if isinstance(price, (int, float)) and isinstance(prev_close, (int, float)):
            diff = price - prev_close
            pct = (diff / prev_close) * 100
            change = f" ({diff:+.2f}, {pct:+.2f}%)"

        return ToolResult(success=True, output=f"{ticker}: {price} {currency}{change}")
    except Exception as e:
        return ToolResult(success=False, output=f"Could not fetch {ticker}: check ticker symbol")
