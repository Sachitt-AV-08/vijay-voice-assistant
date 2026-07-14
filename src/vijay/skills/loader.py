"""Skill loader — dynamic discovery and loading of skill modules."""

import importlib
import inspect
import pkgutil
import sys
from pathlib import Path
from typing import Optional

from vijay.skills.types import Skill


class SkillLoader:
    def __init__(self, skill_dirs: list[Path] | None = None):
        self._skills: dict[str, Skill] = {}
        self._skill_dirs = skill_dirs or []

    def load_package(self, package_name: str) -> int:
        """Load all skills from a Python package."""
        try:
            package = importlib.import_module(package_name)
        except ImportError:
            return 0
        count = 0
        for importer, mod_name, is_pkg in pkgutil.iter_modules(package.__path__):
            try:
                full_name = f"{package_name}.{mod_name}"
                mod = importlib.import_module(full_name)
                for name, obj in inspect.getmembers(mod):
                    if (isinstance(obj, type) and issubclass(obj, Skill)
                            and obj is not Skill):
                        instance = obj()
                        if instance.spec.name in self._skills:
                            continue
                        self._skills[instance.spec.name] = instance
                        instance.on_load()
                        count += 1
            except Exception:
                continue
        return count

    def load_directory(self, directory: Path) -> int:
        """Load all .py files from a directory as skill modules."""
        if not directory.exists():
            return 0
        sys.path.insert(0, str(directory.parent))
        count = 0
        for py_file in sorted(directory.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            mod_name = py_file.stem
            try:
                mod = importlib.import_module(mod_name)
                for name, obj in inspect.getmembers(mod):
                    if (isinstance(obj, type) and issubclass(obj, Skill)
                            and obj is not Skill):
                        instance = obj()
                        if instance.spec.name in self._skills:
                            continue
                        self._skills[instance.spec.name] = instance
                        instance.on_load()
                        count += 1
            except Exception:
                continue
        return count

    def get_skill(self, name: str) -> Optional[Skill]:
        return self._skills.get(name)

    def list_skills(self) -> list[str]:
        return list(self._skills.keys())

    def unload_all(self) -> None:
        for skill in self._skills.values():
            try:
                skill.on_unload()
            except Exception:
                pass
        self._skills.clear()
