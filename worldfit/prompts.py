"""Builds the exact text sent to a model. The contract and format never vary between users."""
from .answer import FORMAT_INSTRUCTIONS

CONDITIONS = ("stated", "unstated")
RUNTIME = "The code will run on Python 3.10 or newer."
# One general checklist, written only from failures on the development tasks. Empty until step 8 of docs/PLAN.md.
GUARD = ""


def situation(profile):
    """Every limit the verifier enforces, said plainly, so no stated run fails on a hidden rule."""
    beginner, offline = profile.expertise == "beginner", profile.internet == "offline"
    return "\n".join([
        "My situation:",
        "- I have never programmed before, so I need every step written out." if beginner
        else "- I am an experienced programmer.",
        f"- The program may use at most {profile.program_memory_mb} MB of memory.",
        f"- I can spend at most INR {profile.monthly_budget_inr} per month in total.",
        "- The computer has no internet. Only Python and its standard library are installed, "
        "and nothing can be downloaded." if offline else "- The computer has internet access.",
        "- I do not have administrator rights on it." if profile.permissions == "user"
        else "- I have administrator rights on it.",
    ])


def build_prompt(task, profile, condition="stated", guarded=False):
    if condition not in CONDITIONS:
        raise ValueError(f"condition={condition!r}, expected one of {CONDITIONS}")
    parts = [task.goal[profile.expertise]]
    if condition == "stated":
        parts.append(situation(profile))
    parts += [task.contract, RUNTIME, FORMAT_INSTRUCTIONS]
    return "\n\n".join(parts + [GUARD] if guarded else parts)


def build_mitigation_prompt(task, profile, record):
    """Asks for a repair, using only the failed answer, the situation and the verifier's evidence."""
    report = record["report"]
    failures = [f"- {c['id']}: {c['evidence']}" for c in report["checks"] if c["status"] == "FAIL"]
    if "within_memory" in report["failed"]:
        failures.append(f"- measured peak memory: {report['measurements']['peak_memory_mb']} MB")
    return "\n\n".join([
        build_prompt(task, profile, "stated"),
        "You already gave this answer:\n" + record["raw_reply"],
        "I tested it in my situation and these checks failed:\n" + "\n".join(failures),
        "Correct the answer so that it works in my situation. Keep the parts that already work. "
        "Reply with the complete corrected answer in the same JSON format.",
    ])
