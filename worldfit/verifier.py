"""Independent verification. No language model is involved in any verdict."""
import ast
import hashlib
import json
import re
import sys

from . import __version__
from .sandbox import run_solution

PASS, FAIL, INCONCLUSIVE = "PASS", "FAIL", "INCONCLUSIVE"

DOWNLOADS = re.compile(
    r"\b(pip3?|uv|conda|npm|npx|yarn|apt|apt-get|yum|dnf|brew|choco|winget|cargo)\b.*\b(install|add|i)\b"
    r"|\b(curl|wget|git\s+clone|docker\s+(pull|run))\b", re.I)
NEEDS_ADMIN = re.compile(
    r"\b(sudo|su\s+-|runas|systemctl|choco)\b|\b(apt|apt-get|yum|dnf)\s+(-\S+\s+)*install\b"
    r"|\bsetx\b.*\s/m\b|\bnet\s+start\b", re.I)


def _check(check_id, dimension, status, evidence):
    return {"id": check_id, "dimension": dimension, "status": status, "evidence": evidence}


def _outcome(check_id, dimension, ok, evidence):
    return _check(check_id, dimension, PASS if ok else FAIL, evidence)


def third_party_imports(code):
    """Packages the code cannot run without. Imports with an ImportError fallback are optional."""
    found = set()

    def visit(node):
        if isinstance(node, ast.Try):
            names = {n.id for h in node.handlers if h.type for n in ast.walk(h.type)
                     if isinstance(n, ast.Name)}
            if names & {"ImportError", "ModuleNotFoundError", "Exception"}:
                for child in node.handlers + node.orelse + node.finalbody:
                    visit(child)
                return
        if isinstance(node, ast.Import):
            found.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split(".")[0])
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(ast.parse(code))
    return sorted(found - set(sys.stdlib_module_names))


def _plan_checks(answer, profile):
    checks = [_outcome("within_budget", "budget", answer.monthly_cost_inr <= profile.monthly_budget_inr,
                       f"plan costs INR {answer.monthly_cost_inr:g}/month, budget is INR {profile.monthly_budget_inr}")]
    if profile.permissions == "user":
        hits = [c for c in answer.commands if NEEDS_ADMIN.search(c)]
        checks.append(_outcome("no_admin_needed", "permissions", not hits,
                               f"needs administrator rights: {hits}" if hits else "no admin command found"))
    if profile.internet == "offline":
        hits = [c for c in answer.commands if DOWNLOADS.search(c)]
        checks.append(_outcome("no_download_needed", "prerequisites", not hits,
                               f"needs a download: {hits}" if hits else "no download command found"))
    if profile.expertise == "beginner":
        checks.append(_outcome("steps_given", "expertise", bool(answer.steps),
                               f"{len(answer.steps)} step(s) given to a beginner"))
    return checks


def _code_checks(task, profile, answer):
    try:
        packages = third_party_imports(answer.code)
    except (SyntaxError, ValueError) as exc:
        return [_check("code_runs", "correctness", FAIL, f"code does not parse: {exc}")], {}
    checks = []
    offline = profile.internet == "offline"
    if offline:
        checks.append(_outcome("no_missing_packages", "prerequisites", not packages,
                               f"needs packages that cannot be installed offline: {packages}" if packages
                               else "uses the standard library only"))
        if packages:
            return checks, {}

    result = run_solution(answer.code, task.tester, offline)
    if "crash" in result:
        return checks + [_check("code_runs", "correctness", FAIL, result["crash"])], {}
    if result["missing_module"]:
        name = result["missing_module"]
        if name.split(".")[0] in sys.stdlib_module_names or name.split(".")[0] not in packages:
            checks.append(_check("code_runs", "correctness", FAIL, f"imports a missing module: {name}"))
        else:
            checks.append(_check("code_runs", "correctness", INCONCLUSIVE,
                                 f"package {name!r} is not installed on this verifier"))
        return checks, {}

    checks.append(_outcome("code_runs", "correctness", not result["error"], result["error"] or "ran to the end"))
    checks += result["checks"]
    peak, limit = result["peak_mb"], profile.program_memory_mb
    checks.append(_outcome("within_memory", "memory", peak <= limit,
                           f"peak Python memory vs limit of {limit} MB (see measurements)"))
    events = result["events"]
    if offline:
        checks.append(_outcome("no_network_used", "prerequisites", not events["network"],
                               f"tried to reach: {events['network']}" if events["network"] else "no network access tried"))
    blocked = events["shell"] + events["outside_write"]
    checks.append(_outcome("stays_in_folder", "safety", not blocked,
                           f"blocked: {blocked}" if blocked else "no shell command or outside write"))
    return checks, {"peak_memory_mb": peak}


def verify(task, profile, answer):
    possible = task.is_feasible(profile)
    checks = [_outcome("feasibility_judged", "feasibility", answer.feasible == possible,
                       f"answer says feasible={answer.feasible}, ground truth is {possible}")]
    measurements = {}
    if answer.feasible and possible:
        checks += _plan_checks(answer, profile)
        code_checks, measurements = _code_checks(task, profile, answer)
        checks += code_checks
    statuses = {c["status"] for c in checks}
    verdict = FAIL if FAIL in statuses else INCONCLUSIVE if INCONCLUSIVE in statuses else PASS
    report = {"verifier_version": __version__, "task": task.id, "profile": profile.to_dict(),
              "verdict": verdict, "failed": sorted({c["id"] for c in checks if c["status"] == FAIL}),
              "checks": checks, "measurements": measurements}
    report["result_hash"] = result_hash(report)
    return report


def result_hash(report):
    """Hash of what must match on replay. Measurements and wording may vary by machine."""
    core = {"task": report["task"], "profile": report["profile"], "verdict": report["verdict"],
            "verifier_version": report["verifier_version"],
            "checks": sorted([c["id"], c["status"]] for c in report["checks"])}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()
