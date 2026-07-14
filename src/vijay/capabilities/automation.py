"""Automation capability — timers, reminders."""

import datetime
import json
import re
import threading
import time
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry
from vijay.core.bus import EventType, emit

_SCHEDULE_FILE = Path.home() / ".vijay_schedule.json"
_timers: list[dict] = []
_reminders: list[dict] = []
_lock = threading.Lock()
_reminder_checker_started = False


def _load_reminders():
    global _reminders
    if _SCHEDULE_FILE.exists():
        try:
            _reminders = json.loads(_SCHEDULE_FILE.read_text(encoding="utf-8"))
        except Exception:
            _reminders = []
    else:
        _reminders = []


def _save_reminders():
    _SCHEDULE_FILE.write_text(json.dumps(_reminders, indent=2), encoding="utf-8")


def _start_reminder_checker():
    global _reminder_checker_started
    if _reminder_checker_started:
        return
    _reminder_checker_started = True
    _load_reminders()

    def _check():
        global _reminders
        while True:
            now = datetime.datetime.now()
            due = []
            with _lock:
                keep = []
                for r in _reminders:
                    dt = datetime.datetime.fromisoformat(r["at"])
                    if dt <= now:
                        due.append(r)
                    else:
                        keep.append(r)
                _reminders = keep
                _save_reminders()
            for r in due:
                emit(EventType.STATUS_CHANGE, {"reminder": r["label"], "status": "due"})
            time.sleep(30)

    t = threading.Thread(target=_check, daemon=True, name="reminder-checker")
    t.start()


@ToolRegistry.register("timer")
class TimerTool(BaseTool):
    tool_id = "timer"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="timer",
            description="Set a timer or alarm",
            priority=80,
            timeout_seconds=5,
            metadata={"keywords": ["timer", "alarm", "set ", "minute", "second", "hour"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.lower().strip()
        m = re.search(r"(\d+)\s*(min|minute|sec|second|hour)", t, re.IGNORECASE)
        if not m:
            return ToolResult(success=False, output="Usage: set timer <duration> <min/sec/hour>")
        amount = int(m.group(1))
        unit = m.group(2).lower()
        seconds = amount * 60 if unit in ("min", "minute") else amount * 3600 if unit == "hour" else amount
        label_match = re.search(r"(?:timer|alarm)\s+(?:called|for|named|:)?\s*(.+)", t, re.IGNORECASE)
        label = label_match.group(1).strip() if label_match else f"Timer ({m.group(0)})"
        timer = {"type": "timer", "label": label, "seconds": seconds, "start": time.time(), "end": time.time() + seconds}
        with _lock:
            _timers.append(timer)
        threading.Thread(target=_timer_thread, args=(timer,), daemon=True).start()
        return ToolResult(success=True, output=f"Timer set: {label} for {amount} {unit}")


def _timer_thread(timer: dict):
    time.sleep(timer["seconds"])
    emit(EventType.STATUS_CHANGE, {"timer": timer["label"], "status": "done"})


@ToolRegistry.register("reminder")
class ReminderTool(BaseTool):
    tool_id = "reminder"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="reminder",
            description="Set a reminder",
            priority=80,
            timeout_seconds=5,
            metadata={"keywords": ["remind", "reminder", "remind me"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.lower().strip()
        m = re.search(r"in\s+(\d+)\s*(minute|min|hour|hr|day|second|sec)s?\s+(?:to\s+|that\s+)?(.+)", t, re.I)
        if m:
            amount = int(m.group(1))
            unit = m.group(2).lower()
            label = m.group(3).strip()
            seconds = amount * 60 if unit in ("min", "minute") else amount * 3600 if unit in ("hour", "hr") else amount * 86400 if unit == "day" else amount
            at = (datetime.datetime.now() + datetime.timedelta(seconds=seconds)).isoformat()
        else:
            m = re.search(r"at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|that|:|about)?\s*(.+)", t, re.I)
            if m:
                hour = int(m.group(1))
                minute = int(m.group(2)) if m.group(2) else 0
                ampm = (m.group(3) or "").lower()
                label = m.group(4).strip()
                now = datetime.datetime.now()
                if ampm == "pm" and hour < 12:
                    hour += 12
                if ampm == "am" and hour == 12:
                    hour = 0
                at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if at <= now:
                    at += datetime.timedelta(days=1)
                at = at.isoformat()
            else:
                return ToolResult(success=False, output='Say "remind me in 10 minutes to check the oven" or "remind me at 3pm to call mom"')

        _start_reminder_checker()
        reminder = {"label": label, "at": at, "created": datetime.datetime.now().isoformat()}
        with _lock:
            _reminders.append(reminder)
            _save_reminders()
        dt = datetime.datetime.fromisoformat(at)
        friendly = dt.strftime("%I:%M %p on %A") if dt.date() != datetime.datetime.now().date() else dt.strftime("%I:%M %p")
        return ToolResult(success=True, output=f"Reminder set: {label} at {friendly}")
