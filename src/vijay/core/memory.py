"""Memory — background fact extraction from voice conversations."""

import json
import os
import queue
import re
import threading
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from vijay.core.bus import EventType, get_event_bus
from vijay.config import VIJAVConfig, get_config


@dataclass
class Fact:
    text: str
    source: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class FactStore:
    def add(self, fact: Fact) -> bool: ...
    def add_many(self, facts: List[Fact]) -> int: ...
    def list(self) -> List[Fact]: ...
    def clear(self) -> None: ...
    def count(self) -> int: ...
    def search(self, keyword: str) -> List[Fact]: ...


class LocalFactStore(FactStore):
    def __init__(self, path: Optional[Path] = None, max_facts: int = 500):
        self._path = path or Path.home() / ".vijay" / "facts.jsonl"
        self._max_facts = max_facts
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, fact: Fact) -> bool:
        with self._lock:
            existing = self._read_all()
            texts = {f.text.lower() for f in existing}
            if fact.text.lower() in texts:
                return False
            line = json.dumps(asdict(fact), ensure_ascii=False) + "\n"
            with open(self._path, "a", encoding="utf-8") as f:
                f.write(line)
            self._trim()
            return True

    def add_many(self, facts: List[Fact]) -> int:
        count = 0
        for f in facts:
            if self.add(f):
                count += 1
        return count

    def list(self) -> List[Fact]:
        with self._lock:
            return self._read_all()

    def clear(self) -> None:
        with self._lock:
            self._path.unlink(missing_ok=True)

    def count(self) -> int:
        return len(self.list())

    def search(self, keyword: str) -> List[Fact]:
        kw = keyword.lower()
        return [f for f in self.list() if kw in f.text.lower()]

    def _read_all(self) -> List[Fact]:
        if not self._path.exists():
            return []
        facts = []
        for line in self._path.read_text(encoding="utf-8").strip().split("\n"):
            if not line.strip():
                continue
            try:
                data = json.loads(line)
                facts.append(Fact(**data))
            except Exception:
                continue
        return facts

    def _trim(self) -> None:
        if not self._path.exists():
            return
        facts = self._read_all()
        if len(facts) <= self._max_facts:
            return
        keep = facts[-self._max_facts:]
        self._path.write_text(
            "\n".join(json.dumps(asdict(f), ensure_ascii=False) for f in keep) + "\n",
            encoding="utf-8"
        )


_EXTRACTION_PATTERNS = [
    (re.compile(r"(?i)(?:i\s+(?:like|love|prefer|hate|dislike)\s+)(.+)"), "preference"),
    (re.compile(r"(?i)(?:my\s+(?:name\s+is|email\s+is|phone\s+is)\s+)(.+)"), "personal"),
    (re.compile(r"(?i)(?:set\s+(\w+)\s+to\s+)(.+)"), "setting"),
    (re.compile(r"(?i)(?:remember\s+that\s+)(.+)"), "memory"),
    (re.compile(r"(?i)(?:don'?t\s+(?:like|want)\s+)(.+)"), "negative_preference"),
]


def extract_facts(text: str, max_per_turn: int = 10, max_length: int = 200) -> List[Fact]:
    facts = []
    seen = set()
    for pat, source in _EXTRACTION_PATTERNS:
        for m in pat.finditer(text):
            content = m.group(1).strip() if m.lastindex == 1 else f"{m.group(1)}={m.group(2)}"
            content = content[:max_length]
            key = content.lower()
            if key not in seen:
                seen.add(key)
                facts.append(Fact(text=content, source=source))
                if len(facts) >= max_per_turn:
                    return facts
    return facts


class MemoryService:
    def __init__(self, store: Optional[FactStore] = None, config: Optional[VIJAVConfig] = None):
        self._config = config or get_config()
        self._store = store or LocalFactStore(max_facts=self._config.memory_max_facts)
        self._queue: queue.Queue = queue.Queue(maxsize=self._config.memory_queue_size)
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._worker, daemon=True, name="memory-worker")
        self._thread.start()
        bus = get_event_bus()
        self._sub_token = bus.subscribe(EventType.VOICE_COMMAND_END, self._on_command_end)

    def stop(self) -> None:
        self._running = False

    def submit(self, text: str, source: str = "voice") -> bool:
        try:
            self._queue.put_nowait((text, source))
            return True
        except queue.Full:
            return False

    def store(self, text: str, source: str = "") -> bool:
        return self._store.add(Fact(text=text, source=source))

    def recall(self, keyword: str) -> List[Fact]:
        return self._store.search(keyword)

    def list_all(self) -> List[Fact]:
        return self._store.list()

    def _worker(self) -> None:
        while self._running:
            try:
                item = self._queue.get(timeout=0.5)
                if item is None:
                    break
                text, source = item
                facts = extract_facts(text, max_per_turn=self._config.memory_max_facts_per_turn)
                self._store.add_many(facts)
            except queue.Empty:
                continue
            except Exception:
                continue

    def _on_command_end(self, event) -> None:
        text = event.data.get("text", "")
        if text:
            self.submit(text, "voice")
