"""File capability — search, open, delete, rename files."""

import os
import re
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

_SEARCH_ROOTS = [
    Path.home() / "Desktop",
    Path.home() / "Documents",
    Path.home() / "Downloads",
    Path.home() / "Music",
    Path.home() / "Pictures",
    Path.home() / "Videos",
]


def _find_files(query: str, max_results: int = 20) -> list:
    query = query.lower().strip()
    if not query or len(query) < 2:
        return []
    results = []
    for root in _SEARCH_ROOTS:
        if not root.exists():
            continue
        try:
            for entry in root.rglob("*"):
                if len(results) >= max_results:
                    break
                if entry.is_file() and query in entry.name.lower():
                    try:
                        size = entry.stat().st_size
                        results.append((entry, size))
                    except Exception:
                        continue
        except Exception:
            continue
    results.sort(key=lambda x: -x[1])
    return results


def _format_size(size: int) -> str:
    b = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f}{unit}" if b != int(b) else f"{int(b)}{unit}"
        b /= 1024
    return f"{b:.1f}TB"


@ToolRegistry.register("file_search")
class FileSearchTool(BaseTool):
    tool_id = "file_search"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_search",
            description="Search, open, delete, or rename files",
            priority=55,
            timeout_seconds=15,
            metadata={"keywords": ["find file", "search file", "open file", "delete file",
                                    "rename file", "locate file", "where is"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.lower().strip()
        if any(w in t for w in ["delete ", "remove file ", "erase file "]):
            return _delete_file(t)
        if "rename " in t:
            return _rename_file(text)
        if any(w in t for w in ["open file ", "open ", "launch file "]):
            return _open_file(t)
        query = ""
        for prefix in ["find file ", "search file ", "locate file ", "where is ", "find "]:
            if t.startswith(prefix):
                query = t[len(prefix):]
                break
        if not query:
            for prefix in ["file named ", "called "]:
                if prefix in t:
                    query = t.split(prefix, 1)[-1].strip()
                    break
        if not query:
            return ToolResult(success=False, output="What file are you looking for?")
        results = _find_files(query)
        if not results:
            return ToolResult(success=False, output=f"No files found matching '{query}'.")
        lines = [f"Found {len(results)} file(s) matching '{query}':"]
        for path, size in results[:10]:
            rel = str(Path(*path.parts[2:])) if len(path.parts) > 2 else path.name
            lines.append(f"  - {rel} ({_format_size(size)})")
        if len(results) > 10:
            lines.append(f"  ... and {len(results)-10} more")
        return ToolResult(success=True, output="\n".join(lines))


def _open_file(t: str) -> ToolResult:
    query = t
    for prefix in ["open file ", "open ", "launch file "]:
        if t.startswith(prefix):
            query = t[len(prefix):]
            break
    if not query:
        return ToolResult(success=False, output="Open which file?")
    results = _find_files(query, max_results=5)
    if not results:
        path = Path(query.strip())
        if not path.is_absolute():
            for root in _SEARCH_ROOTS:
                p = root / query.strip()
                if p.exists() and p.is_file():
                    path = p
                    break
        if not path.exists() or not path.is_file():
            return ToolResult(success=False, output=f"File '{query}' not found.")
    else:
        path = results[0][0]
    try:
        os.startfile(path)
        return ToolResult(success=True, output=f"Opened {path.name}")
    except Exception as e:
        return ToolResult(success=False, output=f"Failed to open file: {e}")


def _delete_file(t: str) -> ToolResult:
    query = t
    for prefix in ["delete file ", "delete ", "remove file ", "erase file "]:
        if t.startswith(prefix):
            query = t[len(prefix):]
            break
    if not query:
        return ToolResult(success=False, output="Delete which file?")
    results = _find_files(query, max_results=5)
    if not results:
        return ToolResult(success=False, output=f"File '{query}' not found.")
    path = results[0][0]
    try:
        path.unlink()
        return ToolResult(success=True, output=f"Deleted {path.name}")
    except Exception as e:
        return ToolResult(success=False, output=f"Failed to delete file: {e}")


def _rename_file(t: str) -> ToolResult:
    m = re.search(r"rename\s+(.+?)\s+(?:to|as)\s+(.+)", t, re.I)
    if not m:
        return ToolResult(success=False, output='Say "rename file.txt to newname.txt"')
    src = m.group(1).strip()
    dst = m.group(2).strip()
    results = _find_files(src, max_results=5)
    if not results:
        return ToolResult(success=False, output=f"File '{src}' not found.")
    path = results[0][0]
    new_path = path.with_name(dst)
    try:
        path.rename(new_path)
        return ToolResult(success=True, output=f"Renamed {path.name} to {new_path.name}")
    except Exception as e:
        return ToolResult(success=False, output=f"Failed to rename file: {e}")
