"""Skill executor — route commands to skills."""

from typing import Optional

from vijay.skills.types import Skill
from vijay.skills.loader import SkillLoader


class SkillExecutor:
    def __init__(self, loader: Optional[SkillLoader] = None):
        self._loader = loader or SkillLoader()
        self._skill_map: dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        self._skill_map[skill.spec.name] = skill

    def execute(self, skill_name: str, command: str, **params) -> str:
        skill = self._skill_map.get(skill_name) or self._loader.get_skill(skill_name)
        if not skill:
            return f"Skill '{skill_name}' not found"
        try:
            return skill.execute(command, **params)
        except Exception as e:
            return f"Skill error: {e}"

    def find_skill_for_command(self, command: str) -> Optional[str]:
        command_lower = command.lower()
        for name, skill in self._skill_map.items():
            for cmd in skill.get_commands():
                if cmd.get("trigger", "").lower() in command_lower:
                    return name
        return None

    def list_available(self) -> list[str]:
        names = set(self._skill_map.keys())
        names.update(self._loader.list_skills())
        return sorted(names)
