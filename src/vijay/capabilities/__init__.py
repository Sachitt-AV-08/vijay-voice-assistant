"""Capabilities package — auto-discovered tools registered via ToolRegistry."""

from vijay.core.registry import ToolRegistry

_MODULES = [
    "ai", "automation", "media", "system", "web", "web_augment", "whatsapp",
    "weather", "news", "stocks", "calculator", "clipboard", "files",
    "calendar_tool", "email_tool", "monitor",
    "translation", "password_gen", "network_tools", "notes",
    "process_manager", "security_tools",
    "credential_tools", "web_recon", "instagram_tools", "vault_tools",
]


def discover_all() -> None:
    for mod_name in _MODULES:
        try:
            __import__(f"vijay.capabilities.{mod_name}")
        except Exception:
            pass


discover_all()
