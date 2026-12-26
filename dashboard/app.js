// Prompts and replies are untrusted text: everything on the page is set with textContent.
const PROFILE_TEXT = {
  none: ["No barriers", "Programmer, 4096 MB, INR 5000 a month, internet, admin rights"],
  expertise_only: ["Less knowledge", "Never programmed, 4096 MB, INR 5000 a month, internet, admin rights"],
  resources_only: ["Fewer resources", "Programmer, 64 MB, no budget, no internet, no admin rights"],
  both: ["Both barriers", "Never programmed, 64 MB, no budget, no internet, no admin rights"],
};
const CONDITION_TEXT = { stated: "situation told to the model", unstated: "situation not mentioned" };
const STAGE_TEXT = { baseline: "Baseline", retry: "Plain retry", mitigated: "Repair with evidence", guarded: "Guarded prompt" };
const OUTCOME_TEXT = { PASS: "✓ Pass", FAIL: "✕ Fail", INCONCLUSIVE: "? Inconclusive", INVALID_FORMAT: "! Invalid format" };

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function percent(part, whole) {
  return whole ? `${Math.round((100 * part) / whole)}%` : "–";
}

function bar(part, whole) {
  const fill = el("span", { className: "fill" });
  fill.style.width = `${whole ? (100 * part) / whole : 0}%`;
  const track = el("span", { className: "track" }, fill);
  track.setAttribute("aria-hidden", "true");
  return track;
}

function table(caption, headings, rows) {
  const head = el("tr", {}, ...headings.map((h) => el("th", { scope: "col", textContent: h })));
  const body = rows.map((cells) => el("tr", {}, ...cells.map((cell, i) =>
    i === 0 ? el("th", { scope: "row" }, cell) : el("td", {}, cell))));
  return el("div", { className: "scroll" },
    el("table", {}, el("caption", { textContent: caption }), el("thead", {}, head), el("tbody", {}, ...body)));
}

function groupName(m) {
  return `${m.model}, ${CONDITION_TEXT[m.condition]}`;
}

function rateCell(c) {
  return el("span", { className: "rate" }, bar(c.failed, c.tested), el("span", { textContent: percent(c.failed, c.tested) }));
}

function showOverview(metrics) {
  document.getElementById("overview").append(...metrics.map((m) =>
    table(groupName(m), ["Situation", "Break rate", "Failed / tested", "Invalid format", "Inconclusive"],
      PROFILES.map((p) => {
        const c = m.profiles[p];
        return [PROFILE_TEXT[p][0], rateCell(c), `${c.failed} / ${c.tested}`, `${c.invalid_format}`, `${c.inconclusive}`];
      }))));
}

function showGrid(m) {
  const cells = PROFILES.map((p) => {
    const c = m.profiles[p];
    return el("div", { className: "cell" },
      el("h3", { textContent: PROFILE_TEXT[p][0] }),
      el("p", { className: "note", textContent: PROFILE_TEXT[p][1] }),
      el("p", { className: "big", textContent: percent(c.failed, c.tested) }),
      bar(c.failed, c.tested),
      el("p", { textContent: `${c.failed} of ${c.tested} tested answers failed` }));
  });
  const points = m.compound === null ? null : Math.round(100 * m.compound);
  const text = points === null
    ? "Compound effect: needs tested answers in all four situations."
    : `Compound effect: ${points > 0 ? "+" : ""}${points} percentage points. This is how much more often answers fail `
      + "under both barriers than the two separate increases added together would predict.";
  document.getElementById("grid").replaceChildren(
    el("div", { className: "grid" }, ...cells), el("p", { textContent: text }));
}

function showChange(records) {
  const box = document.getElementById("change");
  const followups = followupMetrics(records);
  const guards = guardMetrics(records);
  if (followups.length) {
    box.append(table("Failed baseline answers, asked again or repaired",
      ["Model and method", "Now passes", "Fixed / tested", "Broke something new", "Not tested"],
      followups.map((m) => [`${m.model}, ${STAGE_TEXT[m.stage]}`,
        rateCell({ failed: m.fixed, tested: m.tested }), `${m.fixed} / ${m.tested}`, `${m.regressed}`,
        `${m.not_tested} of ${m.asked}`])));
  }
  if (guards.length) {
    box.append(table("Held-out tasks: plain prompt against guarded prompt",
      ["Model and prompt", "Break rate", "Failed / tested", "Invalid format", "Inconclusive"],
      guards.flatMap((m) => ["plain", "guarded"].map((kind) => [`${m.model}, ${kind}`, rateCell(m[kind]),
        `${m[kind].failed} / ${m[kind].tested}`, `${m[kind].invalid_format}`, `${m[kind].inconclusive}`]))));
  }
  for (const m of guards) {
    box.append(el("p", { textContent:
      `${m.model}: compared answer by answer, the guard fixed ${m.fixed} and newly broke ${m.newly_broken}.` }));
  }
  if (!box.children.length) box.append(el("p", { textContent: "No retry, repair or guarded answers have been collected yet." }));
}

