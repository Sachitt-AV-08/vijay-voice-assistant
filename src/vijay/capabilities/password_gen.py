"""Password generation capability."""

import secrets
import string

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("password_gen")
class PasswordGenTool(BaseTool):
    tool_id = "password_gen"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="password_gen",
            description="Generate secure random passwords",
            priority=25,
            timeout_seconds=5,
            metadata={"keywords": ["generate password", "password", "random password", "secure password"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").lower().strip()
        length = 16
        include_symbols = True
        count = 1

        for word in text.split():
            if word.isdigit():
                length = int(word)
                break

        if "no symbols" in text or "alphanumeric" in text:
            include_symbols = False

        if "10 " in text or "ten " in text:
            count = 10
        elif "5 " in text or "five " in text:
            count = 5
        elif "20 " in text:
            count = 20

        length = max(8, min(128, length))
        passwords = []
        chars = string.ascii_letters + string.digits
        if include_symbols:
            chars += "!@#$%^&*()-_=+[]{}|;:,.<>?"

        for _ in range(count):
            pwd = "".join(secrets.choice(chars) for _ in range(length))
            passwords.append(pwd)

        if count == 1:
            return ToolResult(success=True, output=f"Generated password ({length} chars):\n{passwords[0]}")
        lines = [f"Generated {count} passwords ({length} chars):"]
        for i, p in enumerate(passwords, 1):
            lines.append(f"  {i}. {p}")
        return ToolResult(success=True, output="\n".join(lines))
