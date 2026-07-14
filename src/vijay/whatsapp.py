"""WhatsApp integration — send messages, open chats, connect."""

import os
import re
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import quote


def find_whatsapp_exe() -> str | None:
    possible = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "WhatsApp" / "WhatsApp.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "WhatsApp" / "WhatsApp.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "WhatsApp" / "WhatsApp.exe",
    ]
    for p in possible:
        if p.exists():
            return str(p)
    return None


def open_whatsapp() -> str:
    exe = find_whatsapp_exe()
    if exe:
        subprocess.Popen([exe])
        return "opened WhatsApp desktop"
    webbrowser.open("https://web.whatsapp.com")
    return "opened WhatsApp Web in browser"


def send_whatsapp(phone: str, message: str) -> str:
    phone_clean = re.sub(r"[^\d+]", "", phone)
    if not phone_clean:
        return "invalid phone number"
    encoded = quote(message)
    url = f"https://wa.me/{phone_clean}?text={encoded}"
    webbrowser.open(url)
    return f"opened WhatsApp to {phone_clean}"


def send_to_contact(name: str, message: str) -> str:
    contact_map = _load_contacts()
    phone = contact_map.get(name.lower().strip())
    if phone:
        return send_whatsapp(phone, message)
    return f"contact '{name}' not found. Try: send whatsapp to +919876543210"


_CONTACTS_CACHE = None


def _load_contacts() -> dict[str, str]:
    global _CONTACTS_CACHE
    if _CONTACTS_CACHE is not None:
        return _CONTACTS_CACHE
    contacts_file = Path(__file__).resolve().parent / "contacts.txt"
    _CONTACTS_CACHE = {}
    if contacts_file.exists():
        for line in contacts_file.read_text().splitlines():
            line = line.strip()
            if "=" in line:
                name, phone = line.split("=", 1)
                _CONTACTS_CACHE[name.strip().lower()] = phone.strip()
    return _CONTACTS_CACHE


def add_contact(name: str, phone: str) -> str:
    contacts = _load_contacts()
    contacts[name.lower().strip()] = phone
    contacts_file = Path(__file__).resolve().parent / "contacts.txt"
    contacts_file.write_text(
        "\n".join(f"{k}={v}" for k, v in sorted(contacts.items()))
    )
    global _CONTACTS_CACHE
    _CONTACTS_CACHE = contacts
    return f"added contact {name}"
