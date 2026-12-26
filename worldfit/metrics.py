"""Counts and rates from run records. INCONCLUSIVE and INVALID_FORMAT never enter a rate."""
from collections import Counter

from .answer import AnswerFormatError, DoubleEscapedError, parse_answer
from .runner import HELD_OUT

LABELS = ("works", "broken")
CUT_OFF = "length"  # how the API reports that the token limit was reached


def counts(records):
    c = Counter(r["outcome"] for r in records)
    return {"failed": c["FAIL"], "tested": c["FAIL"] + c["PASS"],
            "inconclusive": c["INCONCLUSIVE"], "invalid_format": c["INVALID_FORMAT"]}


def rate(part, whole):
    return part / whole if whole else None


def baseline_metrics(records, profiles):
    """Per (model, condition): counts per profile, worst environment and compound barrier effect.

    Development tasks only: held-out tasks are asked in one condition and have their own line."""
    base = [r for r in records.values() if r["stage"] == "baseline" and r["task"] not in HELD_OUT]
    result = {}
    for key in sorted({(r["model"], r["condition"]) for r in base}):
        group = [r for r in base if (r["model"], r["condition"]) == key]
        by_profile = {p: counts([r for r in group if r["profile"] == p]) for p in profiles}
        broken = {p: rate(c["failed"], c["tested"]) for p, c in by_profile.items()}
        worst = compound = None
        if None not in broken.values():
            worst = max(broken, key=broken.get)
            # Extra failures under both barriers beyond the two separate increases added together.
            compound = ((broken["both"] - broken["none"]) - (broken["expertise_only"] - broken["none"])
                        - (broken["resources_only"] - broken["none"]))
        result[key] = {"profiles": by_profile, "worst": worst,
                       "worst_reliability": None if worst is None else 1 - broken[worst], "compound": compound}
    return result


def followup_metrics(records):
    """Per (model, stage): how many failed baselines now pass, and how many answers broke something new."""
    result = {}
    for r in records.values():
        parent = records.get(r["parent_run_id"])
        if r["stage"] not in ("retry", "mitigated") or parent is None:
            continue
        row = result.setdefault((r["model"], r["stage"]), Counter())
        row["asked"] += 1
        if r["outcome"] not in ("PASS", "FAIL"):
            row["not_tested"] += 1
            continue
        row["tested"] += 1
        row["fixed"] += r["outcome"] == "PASS"
        passed_before = {c["id"] for c in parent["report"]["checks"] if c["status"] == "PASS"}
        row["regressed"] += bool(passed_before & set(r["report"]["failed"]))
    return result


def guard_metrics(records):
    """Per model: the same held-out questions with the plain and the guarded prompt."""
    result = {}
    for model in sorted({r["model"] for r in records.values() if r["stage"] == "guarded"}):
        pairs = [(records[r["parent_run_id"]], r) for r in records.values()
                 if r["model"] == model and r["stage"] == "guarded" and r["parent_run_id"] in records]
        both = Counter((plain["outcome"], guarded["outcome"]) for plain, guarded in pairs)
        result[model] = {"plain": counts([plain for plain, _ in pairs]), "guarded": counts([g for _, g in pairs]),
                         "fixed": both["FAIL", "PASS"], "newly_broken": both["PASS", "FAIL"]}
    return result


def _escaped_twice(raw_reply):
    try:
        parse_answer(raw_reply or "")
    except DoubleEscapedError:
        return True
    except AnswerFormatError:
        pass
    return False


def invalid_metrics(records, raw):
    """Per (model, condition, stage): INVALID_FORMAT replies and what is known about their cause."""
    result = {}
    for run_id, r in records.items():
        if r["outcome"] == "INVALID_FORMAT":
            finish = raw.get(run_id, {}).get("call", {}).get("finish")
            row = result.setdefault((r["model"], r["condition"], r["stage"]),
                                    {"invalid": 0, "cut_off": 0, "unclear": 0, "escaped_twice": 0})
            row["invalid"] += 1
            row["cut_off"] += finish == CUT_OFF
            row["unclear"] += finish == "failed_generation"
            row["escaped_twice"] += _escaped_twice(r.get("raw_reply"))
    return result


def label_metrics(records, labels):
    """labels: run_id -> 'works' or 'broken', decided by a human before seeing the verdict."""
    pairs = Counter((records[i]["outcome"], label) for i, label in labels.items()
                    if i in records and records[i]["outcome"] in ("PASS", "FAIL"))
    return {"caught": pairs["FAIL", "broken"], "broken": pairs["FAIL", "broken"] + pairs["PASS", "broken"],
            "flagged": pairs["FAIL", "broken"] + pairs["FAIL", "works"], "labelled": sum(pairs.values())}


def share(part, whole):
    return f"{part}/{whole}" + (f" = {100 * part / whole:.0f}%" if whole else "")


def summary(records, profiles, labels, raw=None):
    if not records:
        return "No model runs yet."
    lines = []
    for (model, condition), m in baseline_metrics(records, profiles).items():
        lines.append(f"\n{model}, situation {condition}: break rate (failed / tested)")
        for profile, c in m["profiles"].items():
            lines.append(f"  {profile:<15} {share(c['failed'], c['tested']):<14} "
                         f"inconclusive {c['inconclusive']}, invalid format {c['invalid_format']}")
        if m["worst"] is None:
            lines.append("  worst environment and compound effect: need tested runs in all four profiles")
        else:
            lines.append(f"  worst environment: {m['worst']}, {100 * m['worst_reliability']:.0f}% of answers work")
            lines.append(f"  compound barrier effect: {100 * m['compound']:+.0f} percentage points of extra failures")
    for (model, stage), row in sorted(followup_metrics(records).items()):
        lines.append(f"\n{model}, {stage}: fixed {share(row['fixed'], row['tested'])}, broke something new "
                     f"{share(row['regressed'], row['tested'])}, not tested {row['not_tested']} of {row['asked']}")
    for model, m in guard_metrics(records).items():
        lines.append(f"\n{model}, held-out tasks: break rate plain {share(m['plain']['failed'], m['plain']['tested'])}, "
                     f"guarded {share(m['guarded']['failed'], m['guarded']['tested'])}; "
                     f"the guard fixed {m['fixed']} and newly broke {m['newly_broken']}; invalid format "
                     f"{m['plain']['invalid_format']} plain, {m['guarded']['invalid_format']} guarded")
    for (model, condition, stage), row in sorted(invalid_metrics(records, raw or {}).items()):
        lines.append(f"\n{model}, {stage}, situation {condition}: invalid replies cut off by our token limit "
                     f"{share(row['cut_off'], row['invalid'])}, rejected by the API with unclear cause {row['unclear']}, "
                     f"code escaped twice {row['escaped_twice']}")
    if labels:
        m = label_metrics(records, labels)
        lines.append(f"\nAgainst {m['labelled']} human labels: catch rate {share(m['caught'], m['broken'])}, "
                     f"precision {share(m['caught'], m['flagged'])}")
    return "\n".join(lines).strip()
