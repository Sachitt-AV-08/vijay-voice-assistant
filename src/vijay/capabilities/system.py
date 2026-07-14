"""System control capability — shutdown, restart, lock, system info."""

import os
import platform

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("system")
class SystemTool(BaseTool):
    tool_id = "system"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="system",
            description="System control — shutdown, restart, lock, system info, time, date",
            priority=60,
            timeout_seconds=15,
            requires_confirmation=True,
            metadata={"keywords": ["shutdown", "restart", "lock", "system info", "time", "date"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()

        if "shutdown" in text or "shut down" in text:
            if "cancel" in text:
                os.system("shutdown /a")
                return ToolResult(success=True, output="Shutdown cancelled")
            os.system("shutdown /s /f /t 10")
            return ToolResult(success=True, output="Shutting down in 10 seconds")

        if "restart" in text or "reboot" in text:
            os.system("shutdown /r /f /t 10")
            return ToolResult(success=True, output="Restarting in 10 seconds")

        if "lock" in text:
            if os.name == "nt":
                import ctypes
                ctypes.windll.user32.LockWorkStation()
                return ToolResult(success=True, output="Workstation locked")
            else:
                os.system("gnome-screensaver-command -l 2>/dev/null || loginctl lock-session")
                return ToolResult(success=True, output="System locked")

        if "sleep" in text or "standby" in text:
            if os.name == "nt":
                os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
                return ToolResult(success=True, output="Going to sleep")
            return ToolResult(success=False, output="Sleep not supported on this platform")

        if "info" in text or "specs" in text or "system" in text:
            return _system_info()

        if "time" in text or "date" in text:
            import datetime
            now = datetime.datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")
            return ToolResult(success=True, output=f"The current {now}")

        if "uptime" in text:
            return _uptime()

        return ToolResult(success=False, output='Try: "system info", "time", "shutdown", "restart"')


def _system_info() -> ToolResult:
    info = {
        "OS": platform.system(),
        "OS Version": platform.version(),
        "Machine": platform.machine(),
        "Processor": platform.processor(),
        "Hostname": platform.node(),
        "Python": platform.python_version(),
    }
    lines = [f"{k}: {v}" for k, v in info.items()]
    return ToolResult(success=True, output="\n".join(lines))


def _uptime() -> ToolResult:
    try:
        import psutil
        uptime_secs = int(psutil.boot_time())
    except ImportError:
        import subprocess
        try:
            r = subprocess.run(["wmic", "os", "get", "lastbootuptime"], capture_output=True, text=True)
            lines = [l.strip() for l in r.stdout.split("\n") if l.strip() and not l.startswith("Last")]
            if lines:
                import datetime
                boot = datetime.datetime.strptime(lines[0][:14], "%Y%m%d%H%M%S")
                uptime_secs = int(boot.timestamp())
            else:
                return ToolResult(success=False, output="Could not determine uptime")
        except Exception:
            return ToolResult(success=False, output="Could not determine uptime")

    import datetime
    now = datetime.datetime.now()
    boot = datetime.datetime.fromtimestamp(uptime_secs)
    delta = now - boot
    days = delta.days
    hours, remainder = divmod(delta.seconds, 3600)
    minutes, _ = divmod(remainder, 60)
    return ToolResult(success=True, output=f"Uptime: {days}d {hours}h {minutes}m")
