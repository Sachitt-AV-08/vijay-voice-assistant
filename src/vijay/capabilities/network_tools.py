"""Network diagnostic tools — ping, DNS lookup, port check."""

import subprocess
import socket
from shutil import which

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("network_tools")
class NetworkTools(BaseTool):
    tool_id = "network_tools"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="network_tools",
            description="Network diagnostics — ping, DNS lookup, port check, IP info",
            priority=35,
            timeout_seconds=30,
            metadata={"keywords": ["ping", "dns", "network", "ip", "port", "traceroute"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()
        if text.startswith("ping "):
            target = text.replace("ping ", "", 1).strip()
            return _ping(target)
        if text.startswith("dns ") or text.startswith("lookup "):
            host = text.replace("dns ", "", 1).replace("lookup ", "", 1).strip()
            return _dns_lookup(host)
        if text.startswith("port ") or "check port" in text:
            parts = text.split()
            for p in parts:
                if p.isdigit():
                    host = [x for x in parts if "." in x or "://" in x]
                    host = host[0] if host else "localhost"
                    return _check_port(host, int(p))
            return ToolResult(success=False, output="Specify a host and port (e.g., 'port 80 on google.com')")
        if "my ip" in text or "what is my ip" in text:
            return _my_ip()
        return ToolResult(success=False, output="Try: ping google.com, dns example.com, port 80 localhost, my ip")


def _ping(target: str) -> ToolResult:
    try:
        param = "-n" if which("ping") else "-c"
        r = subprocess.run(["ping", param, "4", target], capture_output=True, text=True, timeout=15)
        out = r.stdout or r.stderr
        lines = [l for l in out.split("\n") if l.strip()][-3:]
        return ToolResult(success=r.returncode == 0, output="\n".join(lines) if lines else "No output")
    except Exception as e:
        return ToolResult(success=False, output=f"Ping failed: {e}")


def _dns_lookup(host: str) -> ToolResult:
    try:
        addrs = socket.getaddrinfo(host, 80)
        ips = sorted(set(a[4][0] for a in addrs))
        return ToolResult(success=True, output=f"{host} resolves to:\n" + "\n".join(ips))
    except Exception as e:
        return ToolResult(success=False, output=f"DNS lookup failed: {e}")


def _check_port(host: str, port: int) -> ToolResult:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        result = s.connect_ex((host, port))
        s.close()
        status = "open" if result == 0 else "closed"
        return ToolResult(success=result == 0, output=f"Port {port} on {host} is {status}")
    except Exception as e:
        return ToolResult(success=False, output=f"Port check failed: {e}")


def _my_ip() -> ToolResult:
    try:
        import json, urllib.request
        r = urllib.request.urlopen("https://api.ipify.org?format=json", timeout=5)
        data = json.loads(r.read())
        return ToolResult(success=True, output=f"Your public IP is {data['ip']}")
    except Exception as e:
        return ToolResult(success=False, output=f"Could not determine IP: {e}")
