"""VIJAV configuration — 3-tier resolution: explicit arg > config file > default."""

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


_VIJAV_DIR = Path.home() / ".vijay"
_VIJAV_DIR.mkdir(parents=True, exist_ok=True)
_CONFIG_PATH = _VIJAV_DIR / "vijay.toml"


@dataclass
class VIJAVConfig:
    sample_rate: int = 16000
    vad_threshold: float = 0.3
    silence_duration: float = 0.8
    min_audio_duration: float = 0.3
    min_text_length: int = 2
    whisper_model: str = "tiny"
    whisper_device: str = "cpu"
    edge_tts_voice: str = "en-US-AndrewMultilingualNeural"
    cache_max: int = 200
    loopguard_max_identical_calls: int = 3
    loopguard_max_continuations: int = 2
    loopguard_window_size: int = 6
    tool_default_timeout: int = 15
    tool_browser_timeout: int = 10
    tool_system_timeout: int = 30
    memory_max_facts: int = 500
    memory_queue_size: int = 256
    memory_max_facts_per_turn: int = 10
    engine_default: str = "local"
    engine_cloud_prefixes: tuple = ("gpt-", "claude-", "gemini-")
    boundary_mode: str = "warn"
    max_session_messages: int = 100
    detection_repetition_window: int = 10
    fact_max_length: int = 200

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "VIJAVConfig":
        path = path or _CONFIG_PATH
        if not path.exists():
            return cls()
        try:
            import tomllib
            with open(path, "rb") as f:
                data = tomllib.load(f)
        except Exception as e:
            print(f"[config] parse error in {path}: {e}", file=sys.stderr)
            return cls()
        unknown = [k for k in data if k not in cls.__dataclass_fields__]
        if unknown:
            print(f"[config] unknown fields ignored: {', '.join(unknown)}", file=sys.stderr)
        valid = {}
        for k, v in data.items():
            if k not in cls.__dataclass_fields__:
                continue
            expected = cls.__dataclass_fields__[k].type
            if not isinstance(v, (str, int, float, bool, list, tuple)):
                print(f"[config] field '{k}' has unexpected type {type(v).__name__}, skipping", file=sys.stderr)
                continue
            if expected in (int, float) and not isinstance(v, (int, float)):
                print(f"[config] field '{k}' expected {expected.__name__}, got {type(v).__name__}, skipping", file=sys.stderr)
                continue
            valid[k] = v
        return cls(**valid)

    def save(self, path: Optional[Path] = None) -> None:
        path = path or _CONFIG_PATH
        lines = [f"{k} = {v!r}" for k, v in self.__dataclass_fields__.items()]
        path.write_text("\n".join(lines), encoding="utf-8")


_DEFAULT_CONFIG = VIJAVConfig()


def get_config(overrides: Optional[dict] = None) -> VIJAVConfig:
    cfg = VIJAVConfig.load()
    if overrides:
        for k, v in overrides.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)
    return cfg