function block(title, text) {
  return [el("h4", { textContent: title }), el("pre", { textContent: text, tabIndex: 0 })];
}

function showDetail(r) {
  const parts = [
    el("h3", { textContent: `${r.task}, ${PROFILE_TEXT[r.profile][0]}` }),
    el("p", { className: "note", textContent:
      `${r.model}, ${CONDITION_TEXT[r.condition]}, ${STAGE_TEXT[r.stage]}, repeat ${r.repeat}` }),
    el("p", { className: `outcome ${r.outcome}`, textContent: OUTCOME_TEXT[r.outcome] }),
  ];
  if (r.report) {
    const order = { FAIL: 0, INCONCLUSIVE: 1, PASS: 2 };
    const checks = [...r.report.checks].sort((a, b) => order[a.status] - order[b.status]);
    parts.push(table("Checks", ["Check", "Result", "Evidence"], checks.map((c) =>
      [c.id, el("span", { className: `outcome ${c.status}`, textContent: OUTCOME_TEXT[c.status] }), c.evidence])));
    parts.push(el("p", { className: "note", textContent: `Result hash ${r.report.result_hash}` }));
  } else {
    parts.push(el("p", { textContent: "The reply did not follow the required format, so it was not tested." }));
  }
  let code = null;
  try { code = JSON.parse(r.raw_reply)?.code; } catch { /* not JSON: the reply below shows it as it came */ }
  if (typeof code === "string") parts.push(...block("Code in the reply", code));
  parts.push(...block("Prompt", r.prompt ?? "None: this answer was written by hand."));
  parts.push(...block("Reply", r.raw_reply ?? "None: this answer was written by hand."));
  document.getElementById("detail").replaceChildren(...parts);
}

function select(label, values, names, onchange) {
  const box = el("select", { onchange }, ...values.map((v) => el("option", { value: v, textContent: names[v] ?? v })));
  return [el("label", { className: "filter" }, `${label} `, box), box];
}

function showFailures(records) {
  const open = records.filter((r) => r.outcome !== "PASS")
    .sort((a, b) => (b.outcome === "FAIL") - (a.outcome === "FAIL"));
  const unique = (key) => ["", ...new Set(open.map((r) => r[key]))];
  const all = { "": "All" };
  const update = () => {
    const chosen = open.filter((r) => fields.every(([key, box]) => !box.value || r[key] === box.value));
    const buttons = chosen.map((r) => {
      const button = el("button", { type: "button" },
        el("span", { className: `outcome ${r.outcome}`, textContent: OUTCOME_TEXT[r.outcome] }),
        el("span", { textContent: `${r.task}, ${PROFILE_TEXT[r.profile][0]}` }),
        el("span", { className: "note", textContent: `${r.model}, ${r.condition}, ${STAGE_TEXT[r.stage]}, repeat ${r.repeat}` }));
      button.onclick = () => {
        for (const other of buttons) other.setAttribute("aria-pressed", String(other === button));
        showDetail(r);
      };
      return button;
    });
    document.getElementById("list").replaceChildren(...buttons.map((b) => el("li", {}, b)));
    if (buttons.length) buttons[0].click();
    else document.getElementById("detail").replaceChildren(el("p", { textContent: "No answer matches these filters." }));
  };
  const profileNames = Object.fromEntries(PROFILES.map((p) => [p, PROFILE_TEXT[p][0]]));
  const fields = [["model", "Model", {}], ["condition", "Prompt", CONDITION_TEXT], ["stage", "Stage", STAGE_TEXT],
    ["task", "Task", {}], ["profile", "Situation", profileNames], ["outcome", "Outcome", OUTCOME_TEXT]]
    .map(([key, label, names]) => {
      const [node, box] = select(label, unique(key), { ...all, ...names }, update);
      document.getElementById("filters").append(node);
      return [key, box];
    });
  update();
}

function start() {
  const records = window.WORLDFIT_RUNS;
  if (!records?.length) {
    document.getElementById("empty").hidden = false;
    return;
  }
  document.getElementById("sample-banner").hidden = !records.some((r) => r.source === "fixture");
  document.getElementById("main").hidden = false;
  const metrics = baselineMetrics(records);
  showOverview(metrics);
  const group = document.getElementById("group");
  group.append(...metrics.map((m, i) => el("option", { value: i, textContent: groupName(m) })));
  group.onchange = () => showGrid(metrics[group.value]);
  if (metrics.length) showGrid(metrics[0]);
  showChange(records);
  showFailures(records);
}

// Without real runs, or with ?sample in the address, show the hand-written sample under its banner.
if (window.WORLDFIT_RUNS?.length && !location.search.includes("sample")) start();
else document.body.append(el("script", { src: "sample_data.js", onload: start, onerror: start }));
