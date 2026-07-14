"""System monitoring capability — CPU, memory, disk, battery."""

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


@ToolRegistry.register("monitor")
class MonitorTool(BaseTool):
    tool_id = "monitor"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="monitor",
            description="Check system health — CPU, memory, disk, battery",
            priority=40,
            timeout_seconds=10,
            metadata={"keywords": ["system health", "cpu", "memory", "disk", "battery", "status"]},
        )

    def execute(self, **params) -> ToolResult:
        if not HAS_PSUTIL:
            return ToolResult(success=False, output="psutil not installed — run: pip install psutil")
        try:
            cpu = psutil.cpu_percent(interval=0.5)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            lines = [
                f"CPU: {cpu}%",
                f"Memory: {mem.percent}% ({mem.used // (1024**3)}GB / {mem.total // (1024**3)}GB)",
                f"Disk: {disk.percent}% ({disk.used // (1024**3)}GB / {disk.total // (1024**3)}GB)",
            ]
            bat = psutil.sensors_battery()
            if bat:
                lines.append(f"Battery: {bat.percent}% {'(charging)' if bat.power_plugged else '(discharging)'}")
            return ToolResult(success=True, output="\n".join(lines))
        except Exception as e:
            return ToolResult(success=False, output=f"Monitor error: {e}")
