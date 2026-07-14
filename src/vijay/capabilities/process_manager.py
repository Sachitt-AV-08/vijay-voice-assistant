"""Process management capability — list, kill processes."""

import subprocess
import re

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


@ToolRegistry.register("process_manager")
class ProcessManager(BaseTool):
    tool_id = "process_manager"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="process_manager",
            description="List running processes or kill a process",
            priority=30,
            timeout_seconds=15,
            metadata={"keywords": ["process", "task manager", "kill process", "running apps"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()
        if "list" in text or "show" in text or "running" in text:
            return _list_processes()
        m = re.search(r"kill (\S+)", text)
        if m:
            return _kill_process(m.group(1))
        m = re.search(r"stop (\S+)", text)
        if m:
            return _kill_process(m.group(1))
        return ToolResult(success=False, output='Say "list processes" or "kill notepad"')


def _list_processes() -> ToolResult:
    if HAS_PSUTIL:
        try:
            procs = sorted(psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]),
                         key=lambda p: p.info["memory_percent"] or 0, reverse=True)[:20]
            lines = ["Top 20 processes by memory:"]
            for p in procs:
                try:
                    name = p.info["name"] or "?"
                    pid = p.info["pid"]
                    mem = p.info["memory_percent"] or 0
                    lines.append(f"  {name} (PID {pid}) - {mem:.1f}% mem")
                except Exception:
                    continue
            return ToolResult(success=True, output="\n".join(lines))
        except Exception as e:
            return ToolResult(success=False, output=f"Process list failed: {e}")
    try:
        r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=10)
        lines = ["Running processes:"]
        for line in r.stdout.split("\n")[:25]:
            parts = line.strip().strip('"').split('","')
            if parts:
                lines.append(f"  {parts[0]} (PID {parts[1] if len(parts) > 1 else '?'})")
        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output=f"Process list failed: {e}")


def _kill_process(name: str) -> ToolResult:
    try:
        if not name.endswith(".exe"):
            name += ".exe"
        r = subprocess.run(["taskkill", "/f", "/im", name], capture_output=True, text=True, timeout=10)
        if r.returncode == 0:
            return ToolResult(success=True, output=f"Killed {name}")
        return ToolResult(success=False, output=r.stderr.strip() or f"Could not kill {name}")
    except Exception as e:
        return ToolResult(success=False, output=f"Kill failed: {e}")
