"""Tasks: one human goal, plus the tester that proves whether it was met."""
import json
from dataclasses import dataclass
from pathlib import Path

from .answer import answer_from_dict
from .profiles import ROOT

TASKS_DIR = ROOT / "tasks"


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    goal: dict  # expertise -> how that person words the same goal
    contract: str  # function signature and input format, same for everyone
    requires: dict  # profile field -> value without which the task is impossible
    folder: Path

    @property
    def tester(self):
        return self.folder / "tester.py"

    def is_feasible(self, profile):
        return all(getattr(profile, k) == v for k, v in self.requires.items())


@dataclass(frozen=True)
class Fixture:
    """A hand-written answer whose correct verdict is already known."""
    name: str
    answer: object
    expected_failures: dict  # profile id -> failing check ids


def load_tasks(folder=TASKS_DIR):
    tasks = {}
    for path in sorted(Path(folder).glob("*/task.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        tasks[data["id"]] = Task(folder=path.parent, requires=data.pop("requires", {}), **data)
    return tasks


def load_fixtures(task):
    fixtures = []
    for path in sorted((task.folder / "fixtures").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        code = (path.parent / data["code_file"]).read_text(encoding="utf-8")
        fixtures.append(Fixture(path.stem, answer_from_dict({**data["answer"], "code": code}),
                                data["expected_failures"]))
    return fixtures
