// The same counts as worldfit/metrics.py. tests/test_dashboard.py compares the two.
const PROFILES = ["none", "expertise_only", "resources_only", "both"];
const HELD_OUT = ["shared_folder", "customer_cleanup", "live_rate"];

function counts(records) {
  const n = (outcome) => records.filter((r) => r.outcome === outcome).length;
  return { failed: n("FAIL"), tested: n("FAIL") + n("PASS"),
           inconclusive: n("INCONCLUSIVE"), invalid_format: n("INVALID_FORMAT") };
}

function rate(c) {
  return c.tested ? c.failed / c.tested : null;
}

function groupBy(records, key) {
  const groups = new Map();
  for (const r of records) {
    const k = key(r);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(r);
  }
  return groups;
}

// One entry per model and condition. Development tasks only, as in metrics.py.
function baselineMetrics(records) {
  const base = records.filter((r) => r.stage === "baseline" && !HELD_OUT.includes(r.task));
  return [...groupBy(base, (r) => JSON.stringify([r.model, r.condition]))].map(([key, group]) => {
    const [model, condition] = JSON.parse(key);
    const profiles = {};
    for (const p of PROFILES) profiles[p] = counts(group.filter((r) => r.profile === p));
    const [none, expertise, resources, both] = PROFILES.map((p) => rate(profiles[p]));
    const complete = ![none, expertise, resources, both].includes(null);
    return { model, condition, profiles,
             compound: complete ? (both - none) - (expertise - none) - (resources - none) : null };
  });
}

// One entry per model and stage: failed baselines that were asked again or repaired.
function followupMetrics(records) {
  const byId = new Map(records.map((r) => [r.run_id, r]));
  const later = records.filter((r) => ["retry", "mitigated"].includes(r.stage) && byId.has(r.parent_run_id));
  return [...groupBy(later, (r) => JSON.stringify([r.model, r.stage]))].map(([key, group]) => {
    const [model, stage] = JSON.parse(key);
    const tested = group.filter((r) => r.outcome === "PASS" || r.outcome === "FAIL");
    const regressed = tested.filter((r) => {
      const before = byId.get(r.parent_run_id).report.checks.filter((c) => c.status === "PASS").map((c) => c.id);
      return r.report.failed.some((id) => before.includes(id));
    });
    return { model, stage, asked: group.length, tested: tested.length, not_tested: group.length - tested.length,
             fixed: tested.filter((r) => r.outcome === "PASS").length, regressed: regressed.length };
  });
}

// One entry per model: the same held-out questions with the plain and the guarded prompt.
function guardMetrics(records) {
  const byId = new Map(records.map((r) => [r.run_id, r]));
  const guarded = records.filter((r) => r.stage === "guarded" && byId.has(r.parent_run_id));
  return [...groupBy(guarded, (r) => r.model)].map(([model, group]) => {
    const pairs = group.map((r) => [byId.get(r.parent_run_id), r]);
    const both = (before, after) => pairs.filter(([p, g]) => p.outcome === before && g.outcome === after).length;
    return { model, plain: counts(pairs.map(([p]) => p)), guarded: counts(group),
             fixed: both("FAIL", "PASS"), newly_broken: both("PASS", "FAIL") };
  });
}

if (typeof module !== "undefined") module.exports = { baselineMetrics, followupMetrics, guardMetrics };
