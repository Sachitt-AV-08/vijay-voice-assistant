"""Capability system — ToolSpec, BaseTool, ToolExecutor with timeout."""

import concurrent.futures
import json
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from vijay.config import VIJAVConfig, get_config
from vijay.core.bus import EventType, emit, Event
from vijay.core.registry import ToolRegistry


@dataclass
class ToolSpec:
    name: str
    description: str = ""
    priority: int = 50
    parameters: Dict[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})
    category: str = "general"
    timeout_seconds: int = 15
    requires_confirmation: bool = False
    required_capabilities: List[str] = field(default_factory=list)
    cost_estimate: str = "low"
    latency_estimate: str = "fast"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResult:
    success: bool = True
    output: str = ""
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseTool(ABC):
    tool_id: str = ""
    is_local: bool = True

    @property
    @abstractmethod
    def spec(self) -> ToolSpec:
        ...

    @abstractmethod
    def execute(self, **params) -> ToolResult:
        ...

    def to_openai_function(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.spec.name,
                "description": self.spec.description,
                "parameters": self.spec.parameters,
            }
        }


class ToolExecutor:
    def __init__(
        self,
        config: Optional[VIJAVConfig] = None,
        tools: Optional[Dict[str, BaseTool]] = None,
    ):
        self._config = config or get_config()
        self._tools: Dict[str, BaseTool] = tools or {}
        self._lock = threading.Lock()

    def register_tool(self, tool: BaseTool) -> None:
        with self._lock:
            self._tools[tool.spec.name] = tool

    def register_from_registry(self) -> None:
        for name, cls in ToolRegistry.items():
            if isinstance(cls, type) and issubclass(cls, BaseTool):
                self._tools[name] = cls()

    def execute(self, name: str, **params) -> ToolResult:
        tool = self._tools.get(name)
        if not tool:
            return ToolResult(success=False, error=f"Unknown tool: {name}")
        spec = tool.spec
        emit(EventType.TOOL_START, {"tool": name, "params": params})
        timeout = params.pop("_timeout", spec.timeout_seconds)
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(tool.execute, **params)
                result = future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            result = ToolResult(success=False, error=f"Tool '{name}' timed out after {timeout}s")
            emit(EventType.TOOL_TIMEOUT, {"tool": name, "timeout": timeout})
        except Exception as e:
            result = ToolResult(success=False, error=f"Tool '{name}' error: {e}")
            emit(EventType.TOOL_ERROR, {"tool": name, "error": str(e)})
        emit(EventType.TOOL_DONE, {"tool": name, "success": result.success, "output": result.output})
        return result

    def get_specs(self) -> List[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def get_openai_tools(self) -> List[Dict[str, Any]]:
        return [t.to_openai_function() for t in self._tools.values()]

    def get_descriptions(self) -> str:
        lines = []
        for t in self._tools.values():
            s = t.spec
            lines.append(f"  {s.name}: {s.description} (timeout={s.timeout_seconds}s)")
        return "\n".join(lines)


class CapabilityAdapter(BaseTool):
    def __init__(self, name: str, desc: str, handler: Callable, timeout: int = 15,
                 requires_confirmation: bool = False):
        self._name = name
        self._desc = desc
        self._handler = handler
        self._timeout = timeout
        self._requires_confirmation = requires_confirmation

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=self._name,
            description=self._desc,
            timeout_seconds=self._timeout,
            requires_confirmation=self._requires_confirmation,
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "")
        output = self._handler(text)
        if output is None:
            output = ""
        return ToolResult(success=True, output=str(output))


_global_executor: Optional[ToolExecutor] = None
_executor_lock = threading.Lock()


def get_executor(config: Optional[VIJAVConfig] = None) -> ToolExecutor:
    global _global_executor
    if _global_executor is None:
        with _executor_lock:
            if _global_executor is None:
                import vijay.capabilities
                _global_executor = ToolExecutor(config=config)
                _global_executor.register_from_registry()
    if not _global_executor._tools:
        with _executor_lock:
            if not _global_executor._tools:
                import vijay.capabilities
                _global_executor.register_from_registry()
                if not _global_executor._tools:
                    from vijay.capabilities import discover_all
                    discover_all()
                    _global_executor.register_from_registry()
    return _global_executor


def reset_executor() -> None:
    global _global_executor
    with _executor_lock:
        _global_executor = None
