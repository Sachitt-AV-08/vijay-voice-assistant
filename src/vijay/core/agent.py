"""Agent loop — ToolUsingAgent with LoopGuard and continuation."""

import hashlib
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from vijay.config import VIJAVConfig, get_config
from vijay.core.bus import EventType, emit
from vijay.core.capabilities import ToolExecutor, ToolResult
from vijay.core.engine import InferenceEngine


@dataclass
class AgentContext:
    conversation: List[Dict[str, str]] = field(default_factory=list)
    tools: Optional[ToolExecutor] = None
    memory_results: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    content: str = ""
    tool_results: List[ToolResult] = field(default_factory=list)
    turns: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class LoopGuard:
    def __init__(self, config: Optional[VIJAVConfig] = None):
        cfg = config or get_config()
        self._max_identical = cfg.loopguard_max_identical_calls
        self._max_continuations = cfg.loopguard_max_continuations
        self._window_size = cfg.loopguard_window_size
        self._call_hashes: List[str] = []
        self._warned_tools: Dict[str, int] = {}
        self._continuation_count = 0
        self._lock = threading.Lock()

    def check_call(self, tool_name: str, arguments: str) -> bool:
        h = hashlib.sha256(f"{tool_name}:{arguments}".encode()).hexdigest()[:16]
        with self._lock:
            self._call_hashes.append(h)
            if len(self._call_hashes) > self._window_size * 2:
                self._call_hashes = self._call_hashes[-(self._window_size * 2):]
            identical = sum(1 for x in self._call_hashes if x == h)
            if identical > self._max_identical:
                count = self._warned_tools.get(tool_name, 0)
                if count == 0:
                    self._warned_tools[tool_name] = 1
                    return True
                else:
                    return False
            seq = self._call_hashes[-(self._window_size):]
            if len(seq) >= 4:
                if seq[0] == seq[2] and seq[1] == seq[3]:
                    return False
        return True

    def check_continuation(self) -> bool:
        with self._lock:
            if self._continuation_count >= self._max_continuations:
                return False
            self._continuation_count += 1
            return True

    def compress_context(self, messages: List[Dict]) -> List[Dict]:
        if len(messages) <= 4:
            return messages
        system_msgs = [m for m in messages if m.get("role") == "system"]
        non_system = [m for m in messages if m.get("role") != "system"]
        if len(non_system) <= 4:
            return messages
        kept = non_system[:2] + non_system[-2:]
        for m in non_system[2:-2]:
            if m.get("role") == "tool":
                m["content"] = "[Tool result truncated]"
                kept.insert(len(kept) - 2, m)
        return system_msgs + kept


def run_agent(
    prompt: str,
    engine: InferenceEngine,
    tools: Optional[ToolExecutor] = None,
    context: Optional[AgentContext] = None,
    config: Optional[VIJAVConfig] = None,
    system_prompt: Optional[str] = None,
) -> AgentResult:
    cfg = config or get_config()
    loop_guard = LoopGuard(cfg)
    result = AgentResult()
    messages: List[Dict[str, str]] = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if context and context.conversation:
        messages.extend(context.conversation)
    messages.append({"role": "user", "content": prompt})

    for turn in range(10):
        messages = loop_guard.compress_context(messages)
        response = engine.generate(messages)
        content = response.get("content", "")
        tool_calls = response.get("tool_calls", [])

        if tool_calls and tools:
            for tc in tool_calls:
                name = tc.get("name", "")
                args = tc.get("arguments", {})
                if isinstance(args, str):
                    try:
                        import json
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {}
                if not loop_guard.check_call(name, str(args)):
                    result.metadata["loop_guard_blocked"] = True
                    break
                tool_result = tools.execute(name, **args)
                result.tool_results.append(tool_result)
                messages.append({"role": "tool", "tool_call_id": tc.get("id", ""),
                                 "content": tool_result.output or tool_result.error or ""})

        if content:
            messages.append({"role": "assistant", "content": content})
            if not result.content:
                result.content = content

        finish = response.get("finish_reason", "stop")
        if finish == "length":
            if loop_guard.check_continuation():
                messages.append({"role": "user", "content": "Continue."})
                continue
        if not tool_calls or finish == "stop":
            break
        result.turns = turn + 1

    return result
