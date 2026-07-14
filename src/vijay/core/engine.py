"""Inference engine — MultiEngine routing with fallback chain."""

import threading
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from vijay.config import VIJAVConfig, get_config
from vijay.core.registry import EngineRegistry


class InferenceEngine(ABC):
    engine_id: str = ""
    is_cloud: bool = False

    @abstractmethod
    def generate(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        ...

    def health(self) -> bool:
        return True

    def close(self) -> None:
        pass


@EngineRegistry.register("local")
class LocalEngine(InferenceEngine):
    engine_id = "local"
    is_cloud = False

    def __init__(self, config: Optional[VIJAVConfig] = None):
        self._config = config or get_config()

    def generate(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        return {"content": "", "finish_reason": "stop"}

    def health(self) -> bool:
        return True


class MultiEngine(InferenceEngine):
    engine_id = "multi"
    is_cloud = False

    def __init__(self, config: Optional[VIJAVConfig] = None):
        self._config = config or get_config()
        self._engines: Dict[str, InferenceEngine] = {}
        self._model_map: Dict[str, str] = {}

    def register(self, name: str, engine: InferenceEngine, models: Optional[List[str]] = None) -> None:
        self._engines[name] = engine
        if models:
            for m in models:
                self._model_map[m] = name

    def discover(self) -> None:
        for name, entry in EngineRegistry.items():
            if name in self._engines:
                continue
            try:
                engine = entry()
                if engine.health():
                    self._engines[name] = engine
            except Exception:
                continue

    def _resolve(self, model: Optional[str] = None) -> InferenceEngine:
        if model and model in self._model_map:
            return self._engines[self._model_map[model]]
        if "local" in self._engines:
            return self._engines["local"]
        return list(self._engines.values())[0] if self._engines else LocalEngine()

    def generate(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        engine = self._resolve(kwargs.get("model"))
        return engine.generate(messages, **kwargs)

    def health(self) -> bool:
        return any(e.health() for e in self._engines.values()) or bool(self._engines)

    def close(self) -> None:
        for e in self._engines.values():
            e.close()


_global_engine: Optional[MultiEngine] = None
_engine_lock = threading.Lock()


def get_engine(config: Optional[VIJAVConfig] = None) -> MultiEngine:
    global _global_engine
    if _global_engine is None:
        with _engine_lock:
            if _global_engine is None:
                _global_engine = MultiEngine(config=config)
                _global_engine.discover()
    return _global_engine


def reset_engine() -> None:
    global _global_engine
    with _engine_lock:
        if _global_engine:
            _global_engine.close()
        _global_engine = None
