"""Calendar capability — local JSON-backed calendar."""

import datetime
import json
import re
import threading
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

_CAL_DIR = Path.home() / ".vijay" / "calendar"
_CAL_DIR.mkdir(parents=True, exist_ok=True)
_EVENTS_FILE = _CAL_DIR / "events.json"
_LOCK = threading.Lock()


def _load_events() -> list:
    if _EVENTS_FILE.exists():
        try:
            return json.loads(_EVENTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def _save_events(events: list):
    _EVENTS_FILE.write_text(json.dumps(events, indent=2, default=str), encoding="utf-8")


def _fmt_time(dt_str: str) -> str:
    try:
        dt = datetime.datetime.fromisoformat(dt_str)
        return dt.strftime("%I:%M %p")
    except Exception:
        return dt_str[:5] if len(dt_str) >= 5 else dt_str


@ToolRegistry.register("calendar")
class CalendarTool(BaseTool):
    tool_id = "calendar"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="calendar",
            description="List or create calendar events (local storage)",
            priority=60,
            timeout_seconds=10,
            metadata={"keywords": ["calendar", "schedule", "event", "appointment",
                                    "meeting", "agenda", "my day"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.lower().strip()
        with _LOCK:
            if any(w in t for w in ["create", "add ", "new event", "schedule ", "set "]):
                return _local_create(text)
            if "clear" in t or "delete" in t or "remove" in t:
                _save_events([])
                return ToolResult(success=True, output="All calendar events cleared.")
            return _local_list()


def _local_list() -> ToolResult:
    events = _load_events()
    today = datetime.date.today().isoformat()
    today_events = [e for e in events if e.get("date", "")[:10] == today]
    upcoming = [e for e in events if e.get("date", "")[:10] >= today]
    if not today_events:
        if not upcoming:
            return ToolResult(success=True, output="No events scheduled.")
        lines = ["Upcoming events:"]
        for e in upcoming[:10]:
            time_str = _fmt_time(e.get("date", ""))
            title = e.get("title", "Untitled")
            lines.append(f"  - {time_str} - {title}")
        return ToolResult(success=True, output="\n".join(lines))
    lines = ["Today's agenda:"]
    for e in today_events[:10]:
        time_str = _fmt_time(e.get("date", ""))
        title = e.get("title", "Untitled")
        lines.append(f"  - {time_str} - {title}")
    return ToolResult(success=True, output="\n".join(lines))


def _local_create(text: str) -> ToolResult:
    title = "Event"
    rest = text
    for prefix in ["create event ", "add event ", "new event ", "schedule ", "set "]:
        if rest.lower().startswith(prefix):
            rest = rest[len(prefix):]
            break
    tm = None
    tm_match = re.search(r"(?:at|@)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", rest, re.I)
    if tm_match:
        h = int(tm_match.group(1))
        m = int(tm_match.group(2)) if tm_match.group(2) else 0
        amp = tm_match.group(3)
        if amp:
            if amp.lower() == "pm" and h < 12:
                h += 12
            elif amp.lower() == "am" and h == 12:
                h = 0
        now = datetime.datetime.now()
        tm = now.replace(hour=h, minute=m, second=0, microsecond=0)
        rest = rest[:tm_match.start()] + rest[tm_match.end():]
    for prefix in ["titled ", "called ", "named "]:
        if prefix in rest.lower():
            title = rest.lower().split(prefix, 1)[1].strip()
            break
    else:
        title = rest.strip() or "Event"
    event_date = (tm or datetime.datetime.now()).isoformat()
    events = _load_events()
    events.append({"title": title, "date": event_date})
    _save_events(events)
    time_str = _fmt_time(event_date)
    if tm:
        return ToolResult(success=True, output=f"Created event: {title} at {time_str}")
    return ToolResult(success=True, output=f"Created event: {title}")
