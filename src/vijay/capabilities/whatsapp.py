"""WhatsApp capability — web automation and notification."""

import os
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


_CONTACTS_FILE = Path.home() / ".vijay" / "whatsapp_contacts.json"


def _load_contacts() -> dict:
    import json
    if _CONTACTS_FILE.exists():
        try:
            return json.loads(_CONTACTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_contacts(contacts: dict) -> None:
    import json
    _CONTACTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _CONTACTS_FILE.write_text(json.dumps(contacts, indent=2), encoding="utf-8")


@ToolRegistry.register("whatsapp")
class WhatsAppTool(BaseTool):
    tool_id = "whatsapp"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="whatsapp",
            description="WhatsApp integration — send messages, manage contacts",
            priority=50,
            timeout_seconds=30,
            metadata={"keywords": ["whatsapp", "whats app", "wa", "message"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        t = text.lower()

        if "open whatsapp" in t or "launch whatsapp" in t:
            return _open_whatsapp()

        if "add contact" in t:
            return _add_contact(text)
        if "list contacts" in t or "my contacts" in t:
            return _list_contacts()

        contacts = _load_contacts()
        for name, phone in contacts.items():
            if name.lower() in t:
                message = text.lower().replace(name.lower(), "", 1).strip()
                for prefix in ["message ", "send ", "tell ", "text ", "whatsapp "]:
                    if message.startswith(prefix):
                        message = message[len(prefix):].strip()
                if message:
                    return _send_whatsapp(phone, message)
                return ToolResult(success=False, output=f"What should I send to {name}?")

        if t.startswith("send ") or t.startswith("message ") or t.startswith("whatsapp "):
            parts = text.split(None, 2)
            if len(parts) >= 3:
                recipient = parts[1].lower()
                message = parts[2]
                if recipient in contacts:
                    return _send_whatsapp(contacts[recipient], message)
                return ToolResult(success=False, output=f"Contact '{recipient}' not found — add them first")

        return ToolResult(success=False, output='Say "message mom how are you" or "add contact mom +1234567890"')


def _open_whatsapp() -> ToolResult:
    webbrowser.open("https://web.whatsapp.com")
    return ToolResult(success=True, output="Opened WhatsApp Web in browser")


def _add_contact(text: str) -> ToolResult:
    t = text.lower()
    for prefix in ["add contact "]:
        if t.startswith(prefix):
            rest = text[len(prefix):].strip()
            break
    else:
        rest = text
    if " as " in rest:
        name, phone = rest.split(" as ", 1)
        phone = phone.strip().lstrip("+")
    else:
        parts = rest.rsplit(None, 1)
        if len(parts) == 2 and parts[1].startswith("+") or parts[1].isdigit():
            name, phone = parts
            phone = phone.lstrip("+")
        else:
            return ToolResult(success=False, output='Say "add contact mom +1234567890"')

    contacts = _load_contacts()
    contacts[name.strip().lower()] = phone.strip()
    _save_contacts(contacts)
    return ToolResult(success=True, output=f"Added contact: {name.strip()}")


def _list_contacts() -> ToolResult:
    contacts = _load_contacts()
    if not contacts:
        return ToolResult(success=True, output="No contacts saved")
    lines = [f"You have {len(contacts)} contact(s):"]
    for name, phone in sorted(contacts.items()):
        lines.append(f"  {name}: +{phone}")
    return ToolResult(success=True, output="\n".join(lines))


def _send_whatsapp(phone: str, message: str) -> ToolResult:
    phone = phone.lstrip("+").replace(" ", "").replace("-", "")
    encoded = urllib.parse.quote(message)
    url = f"https://wa.me/{phone}?text={encoded}"
    webbrowser.open(url)
    return ToolResult(success=True, output=f"Opened WhatsApp to send message to +{phone}")
