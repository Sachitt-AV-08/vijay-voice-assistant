"""Security scanning capability — file hash, port scan, basic checks."""

import hashlib
import os
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("security_tools")
class SecurityTools(BaseTool):
    tool_id = "security_tools"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="security_tools",
            description="Basic security checks — file hash, integrity check",
            priority=30,
            timeout_seconds=30,
            requires_confirmation=True,
            metadata={"keywords": ["hash", "checksum", "verify", "sha256", "md5"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()
        if text.startswith("hash ") or text.startswith("checksum "):
            path = text.replace("hash ", "", 1).replace("checksum ", "", 1).strip()
            return _compute_hash(path)
        if "verify" in text:
            return ToolResult(success=False, output="File verification requires known hash — use 'hash <path>'")
        return ToolResult(success=False, output='Try: "hash C:\\path\\to\\file.exe"')


def _compute_hash(path_str: str) -> ToolResult:
    path = Path(path_str.strip().strip('"'))
    if not path.exists():
        expanded = Path.home() / path_str.strip().strip('"')
        if expanded.exists():
            path = expanded
        else:
            return ToolResult(success=False, output=f"File not found: {path}")
    if not path.is_file():
        return ToolResult(success=False, output=f"Not a file: {path}")
    try:
        sha256 = hashlib.sha256()
        md5 = hashlib.md5()
        size = path.stat().st_size
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                sha256.update(chunk)
                md5.update(chunk)
        return ToolResult(success=True, output=(
            f"File: {path.name} ({_format_size(size)})\n"
            f"SHA256: {sha256.hexdigest()}\n"
            f"MD5: {md5.hexdigest()}"
        ))
    except Exception as e:
        return ToolResult(success=False, output=f"Hash failed: {e}")


def _format_size(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f}{unit}" if size != int(size) else f"{int(size)}{unit}"
        size /= 1024
    return f"{size:.1f}TB"
