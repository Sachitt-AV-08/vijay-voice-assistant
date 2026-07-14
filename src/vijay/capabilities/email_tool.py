"""Email capability — stdlib IMAP/SMTP."""

import imaplib
import json
import re
import smtplib
from email.mime.text import MIMEText
from email.header import decode_header
from pathlib import Path

from cryptography.fernet import Fernet

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

_EMAIL_DIR = Path.home() / ".vijay" / "email"
_EMAIL_DIR.mkdir(parents=True, exist_ok=True)
_CONFIG_FILE = _EMAIL_DIR / "config.json"
_KEY_FILE = _EMAIL_DIR / "key.key"


def _get_fernet() -> Fernet:
    if _KEY_FILE.exists():
        key = _KEY_FILE.read_bytes()
    else:
        key = Fernet.generate_key()
        _KEY_FILE.write_bytes(key)
    return Fernet(key)


def _encrypt_value(value: str) -> str:
    if not value:
        return ""
    return _get_fernet().encrypt(value.encode()).decode()


def _decrypt_value(value: str) -> str:
    if not value or not value.startswith("gAAAAA"):
        return value
    return _get_fernet().decrypt(value.encode()).decode()

_DEFAULT_CONFIG = {
    "imap_server": "imap.gmail.com",
    "imap_port": 993,
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "email": "",
    "password": "",
    "use_app_password": True,
}


def _load_config() -> dict:
    if _CONFIG_FILE.exists():
        try:
            cfg = {**_DEFAULT_CONFIG, **json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))}
            cfg["password"] = _decrypt_value(cfg.get("password", ""))
            return cfg
        except Exception:
            pass
    return dict(_DEFAULT_CONFIG)


def _save_config(cfg: dict):
    out = dict(cfg)
    out["password"] = _encrypt_value(out.get("password", ""))
    _CONFIG_FILE.write_text(json.dumps(out, indent=2), encoding="utf-8")


@ToolRegistry.register("email")
class EmailTool(BaseTool):
    tool_id = "email"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="email",
            description="Send or read email via SMTP/IMAP",
            priority=60,
            timeout_seconds=20,
            metadata={"keywords": ["email", "mail", "gmail", "send email",
                                    "inbox", "compose", "configure email"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        t = text.lower().strip()

        if any(w in t for w in ["configure", "setup", "config"]):
            return _configure(text)

        cfg = _load_config()
        if not cfg.get("email") or not cfg.get("password"):
            return ToolResult(success=False,
                output="Email not configured. Say 'configure email user@gmail.com APP_PASSWORD'")

        if any(w in t for w in ["inbox", "read", "check mail", "unread", "new mail"]):
            return _read_inbox(cfg)

        if any(w in t for w in ["send", "email ", "mail "]):
            return _send_email(cfg, text)

        return ToolResult(success=False, output='Say "read my inbox" or "send email to name@example.com"')


def _configure(text: str) -> ToolResult:
    cfg = _load_config()
    m = re.search(r"(\S+@\S+)\s+(\S+)", text)
    if m:
        cfg["email"] = m.group(1)
        cfg["password"] = m.group(2)
        _save_config(cfg)
        return ToolResult(success=True, output=f"Email configured for {cfg['email']}")
    m = re.search(r"email\s+(\S+@\S+)", text, re.I)
    if m:
        cfg["email"] = m.group(1)
        _save_config(cfg)
        return ToolResult(success=True,
            output=f"Email set to {cfg['email']}. Say 'configure email user@gmail.com YOUR_APP_PASSWORD'")
    return ToolResult(success=False, output='Say "configure email user@gmail.com YOUR_APP_PASSWORD"')


def _read_inbox(cfg: dict) -> ToolResult:
    try:
        mail = imaplib.IMAP4_SSL(cfg["imap_server"], cfg["imap_port"])
        mail.login(cfg["email"], cfg["password"])
        mail.select("INBOX")
        _, data = mail.search(None, "UNSEEN")
        unread_ids = data[0].split() if data[0] else []
        if unread_ids:
            num_ids = unread_ids[-5:]
        else:
            _, data = mail.search(None, "ALL")
            all_ids = data[0].split() if data[0] else []
            num_ids = all_ids[-5:] if all_ids else []
        if not num_ids:
            mail.logout()
            return ToolResult(success=True, output="Inbox is empty.")

        lines = [f"Recent emails ({len(unread_ids)} unread):"]
        for mid in reversed(num_ids):
            _, msg_data = mail.fetch(mid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            raw = msg_data[0][1].decode("utf-8", errors="replace") if msg_data[0][1] else ""
            sender = ""
            subject = ""
            for line in raw.splitlines():
                if line.lower().startswith("from:"):
                    sender = line[5:].strip()
                elif line.lower().startswith("subject:"):
                    subject = _decode_header_value(line[8:].strip())
            preview = subject[:40] + ("..." if len(subject) > 40 else "")
            lines.append(f"  - {sender} - {preview}")

        mail.logout()
        return ToolResult(success=True, output="\n".join(lines))
    except imaplib.IMAP4.error as e:
        return ToolResult(success=False, output=f"IMAP error: {e}")
    except Exception as e:
        return ToolResult(success=False, output=f"Failed to read inbox: {e}")


def _send_email(cfg: dict, text: str) -> ToolResult:
    to = ""
    to_m = re.search(r"(?:to|send)\s+([\w.@]+)", text, re.I)
    if to_m:
        to = to_m.group(1).strip().lower()
    if not to:
        return ToolResult(success=False, output="Who should I send to?")
    try:
        msg = MIMEText("Sent via VIJAY AI Assistant")
        msg["Subject"] = "Message from VIJAY"
        msg["From"] = cfg["email"]
        msg["To"] = to
        with smtplib.SMTP(cfg["smtp_server"], cfg["smtp_port"]) as s:
            s.starttls()
            s.login(cfg["email"], cfg["password"])
            s.send_message(msg)
        return ToolResult(success=True, output=f"Email sent to {to}")
    except Exception as e:
        return ToolResult(success=False, output=f"Failed to send email: {e}")


def _decode_header_value(val: str) -> str:
    try:
        parts = decode_header(val)
        return "".join(p.decode(charset or "utf-8", errors="replace") if isinstance(p, bytes) else p for p, charset in parts)
    except Exception:
        return val
