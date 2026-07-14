"""Quick notes capability — save, list, read, delete notes."""

import json
from datetime import datetime
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


_NOTES_FILE = Path.home() / ".vijay" / "notes.json"


def _load_notes() -> list:
    if _NOTES_FILE.exists():
        try:
            return json.loads(_NOTES_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def _save_notes(notes: list) -> None:
    _NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
    _NOTES_FILE.write_text(json.dumps(notes, indent=2), encoding="utf-8")


@ToolRegistry.register("notes")
class NotesTool(BaseTool):
    tool_id = "notes"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="notes",
            description="Save, list, read, or delete quick notes",
            priority=40,
            timeout_seconds=10,
            metadata={"keywords": ["note", "remember", "notes", "remind"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        t = text.lower()

        if "delete all notes" in t or "clear notes" in t:
            _NOTES_FILE.unlink(missing_ok=True)
            return ToolResult(success=True, output="All notes cleared")

        if "delete note" in t or "remove note" in t:
            idx = _extract_index(t)
            notes = _load_notes()
            if idx is not None and 0 <= idx < len(notes):
                removed = notes.pop(idx)
                _save_notes(notes)
                return ToolResult(success=True, output=f"Deleted note {idx+1}: {removed['text'][:50]}")
            return ToolResult(success=False, output="Specify a valid note number")

        if "read notes" in t or "list notes" in t or "show notes" in t:
            notes = _load_notes()
            if not notes:
                return ToolResult(success=True, output="No notes saved")
            lines = [f"Your notes ({len(notes)}):"]
            for i, n in enumerate(notes, 1):
                date = n.get("date", "")[:10]
                lines.append(f"  {i}. [{date}] {n['text'][:80]}")
            return ToolResult(success=True, output="\n".join(lines))

        if t.startswith("note ") or t.startswith("remember ") or "save note" in t:
            for prefix in ["note ", "remember ", "save note "]:
                if t.startswith(prefix):
                    content = text[len(prefix):].strip()
                    break
            else:
                content = text.split("save note", 1)[-1].strip() if "save note" in text else text
            if not content:
                return ToolResult(success=False, output="What should I note?")
            notes = _load_notes()
            notes.append({"text": content, "date": datetime.now().isoformat()})
            _save_notes(notes)
            return ToolResult(success=True, output=f"Saved note ({len(notes)} total)")

        return ToolResult(success=False, output='Say "note buy groceries" or "list notes"')


def _extract_index(text: str) -> int | None:
    for word in text.split():
        if word.isdigit():
            return int(word) - 1
    return None
