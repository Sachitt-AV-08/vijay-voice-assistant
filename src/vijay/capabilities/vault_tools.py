"""Local encrypted vault for secrets."""

import json
import os
from pathlib import Path

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry

try:
    from cryptography.fernet import Fernet
    HAS_FERNET = True
except ImportError:
    HAS_FERNET = False


_VAULT_DIR = Path.home() / ".vijay" / "vault"
_VAULT_DIR.mkdir(parents=True, exist_ok=True)
_KEY_FILE = _VAULT_DIR / "vault.key"
_VAULT_FILE = _VAULT_DIR / "vault.json"


def _get_cipher():
    if not _KEY_FILE.exists():
        key = Fernet.generate_key()
        _KEY_FILE.write_text(key.decode(), encoding="utf-8")
    key = _KEY_FILE.read_text(encoding="utf-8").encode()
    return Fernet(key)


def _load_vault() -> dict:
    if _VAULT_FILE.exists():
        try:
            cipher = _get_cipher()
            encrypted = _VAULT_FILE.read_bytes()
            decrypted = cipher.decrypt(encrypted)
            return json.loads(decrypted)
        except Exception:
            return {}
    return {}


def _save_vault(data: dict) -> None:
    cipher = _get_cipher()
    encrypted = cipher.encrypt(json.dumps(data).encode())
    _VAULT_FILE.write_bytes(encrypted)


@ToolRegistry.register("vault_tools")
class VaultTools(BaseTool):
    tool_id = "vault_tools"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="vault_tools",
            description="Store and retrieve secrets in local encrypted vault",
            priority=25,
            timeout_seconds=10,
            requires_confirmation=True,
            metadata={"keywords": ["vault", "secret", "password save", "store password", "get password"]},
        )

    def execute(self, **params) -> ToolResult:
        if not HAS_FERNET:
            return ToolResult(success=False, output="cryptography not installed — run: pip install cryptography")
        text = params.get("text", "").strip()
        t = text.lower()

        if "list" in t or "show all" in t or "get all" in t:
            vault = _load_vault()
            if not vault:
                return ToolResult(success=True, output="Vault is empty")
            lines = [f"Vault entries ({len(vault)}):"]
            for k in vault:
                lines.append(f"  - {k}")
            return ToolResult(success=True, output="\n".join(lines))

        if "save " in t or "store " in t or "remember " in t:
            return _save_to_vault(text)
        if "get " in t or "retrieve " in t or "show " in t:
            return _get_from_vault(text)
        if "delete " in t or "remove " in t:
            return _delete_from_vault(text)

        return ToolResult(success=False, output='Say "save my email as user@example.com" or "get my email"')


def _save_to_vault(text: str) -> ToolResult:
    t = text.lower()
    for prefix in ["save ", "store ", "remember "]:
        if t.startswith(prefix):
            content = text[len(prefix):].strip()
            break
    else:
        content = text
    parts = content.split(" as ", 1) if " as " in content else content.split(" is ", 1)
    if len(parts) == 2:
        key = parts[0].strip().lower()
        value = parts[1].strip()
    else:
        key = "default"
        value = content
    vault = _load_vault()
    vault[key] = value
    _save_vault(vault)
    return ToolResult(success=True, output=f"Saved '{key}' to vault")


def _get_from_vault(text: str) -> ToolResult:
    t = text.lower()
    for prefix in ["get ", "retrieve ", "show "]:
        if t.startswith(prefix):
            key = text[len(prefix):].strip().lower()
            break
    else:
        key = t.strip().lower()
    vault = _load_vault()
    if key in vault:
        return ToolResult(success=True, output=f"{key}: {vault[key]}")
    return ToolResult(success=False, output=f"'{key}' not found in vault")


def _delete_from_vault(text: str) -> ToolResult:
    t = text.lower()
    for prefix in ["delete ", "remove "]:
        if t.startswith(prefix):
            key = text[len(prefix):].strip().lower()
            break
    else:
        key = t.strip().lower()
    vault = _load_vault()
    if key in vault:
        del vault[key]
        _save_vault(vault)
        return ToolResult(success=True, output=f"Deleted '{key}' from vault")
    return ToolResult(success=False, output=f"'{key}' not found in vault")
