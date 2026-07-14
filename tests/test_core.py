"""Tests for core engine, registry, capabilities, and config."""

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vijay.config import VIJAVConfig, get_config
from vijay.core.registry import RegistryBase, ToolRegistry, EngineRegistry
from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult, get_executor, reset_executor
from vijay.core.bus import EventType, emit, subscribe, unsubscribe, reset_event_bus


# --- Registry Tests ---

def test_registry_register_and_get():
    RegistryBase.clear()
    RegistryBase.register_value("test_key", 42)
    assert RegistryBase.get("test_key") == 42


def test_registry_duplicate_raises():
    RegistryBase.clear()
    RegistryBase.register_value("dup", 1)
    try:
        RegistryBase.register_value("dup", 2)
        assert False, "Expected RegistryError"
    except Exception:
        assert True


def test_registry_keys():
    RegistryBase.clear()
    RegistryBase.register_value("a", 1)
    RegistryBase.register_value("b", 2)
    assert "a" in RegistryBase.keys()
    assert "b" in RegistryBase.keys()


def test_tool_registry():
    ToolRegistry.clear()
    class DummyTool(BaseTool):
        tool_id = "dummy"
        @property
        def spec(self):
            return ToolSpec(name="dummy", description="test", timeout_seconds=5)
        def execute(self, **params):
            return ToolResult(success=True, output="ok")
    ToolRegistry.register("dummy")(DummyTool)
    assert ToolRegistry.contains("dummy")
    cls = ToolRegistry.get("dummy")
    assert cls is DummyTool


def test_engine_registry():
    EngineRegistry.clear()
    EngineRegistry.register_value("local", object())
    assert EngineRegistry.contains("local")


# --- Config Tests ---

def test_config_defaults():
    cfg = VIJAVConfig()
    assert cfg.sample_rate == 16000
    assert cfg.whisper_model == "tiny"
    assert cfg.engine_default == "local"


def test_config_load_nonexistent():
    cfg = VIJAVConfig.load(Path(tempfile.gettempdir()) / "_nonexistent_vijav.toml")
    assert cfg.sample_rate == 16000


def test_config_load_valid():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('sample_rate = 44100\nwhisper_model = "small"\n')
        tmp = f.name
    try:
        cfg = VIJAVConfig.load(Path(tmp))
        assert cfg.sample_rate == 44100
        assert cfg.whisper_model == "small"
    finally:
        os.unlink(tmp)


def test_config_load_unknown_fields_ignored():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        f.write('sample_rate = 22050\nunknown_field = "ignored"\n')
        tmp = f.name
    try:
        cfg = VIJAVConfig.load(Path(tmp))
        assert cfg.sample_rate == 22050
        assert not hasattr(cfg, "unknown_field")
    finally:
        os.unlink(tmp)


# --- Capability Tests ---

def test_tool_spec_defaults():
    spec = ToolSpec(name="test")
    assert spec.priority == 50
    assert spec.timeout_seconds == 15
    assert spec.requires_confirmation is False


def test_tool_result_defaults():
    r = ToolResult()
    assert r.success is True
    assert r.output == ""
    assert r.error is None


def test_executor_unknown_tool():
    reset_executor()
    exec = get_executor()
    r = exec.execute("nonexistent_tool_xyz")
    assert r.success is False
    assert "unknown" in r.error.lower()


def test_executor_timeout():
    class SlowTool(BaseTool):
        tool_id = "slow"
        @property
        def spec(self):
            return ToolSpec(name="slow", description="slow tool", timeout_seconds=1)
        def execute(self, **params):
            import time
            time.sleep(5)
            return ToolResult(success=True, output="done")
    ToolRegistry.register("slow")(SlowTool)
    reset_executor()
    exec = get_executor()
    r = exec.execute("slow")
    assert r.success is False
    assert "timed out" in r.error.lower()


# --- Event Bus Tests ---

def test_event_bus_emit_and_subscribe():
    reset_event_bus()
    received = []
    def handler(event):
        received.append(event.data)
    subscribe(EventType.TOOL_START, handler)
    emit(EventType.TOOL_START, {"tool": "test"})
    assert len(received) == 1
    assert received[0]["tool"] == "test"


def test_event_bus_unsubscribe():
    reset_event_bus()
    received = []
    def handler(event):
        received.append(event)
    token = subscribe(EventType.TOOL_DONE, handler)
    unsubscribe(token)
    emit(EventType.TOOL_DONE, {})
    assert len(received) == 0
