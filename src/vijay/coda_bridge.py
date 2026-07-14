"""Bridge between voice commands and AI backend — pluggable interface."""

import json
import threading
from typing import Any, Optional


class BackendInterface:
    def process(self, text: str) -> str:
        raise NotImplementedError

    def available(self) -> bool:
        return False


class FallbackBackend(BackendInterface):
    def process(self, text: str) -> str:
        return ""

    def available(self) -> bool:
        return False


class CodaBridge:
    def __init__(self, backend: Optional[BackendInterface] = None):
        self._backend = backend or FallbackBackend()

    def process(self, text: str) -> str:
        return self._backend.process(text)

    def available(self) -> bool:
        return self._backend.available()


_backend_lock = threading.Lock()
_bridge: Optional[CodaBridge] = None


def get_bridge() -> CodaBridge:
    global _bridge
    if _bridge is None:
        with _backend_lock:
            if _bridge is None:
                _bridge = CodaBridge()
    return _bridge


def process_with_backend(text: str) -> dict[str, Any]:
    bridge = get_bridge()
    return {
        "intent": "chat",
        "validation": {"allowed": True, "reason": "local fallback"},
        "tool_call": "",
    }
