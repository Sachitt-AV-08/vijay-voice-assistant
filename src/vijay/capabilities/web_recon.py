"""Web reconnaissance — WHOIS, DNS, HTTP headers."""

import json
import re
import socket
import urllib.request

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("web_recon")
class WebRecon(BaseTool):
    tool_id = "web_recon"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="web_recon",
            description="Web recon — WHOIS, DNS info, HTTP headers",
            priority=25,
            timeout_seconds=30,
            requires_confirmation=True,
            metadata={"keywords": ["whois", "dns info", "headers", "recon", "domain"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        t = text.lower()
        domain = _extract_domain(text)

        if not domain:
            return ToolResult(success=False, output="Provide a domain (e.g., 'example.com')")

        if "header" in t:
            return _http_headers(domain)
        if "dns" in t:
            return _dns_info(domain)
        if "whois" in t or "who is" in t:
            return _whois_lookup(domain)
        return _whois_lookup(domain)


def _extract_domain(text: str) -> str | None:
    m = re.search(
        r'(?:https?://)?(?:www\.)?([a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.'
        r'(?:[a-zA-Z]{2,}))',
        text
    )
    if m:
        return m.group(1)
    for word in text.split():
        word = word.strip(".,!?;:")
        if "." in word and not word.startswith(("what", "who", "how", "is")):
            if not word.startswith("http"):
                return word
    return None


def _whois_lookup(domain: str) -> ToolResult:
    try:
        req = urllib.request.Request(
            f"https://whois.freeaiapi.workers.dev/?domain={domain}",
            headers={"User-Agent": "VIJAY/1.0"},
        )
        r = urllib.request.urlopen(req, timeout=15)
        data = json.loads(r.read())
        lines = [f"WHOIS for {domain}:"]
        for key in ("registrar", "creation_date", "expiration_date", "name_servers", "organization"):
            val = data.get(key)
            if val:
                if isinstance(val, list):
                    val = ", ".join(val)
                lines.append(f"  {key.replace('_', ' ').title()}: {val}")
        return ToolResult(success=True, output="\n".join(lines) if len(lines) > 1 else "No WHOIS data available")
    except Exception as e:
        return ToolResult(success=False, output=f"WHOIS lookup failed: {e}")


def _dns_info(domain: str) -> ToolResult:
    try:
        lines = [f"DNS records for {domain}:"]
        for rec_type in ("A", "AAAA", "MX", "NS", "TXT"):
            try:
                result = socket.getaddrinfo(domain, 0, socket.AF_UNSPEC, socket.SOCK_STREAM)
                addrs = sorted(set(a[4][0] for a in result))
                if addrs:
                    lines.append(f"  A/AAAA: {', '.join(addrs)}")
            except Exception:
                pass
        lines.append("  (Limited DNS — use 'nslookup' or 'dig' for full records)")
        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output=f"DNS lookup failed: {e}")


def _http_headers(domain: str) -> ToolResult:
    try:
        url = f"https://{domain}"
        req = urllib.request.Request(url, headers={"User-Agent": "VIJAY/1.0"})
        r = urllib.request.urlopen(req, timeout=15)
        lines = [f"HTTP headers for {url}:"]
        for k, v in r.headers.items():
            lines.append(f"  {k}: {v}")
        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output=f"HTTP request failed: {e}")
