"""Skill type definitions."""

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class SkillSpec:
    name: str
    description: str = ""
    version: str = "1.0.0"
    author: str = ""
    requires: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class Skill:
    """Base class for loadable skills."""
    spec: SkillSpec

    def on_load(self) -> None:
        """Called when skill is loaded."""
        pass

    def on_unload(self) -> None:
        """Called when skill is unloaded."""
        pass

    def execute(self, command: str, **params) -> str:
        """Execute a skill command."""
        raise NotImplementedError

    def get_commands(self) -> list[dict]:
        """Return list of command descriptors."""
        return []
