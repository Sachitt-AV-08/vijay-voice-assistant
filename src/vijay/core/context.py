"""Persistent conversation context with memory integration."""

import json
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any

from vijay.config import get_config
from vijay.core.memory import MemoryService, Fact


_CONTEXT_PATH = Path.home() / ".vijay" / "context.json"
_CONTEXT_PATH.parent.mkdir(parents=True, exist_ok=True)
_MAX_HISTORY = 100


class ConversationContext:
    def __init__(self, memory: Optional[MemoryService] = None, skip_load: bool = False):
        self._lock = threading.Lock()
        self._history: List[Dict[str, str]] = []
        self._preferences: Dict[str, str] = {}
        self._memory = memory
        if not skip_load:
            self._load()

    def add(self, role: str, content: str) -> None:
        with self._lock:
            self._history.append({"role": role, "content": content})
            if len(self._history) > _MAX_HISTORY:
                self._history = self._history[-_MAX_HISTORY:]
            self._save()

    def recent(self, n: int = 10) -> List[Dict[str, str]]:
        with self._lock:
            return self._history[-n:]

    def clear(self) -> None:
        with self._lock:
            self._history.clear()
            self._save()

    def remember(self, key: str, value: str) -> None:
        with self._lock:
            self._preferences[key.lower()] = value
            self._save()
        if self._memory:
            self._memory.store(f"{key}={value}", "preference")

    def recall(self, key: str) -> Optional[str]:
        with self._lock:
            return self._preferences.get(key.lower())

    def search_memory(self, keyword: str) -> List[Fact]:
        if self._memory:
            return self._memory.recall(keyword)
        return []

    def _load(self) -> None:
        if not _CONTEXT_PATH.exists():
            return
        try:
            data = json.loads(_CONTEXT_PATH.read_text(encoding="utf-8"))
            self._history = data.get("history", [])
            self._preferences = data.get("preferences", {})
        except Exception:
            pass

    def _save(self) -> None:
        try:
            data = {
                "history": self._history,
                "preferences": self._preferences,
            }
            tmp = _CONTEXT_PATH.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(_CONTEXT_PATH)
        except Exception:
            pass


_context: Optional[ConversationContext] = None
_context_lock = threading.Lock()


def get_context(memory: Optional[MemoryService] = None) -> ConversationContext:
    global _context
    if _context is None:
        with _context_lock:
            if _context is None:
                _context = ConversationContext(memory=memory)
    return _context


def reset_context() -> None:
    global _context
    with _context_lock:
        _context = None
