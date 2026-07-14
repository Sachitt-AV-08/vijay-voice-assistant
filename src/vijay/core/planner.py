"""Task planner — decomposes compound commands into ordered task lists."""

import re
from typing import Dict, List, Optional, Tuple

from vijay.config import VIJAVConfig, get_config
from vijay.core.capabilities import get_executor


class Task:
    def __init__(self, capability: str, command: str, args: Optional[dict] = None,
                 depends_on: Optional[List[int]] = None):
        self.capability = capability
        self.command = command
        self.args = args or {}
        self.depends_on = depends_on or []

    def __repr__(self):
        return f"Task({self.capability}, '{self.command[:30]}')"


def plan(text: str, context: Optional[dict] = None, config: Optional[VIJAVConfig] = None) -> List[Task]:
    tasks: List[Task] = []
    for sep in [" and ", " then ", ", then ", " after that "]:
        if sep in text:
            parts = [p.strip() for p in text.split(sep, 1)]
            tasks.append(Task("__raw__", parts[0]))
            tasks.append(Task("__raw__", parts[1], depends_on=[0]))
            return tasks
    tasks.append(Task("__raw__", text))
    return tasks


def execute_plan(tasks: List[Task], context: Optional[dict] = None,
                 config: Optional[VIJAVConfig] = None) -> List[Tuple[Task, str]]:
    results = []
    done: Dict[int, str] = {}
    for i, task in enumerate(tasks):
        for dep_idx in task.depends_on:
            if dep_idx not in done:
                results.append((task, f"task {dep_idx} not completed yet"))
                continue
        if task.capability == "__raw__":
            from vijay.core.router import route
            resp = route(task.command, config=config)
        else:
            try:
                executor = get_executor(config)
                result = executor.execute(task.capability, text=task.command)
                resp = result.output if result.success else result.error or ""
            except Exception as e:
                resp = f"error: {e}"
        if resp:
            done[i] = resp
        results.append((task, resp or ""))
    return results
