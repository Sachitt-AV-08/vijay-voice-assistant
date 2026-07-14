"""EventBus — typed events with subscribe/unsubscribe."""

import threading
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional
from uuid import uuid4


class EventType(Enum):
    VOICE_STT_START = auto()
    VOICE_STT_RESULT = auto()
    VOICE_WAKE_DETECTED = auto()
    VOICE_COMMAND_START = auto()
    VOICE_COMMAND_END = auto()
    TTS_START = auto()
    TTS_DONE = auto()
    TOOL_START = auto()
    TOOL_DONE = auto()
    TOOL_TIMEOUT = auto()
    TOOL_ERROR = auto()
    MEMORY_STORE = auto()
    MEMORY_RECALL = auto()
    ENGINE_HEALTH = auto()
    ENGINE_ERROR = auto()
    LOOPGUARD_VIOLATION = auto()
    BOUNDARY_SCAN = auto()
    BOUNDARY_BLOCK = auto()
    SKILL_START = auto()
    SKILL_DONE = auto()
    CONFIG_CHANGE = auto()
    STATUS_CHANGE = auto()


@dataclass
class Event:
    etype: EventType
    data: Dict[str, Any] = field(default_factory=dict)
    source: Optional[str] = None


Listener = Callable[[Event], None]


class EventBus:
    def __init__(self, record_history: bool = False):
        self._lock = threading.Lock()
        self._subscribers: Dict[EventType, List[Listener]] = {}
        self._history: List[Event] = [] if record_history else None

    def subscribe(self, etype: EventType, callback: Listener) -> str:
        token = uuid4().hex[:12]
        wrapped = _ListenerWrapper(callback, token)
        with self._lock:
            self._subscribers.setdefault(etype, []).append(wrapped)
        return token

    def unsubscribe(self, token: str) -> bool:
        with self._lock:
            for etype, listeners in self._subscribers.items():
                for i, w in enumerate(listeners):
                    if w.token == token:
                        listeners.pop(i)
                        return True
        return False

    def unsubscribe_by_callback(self, callback: Listener) -> bool:
        with self._lock:
            for etype, listeners in self._subscribers.items():
                for i, w in enumerate(listeners):
                    if w.callback is callback:
                        listeners.pop(i)
                        return True
        return False

    def emit(self, event: Event) -> None:
        if self._history is not None:
            self._history.append(event)
        with self._lock:
            listeners = list(self._subscribers.get(event.etype, []))
        for wrapped in listeners:
            try:
                wrapped.callback(event)
            except Exception:
                pass

    def clear(self) -> None:
        with self._lock:
            self._subscribers.clear()

    @property
    def history(self) -> List[Event]:
        return list(self._history) if self._history else []


class _ListenerWrapper:
    __slots__ = ("callback", "token")
    def __init__(self, callback: Listener, token: str):
        self.callback = callback
        self.token = token


_BUS: Optional[EventBus] = None
_BUS_LOCK = threading.Lock()


def get_event_bus() -> EventBus:
    global _BUS
    if _BUS is None:
        with _BUS_LOCK:
            if _BUS is None:
                _BUS = EventBus()
    return _BUS


def reset_event_bus() -> None:
    global _BUS
    with _BUS_LOCK:
        _BUS = EventBus(record_history=True)


def emit(etype: EventType, data: Optional[Dict] = None, source: Optional[str] = None) -> None:
    get_event_bus().emit(Event(etype=etype, data=data or {}, source=source))


def subscribe(etype: EventType, callback: Listener) -> str:
    return get_event_bus().subscribe(etype, callback)


def unsubscribe(token_or_callback) -> bool:
    if isinstance(token_or_callback, str):
        return get_event_bus().unsubscribe(token_or_callback)
    return get_event_bus().unsubscribe_by_callback(token_or_callback)
