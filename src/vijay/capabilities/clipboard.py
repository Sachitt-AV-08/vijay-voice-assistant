"""Clipboard capability — save, recall, clear clipboard history."""

import threading
import tkinter as tk
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

_CLIPBOARD_DIR = Path.home() / ".vijay" / "clipboard"
_CLIPBOARD_DIR.mkdir(parents=True, exist_ok=True)
_CLIPBOARD_FILE = _CLIPBOARD_DIR / "history.txt"
_LOCK = threading.Lock()
_MAX_HISTORY = 50


def _read_history() -> list:
    if not _CLIPBOARD_FILE.exists():
        return []
    return _CLIPBOARD_FILE.read_text(encoding="utf-8", errors="replace").splitlines()


def _write_history(lines: list):
    _CLIPBOARD_FILE.write_text("\n".join(lines[-_MAX_HISTORY:]), encoding="utf-8")


def _get_clipboard_text() -> str:
    try:
        root = tk.Tk()
        root.withdraw()
        text = root.clipboard_get()
        root.destroy()
        return text
    except Exception:
        return ""


def _set_clipboard_text(text: str):
    try:
        root = tk.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.destroy()
    except Exception:
        pass


@ToolRegistry.register("clipboard")
class ClipboardTool(BaseTool):
    tool_id = "clipboard"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="clipboard",
            description="Save, recall, or clear clipboard contents",
            priority=55,
            timeout_seconds=5,
            metadata={"keywords": ["clipboard", "copy", "paste", "clip"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.lower().strip()
        with _LOCK:
            history = _read_history()
            if any(w in t for w in ["clear", "erase", "wipe", "delete"]):
                _write_history([])
                return ToolResult(success=True, output="Clipboard history cleared.")
            if any(w in t for w in ["save", "store", "remember", "keep"]):
                current = _get_clipboard_text()
                if current:
                    history.append(current)
                    _write_history(history)
                    preview = current[:60] + ("..." if len(current) > 60 else "")
                    return ToolResult(success=True, output=f'Saved to clipboard history: "{preview}"')
                return ToolResult(success=False, output="Clipboard is empty.")
            if any(w in t for w in ["recall", "paste", "restore", "show"]):
                if not history:
                    return ToolResult(success=False, output="Clipboard history is empty.")
                idx = _parse_index(t, len(history))
                if idx is not None and 0 <= idx < len(history):
                    item = history[idx]
                    _set_clipboard_text(item)
                    preview = item[:60] + ("..." if len(item) > 60 else "")
                    return ToolResult(success=True, output=f'Restored clipboard item {idx+1}: "{preview}"')
                lines = []
                for i, item in enumerate(history[-10:], max(1, len(history)-9)):
                    preview = item[:50] + ("..." if len(item) > 50 else "")
                    lines.append(f'  {i}. "{preview}"')
                return ToolResult(success=True, output="Recent clipboard items:\n" + "\n".join(lines))
            current = _get_clipboard_text()
            if current:
                history.append(current)
                _write_history(history)
            preview = current[:60] + ("..." if len(current) > 60 else "") if current else "empty"
            return ToolResult(success=True, output=f'Clipboard: "{preview}" ({len(history)} saved items)')


def _parse_index(t: str, length: int) -> int:
    import re
    m = re.search(r"(?:item|#|number|index)\s*(\d+)", t)
    if m:
        return int(m.group(1)) - 1
    m = re.search(r"(\d+)\s*(?:st|nd|rd|th)", t)
    if m:
        return int(m.group(1)) - 1
    return None
