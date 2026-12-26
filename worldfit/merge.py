"""The merge gate: a drafted task joins tasks/ only if it proves itself first."""
import shutil

from .profiles import ROOT, load_profiles
from .tasks import TASKS_DIR, load_fixtures, load_tasks
from .verifier import FAIL, PASS, verify

DRAFTS_DIR = ROOT / "drafts"
MIN_BAD_FIXTURES = 3


def compare(task, fixture, profile):
    """Return (matches the known answer?, report)."""
    report = verify(task, profile, fixture.answer)
    expected = sorted(fixture.expected_failures.get(profile.id, []))
    return report["failed"] == expected and report["verdict"] == (FAIL if expected else PASS), report


def layout_problems(task, fixtures, profiles):
    problems = []
    if task.folder.name != task.id:
        problems.append(f"folder is {task.folder.name!r} but the id is {task.id!r}")
    if set(task.goal) != {"expert", "beginner"} or not all(task.goal.values()):
        problems.append("goal needs both an expert and a beginner text")
    for fixture in fixtures:
        unknown = set(fixture.expected_failures) - set(profiles)
        if unknown:
            problems.append(f"{fixture.name}: unknown profile {sorted(unknown)}")
    bad = [f for f in fixtures if f.name != "reference" and any(f.expected_failures.values())]
    if len(bad) < MIN_BAD_FIXTURES:
        problems.append(f"needs at least {MIN_BAD_FIXTURES} bad fixtures, has {len(bad)}")
    reference = next((f for f in fixtures if f.name == "reference"), None)
    if reference is None:
        problems.append("no fixture named 'reference'")
    else:
        for profile in profiles.values():
            if task.is_feasible(profile) and reference.expected_failures.get(profile.id):
                problems.append(f"reference must pass in profile {profile.id!r}")
    return problems


def merge_task(task_id, drafts=DRAFTS_DIR, tasks=TASKS_DIR):
    """Move drafts/<id> to tasks/<id>. Returns a list of problems; empty means merged."""
    if (tasks / task_id).exists():
        return [f"tasks/{task_id} already exists; merged tasks are frozen"]
    drafted = load_tasks(drafts)
    if task_id not in drafted:
        return [f"no task with id {task_id!r} in {drafts.name}/"]
    task, profiles = drafted[task_id], load_profiles()
    fixtures = load_fixtures(task)
    problems = layout_problems(task, fixtures, profiles)
    for fixture in fixtures:
        for profile in profiles.values():
            ok, report = compare(task, fixture, profile)
            if not ok:
                problems.append(f"{fixture.name} in {profile.id}: got {report['verdict']} {report['failed']}, "
                                f"expected {fixture.expected_failures.get(profile.id, [])}")
    if not problems:
        shutil.move(str(task.folder), str(tasks / task_id))
    return problems
