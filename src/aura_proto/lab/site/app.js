"use strict";
const $ = (id) => document.getElementById(id);
const { report, token, engines } = JSON.parse($("study").textContent);
const { studies, sources } = report;
const escapeHTML = (t) =>
  String(t).replace(
    /[&<>"']/g,
    (x) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[x],
  );
const e = escapeHTML;
const n = (x) => Math.round(x).toLocaleString("en-US");
const pct = (x, k = 3) => (100 * x).toFixed(k) + "%";
const pp = (x, k = 3) =>
  (Math.abs(x) < 0.5 * 10 ** -k ? 0 : x).toLocaleString("en-US", {
    maximumFractionDigits: k,
    minimumFractionDigits: k,
    signDisplay: "exceptZero",
  });
const human = (x) =>
  ({
    lr: "Logistic regression",
    hgb: "Boosted trees",
    one_hot: "One-hot",
    ordinal: "Ordinal",
    frequency: "Frequency",
    indicator: "Median + flag",
    mean: "Mean",
    median: "Median",
    standard: "Standardize",
    signed_log: "Signed log",
    rank: "Gaussian quantiles",
    encoding: "Encoding",
    imputation: "Imputation",
    transform: "Transformation",
  })[x] || x;
const engineName = {
  granite: "Granite 3.3 2B",
  small: "Qwen3 0.6B",
  large: "Qwen3 4B",
  portable: "Portable ML",
};
const methodName = {
  gain: "Learned router",
  random: "Random · expected",
  confidence: "Low confidence first",
  default: "Simple defaults",
  profile_rule: "Summary rule",
  schema: "Schema only",
  always: "Always inspect",
  task: "Task + classifier only",
  no_confidence: "Router without confidence",
  hindsight: "Hindsight · reference only",
};
const option = (val, text) => '<option value="' + e(val) + '">' + e(text) + "</option>";
const methods = [
  "gain",
  "random",
  "confidence",
  "default",
  "profile_rule",
  "schema",
  "always",
  "task",
  "no_confidence",
  "hindsight",
];
const lines = [
  ["gain", "#007965", ""],
  ["random", "#7457b9", "dash"],
  ["default", "#934726", "dot"],
  ["schema", "#647783", "dash"],
];
const budgets = [0, 0.1, 0.25, 0.5, 1];
let state = {
  tab: "results",
  agent: studies.large ? "large" : studies.small ? "small" : studies.granite ? "granite" : "portable",
  scope: "primary",
  idx: 2,
  page: 0,
  caseId: "",
  active: false,
};
const study = () => studies[state.agent][state.scope],
  point = () => study().curve[state.idx];
const picked = (r) => r.rank.gain <= Math.floor(r.batch_size * point().budget);
const impact = (r) => 100 * (r.ba[r.summary.action] - r.ba[r.schema.action]);
const label = (f) => (f === "primary" ? "Encoding + imputation" : "Including numeric transformations");
const wrap = (k, v) => '<div class="line"><span>' + e(k) + "</span><strong>" + e(v) + "</strong></div>";
const tone = (x) => (x > 1e-8 ? "good" : x < -1e-8 ? "bad" : "");
$("agent").innerHTML = ["large", "small", "granite", "portable"]
  .filter((k) => studies[k])
  .map((k) => option(k, engineName[k]))
  .join("");
$("agent").value = state.agent;
$("export").onclick = () =>
  download(
    rowsCSV(),
    "Information-Sufficiency-" +
      state.agent +
      "-" +
      state.scope +
      "-" +
      Math.round(point().budget * 100) +
      "pct.csv",
    "text/csv",
  );
function download(data, name, type) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 500);
}
function rowsCSV() {
  const data = [
    [
      "agent",
      "scope",
      "budget",
      "openml_id",
      "fold",
      "classifier",
      "column",
      "task",
      "inspected",
      "prior",
      "with_summary",
      "selected",
      "estimated_gain_pp",
      "observed_gain_pp",
      "schema_BA",
      "summary_BA",
    ],
  ];
  for (const r of state.tab === "trace" ? filtered() : study().rows) {
    const a = r.schema.action,
      b = r.summary.action;
    data.push([
      state.agent,
      state.scope,
      point().budget,
      r.source,
      r.fold + 1,
      r.model,
      r.column,
      r.task,
      Number(picked(r)),
      a,
      b,
      picked(r) ? b : a,
      r.estimated_gain_pp,
      impact(r),
      r.ba[a],
      r.ba[b],
    ]);
  }
  return data
    .map((row) =>
      row
        .map((v) => {
          const s = String(v);
          return (
            '"' + (typeof v === "string" && /^[\s]*[=+@-]/.test(s) ? "'" : "") + s.replace(/"/g, '""') + '"'
          );
        })
        .join(","),
    )
    .join("\r\n");
}

function installSufficiency(collection) {
  const div = $("compat-" + collection);
  const d = report.sufficiency?.[collection];
  const placebo = report.partition?.[collection];
  if (!div || !d || !placebo) return;
  const isPilot = collection === "openml";
  const label = isPilot ? "OpenML" : "UCI";
  div.innerHTML = `<article class="panel compat">
    <div class="flex compat-head"><div><div class="eyebrow">Information sufficiency · ${label} · exploratory</div>
     <h2>Can one choice work for columns with identical hints?</h2></div>
     <label>Allowed gap from best<select id="tolerance-${collection}">${d.grid.map((g, i) => option(i, g.tolerance_pp + " percentage points")).join("")}</select></label>
    </div>
    <p>We group fields that the model sees in exactly the same way. For each group we try every shared action and count the fewest choices outside the allowed gap. All ${n(d.rows)} cases use measured test scores. Changing the model selector does not alter this check.</p>
    <div class="compat-body" aria-live="polite"></div>
    <details class="split-detail"><summary>How to read the random grouping check</summary>
    <p>Imagine replacing a summary with an arbitrary code. Keep the groups the same size and shuffle which columns belong to each. We calculate the exact average minimum number of misses for these random assignments. If that average resembles the observed count, simply giving columns different codes could explain the apparent improvement. The procedure uses test outcomes in hindsight. It does not measure the accuracy of a deployable policy.</p></details>
    </article>`;
  const selector = $("tolerance-" + collection);
  selector.value = "2";
  function draw() {
    const i = +selector.value;
    const grid = d.grid[i],
      ctrl = placebo[i],
      schema = grid.schema,
      gap = grid.tolerance_pp;
    const makeRow = (k, title) => {
      const a = grid[k],
        c = ctrl[k];
      return `<tr><td>${title}</td><td>${n(a.cells)}</td><td>${n(a.singletons)}</td><td>${n(a.conflicts)}</td><td>${n(a.misses)} / ${n(a.cases)}</td><td>${c ? c.expected_misses.toFixed(2) : "—"}</td></tr>`;
    };
    const x = d.example;
    const source = isPilot
      ? sources[String(x.source)].name
      : report.external.sources.find((v) => +v.id === +x.source).name;
    const example =
      x.gap_pp > gap + 1e-10
        ? `<details class="split-detail">
       <summary>See an example across all three folds · ${e(source)}</summary>
       <p>Here are the columns that rule out each shared ${e(human(x.task).toLowerCase())} choice for ${e(human(x.model).toLowerCase())}. The numbers are each action’s shortfall in percentage points from that column’s highest score in the same fold.</p>
       <div class="scroll"><table><thead><tr><th>Action</th><th>Column</th><th>Fold 1</th><th>Fold 2</th><th>Fold 3</th></tr></thead><tbody>
        ${Object.keys(x.by_fold_pp[0][0])
          .map((act) => {
            const vs = x.fields.map((_, i) => x.by_fold_pp.map((row) => row[i][act]));
            const mins = vs.map((a) => Math.min(...a));
            const idx = mins.indexOf(Math.max(...mins));
            return (
              "<tr><td>" +
              e(human(act)) +
              "</td><td>" +
              e(x.fields[idx]) +
              "</td>" +
              vs[idx].map((s) => "<td>" + s.toFixed(3) + "</td>").join("") +
              "</tr>"
            );
          })
          .join("")}
       </tbody></table></div></details>`
        : "";
    div.querySelector(".compat-body").innerHTML = `
      <div class="compat-lead"><strong>${schema.misses} of ${schema.cases}</strong>
      <span>minimum misses with initial hints at a ${gap}-point tolerance</span></div>
      <div class="scroll"><table><thead><tr><th>Evidence on all fields</th><th>Groups</th><th>Single fields</th><th>Conflicts</th><th>Minimum misses</th><th>Random grouping</th></tr></thead>
      <tbody>${makeRow("schema", "Initial hints")}${makeRow("flag", "Hints + one flag")}${makeRow("profile", "Hints + full profile")}</tbody></table></div>
      <p>A conflict means no single action meets the tolerance for every field in the group. Across folds, ${grid.persistent} of ${d.aligned_shared} multi-field groups had a persistent conflict. For each possible action, at least one field had to miss the target in all three folds.</p>
      <p>With full profiles, ${grid.profile.singletons} cases sit in groups of one. That can make the hindsight comparison look good even if the extra information has little predictive value. Computing all profiles requires access to every field, beyond the original 25% budget.</p>
      ${example}`;
  }
  selector.onchange = draw;
  draw();
}

function referencePanels(name) {
  const collection = report.references?.[name];
  if (!collection) return "";
  const stats = collection.symmetry[state.agent];
  const num = (z) => pp(z, 4) + " pp";
  const estimate = (s) => num(s.effect_pp);
  const a = collection.whole;
  const label = name === "openml" ? "OpenML" : "UCI";
  const desc = state.agent === "large" ? "Qwen3 4B" : engineName[state.agent];
  const nFlags = stats.flag_best
    ? wrap("Best group average with extra flags", estimate(stats.flag_best))
    : "";
  const interval = a.vs_default.interval_pp.map((x) => pp(x, 4)).join(" to ") + " pp";
  const ba = a.supervised.balanced_accuracy;
  const same = stats.identical;
  const fixed = stats.fixed.effect_pp;
  const equal = stats.equal_cutoff.effect_pp;
  const outcome =
    fixed * equal < 0 && Math.min(Math.abs(fixed), Math.abs(equal)) > 1e-9
      ? "Averaging ties reverses the direction of the measured difference."
      : "The fixed rule resolves ties by a hash of each case ID.";
  return `<div class="grid methodgrid validation-grid ref-pair" data-study="${label}">
 <article class="panel"><div class="eyebrow">Pipeline replay · ${desc} · ${label}</div>
 <h2>How much depends on breaking ties?</h2>
 <p>At a 25% cap, ${stats.tie_batches} of ${collection.batches} batches had more than one way to fill the final slots. Changes below are relative to uniform inspection.</p>
 ${wrap("Fixed router", estimate(stats.fixed))}
 ${wrap("All cutoff ties averaged", estimate(stats.equal_cutoff))}
 ${wrap("Best group average in hindsight", estimate(stats.context_best))}
 ${nFlags}
 ${wrap("Best individual subset in hindsight", estimate(stats.best))}
 <p>${outcome} In ${same} batches every initial request looked the same.</p>
 <details class="split-detail"><summary>How we replayed ${n(stats.subsets)} possible subsets</summary>
 <p>Group columns by the same task, header hint and classifier. For each way of dividing the slots among groups, average all compatible complete pipelines. The largest of these averages uses known test outcomes. It is an optimistic reference for policies that treat identical inputs alike. The best individual subset can distinguish fields even if their inputs match. Neither reference is available at decision time.</p></details>
 </article>
 <article class="panel"><div class="eyebrow">Higher access · ${label} · exploratory</div>
 <h2>What if we try the alternatives?</h2>
 <p>A separate search uses labels from the training portion. Each field gets three candidates and three inner folds. We combine the winners and refit the pipeline before scoring it on the same held-out rows.</p>
 ${wrap("Extra classifier fits for selection", n(collection.inner_fits))}
 ${wrap("Changes from defaults", n(collection.changes) + " of " + n(collection.fields))}
 ${wrap("Simple defaults", pct(a.default.balanced_accuracy, 4))}
 ${wrap("Supervised search", pct(ba, 4))}
 ${wrap("Search vs. defaults", estimate(a.vs_default))}
 <p>The descriptive 95% group interval spans ${interval}. This comparator uses more information and computation than the router. It is independent of your decision model selection.</p>
 <details class="split-detail"><summary>Results by classifier and scope</summary>
 ${wrap("Single column vs. defaults", estimate(collection.single.vs_default))}
 ${wrap("Whole pipeline · logistic regression", estimate(collection.by_model.lr.whole.vs_default))}
 ${wrap("Whole pipeline · boosted trees", estimate(collection.by_model.hgb.whole.vs_default))}
 <p>All differences use percentage points of balanced accuracy. The comparisons reuse known datasets and were added after looking at the original results.</p></details>
 </article></div>`;
}

function exercise() {
  const root = $("exercise");
  if (!root) return;
  const batches = report.exercise?.[state.agent];
  if (!batches?.length || state.scope !== "primary") {
    root.innerHTML = "";
    return;
  }
  const datasets = Array.from(new Map(batches.map((x) => [x.source, x.name]))).sort((a, b) =>
    a[1].localeCompare(b[1]),
  );
  root.innerHTML = `<div class="panel try-panel">
 <div class="flex try-head"><div><div class="eyebrow">Interactive replay · ${engineName[state.agent]}</div><h2>Which columns would you inspect?</h2></div>
 <div class="filters">
 <label>Dataset<select id="try-source">${datasets.map(([id, name]) => option(id, name)).join("")}</select></label>
 <label>Classifier<select id="try-model">${option("lr", human("lr")) + option("hgb", human("hgb"))}</select></label>
 <label>Fold<select id="try-fold">${[0, 1, 2].map((i) => option(i, i + 1)).join("")}</select></label>
 </div></div>
 <p class="muted" id="try-help"></p>
 <div class="try-cards" id="try-options" role="group" aria-label="Fields to inspect"></div>
 <div class="flex try-controls"><div id="try-status" role="status"></div>
 <button class="text" id="try-route">Use the router’s selection</button>
 <button class="outline" id="try-again">Start over</button></div>
 <div id="try-answer" aria-live="polite"></div>
 </div>`;
  if (datasets.some(([i]) => String(i) === "1461")) $("try-source").value = "1461";
  let batch, rows, k, selected;
  function reset() {
    batch = batches.find(
      (b) =>
        String(b.source) === $("try-source").value &&
        b.model === $("try-model").value &&
        String(b.fold) === $("try-fold").value,
    );
    const items = studies[state.agent].primary.rows.filter(
      (r) => String(r.source) === String(batch.source) && r.fold === batch.fold && r.model === batch.model,
    );
    rows = batch.columns.map((c) => items.find((r) => r.column === c));
    k = Math.floor(rows.length / 4);
    selected = new Set();
    const groups = new Set(rows.map((r) => [r.task, r.request.tag].join("|"))).size;
    $("try-help").textContent =
      `Choose ${k} of ${rows.length} fields. ` +
      (groups === 1
        ? "All fields look identical to the router. "
        : `The router can distinguish ${groups} groups. `) +
      "Each card shows the initial hint and suggested action. We reveal the column names and scores after you choose.";
    paint();
  }
  function paint() {
    const done = selected.size === k;
    const buttons = rows
      .map((r, i) => {
        const picked = selected.has(i);
        const title = done ? e(r.column) : "Field " + String.fromCharCode(65 + i);
        const hint = r.request.tag === "unknown" ? "No hint" : r.request.tag + " hint";
        const action = done && picked ? r.summary.action : r.schema.action;
        return `<button type="button" class="try-card" aria-pressed="${picked}" data-pick="${i}" ${done ? "disabled" : ""}>
        <span>${title}<b aria-hidden="true">${picked ? "✓" : ""}</b></span>
        <small>${human(r.task)} · ${e(hint)}</small>
        <strong>${human(action)}</strong>
        ${done ? `<small>${picked ? "Inspected" : "First choice"}${batch.selected.includes(r.column) ? " · Router pick" : ""}</small>` : ""}
      </button>`;
      })
      .join("");
    $("try-options").innerHTML = buttons;
    for (const btn of $("try-options").querySelectorAll("button")) {
      btn.onclick = () => {
        const i = +btn.dataset.pick;
        if (selected.has(i)) selected.delete(i);
        else if (selected.size < k) selected.add(i);
        paint();
        if (selected.size < k)
          $("try-options")
            .querySelector('[data-pick="' + i + '"]')
            .focus({ preventScroll: true });
        else $("try-again").focus({ preventScroll: true });
      };
    }
    $("try-status").textContent = `${selected.size} of ${k} inspection${k === 1 ? "" : "s"} used`;
    $("try-again").disabled = selected.size === 0;
    $("try-answer").innerHTML = "";
    if (!done) return;
    const actual = rows.map((r, i) => (selected.has(i) ? r.summary.action : r.schema.action));
    const result = batch.plans.find(([actions]) => actions.every((a, i) => a === actual[i]));
    if (!result) throw new Error("Missing recorded combination");
    const score = result[1],
      delta = 100 * (score - batch.scores.random);
    const tile = (title, s) => `<div><small>${title}</small><strong>${pct(s, 3)}</strong></div>`;
    const route = Array.from(batch.selected).map(e).join(", ");
    const samePlan =
      result[2] === 1
        ? "Only that selection produced this action plan."
        : `${n(result[2])} selections produced this same action plan.`;
    $("try-answer").innerHTML = `
     <div class="try-metrics">${tile("Your selection", score)}${tile("Learned router", batch.scores.gain)}${tile("Uniform average", batch.scores.random)}${tile("Simple defaults", batch.scores.default)}</div>
     <p><strong class="${tone(delta)}">${pp(delta, 4)} pp versus uniform.</strong> The router picked ${route}. ${samePlan} These are recorded whole-pipeline balanced accuracies for a single held-out fold.
     Random inspection averages all ${n(batch.allocations)} possible selections, including repeated plans.</p>
     <details class="split-detail"><summary>What changed for your selection?</summary>
     ${rows.map((r, i) => (selected.has(i) ? wrap(r.column, human(r.schema.action) + " → " + human(r.summary.action)) : "")).join("")}
     <p>This is a teaching example. Trying several combinations after seeing the outcomes cannot establish a policy’s performance on new data.</p></details>`;
  }
  $("try-route").onclick = () => {
    selected = new Set(
      rows.map((r, i) => (batch.selected.includes(r.column) ? i : -1)).filter((i) => i >= 0),
    );
    paint();
  };
  for (const id of ["try-source", "try-model", "try-fold"]) $(id).onchange = reset;
  $("try-again").onclick = reset;
  reset();
}

function externalPage() {
  $("external-references").innerHTML = referencePanels("uci");
  installSufficiency("uci");
  const ext = report.external,
    s = ext.studies[state.agent];
  const view = $("endpoint").value,
    whole = view === "whole",
    result = s[view];
  $("context").textContent = "External check  /  " + ext.sources.length + " UCI datasets";
  const choice = $("comparison");
  choice.querySelector('[value="flag"]').disabled = !result.flag_vs_gain;
  if (!result.flag_vs_gain && choice.value === "flag") choice.value = "random";
  const mode = choice.value;
  const metric = mode === "flag" ? result.flag_vs_gain : mode === "default" ? result.vs_default : result;
  const policies = result.policies,
    flagged = mode === "flag";
  const first = flagged ? "flag" : "gain",
    second = flagged ? "gain" : mode;
  const titles = {
    ...methodName,
    default: "Simple defaults",
    random: "Random",
    gain: "Original router",
    flag: "Router + flag",
    selective: "Router with fallback",
  };
  const title = titles[first] + " vs. " + titles[second].toLowerCase();
  const pair = (values) => values.map((x) => pp(x, 4)).join(" to ") + " pp";
  const names = Object.fromEntries(ext.sources.map((r) => ["uci-" + r.id, r.name]));
  const effects = Object.entries(metric.groups).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1e-12, ...effects.map(([, v]) => Math.abs(v)));
  const count = effects.filter(([, v]) => v > 1e-10).length;
  const losses = effects.filter(([, v]) => v < -1e-10).length;
  $("external-context").innerHTML =
    "<strong>" +
    n(ext.rows) +
    " rows on new sources</strong><span>" +
    s.inspections +
    " of " +
    s.n +
    " decisions inspected · 25% cap per batch · original weights held fixed</span>";
  $("external-chart").innerHTML =
    '<div class="flex"><h2>Effects by dataset</h2><span class="pill">' +
    (whole ? "Whole pipeline" : "Single column") +
    '</span></div><p class="muted">' +
    e(title) +
    " in percentage points of balanced accuracy</p>" +
    effects
      .map(([g, v]) => {
        const w = (Math.abs(v) * 50) / max;
        return (
          '<div class="barRow"><span>' +
          e(names[g]) +
          '</span><div class="axis" aria-hidden="true"><i style="left:' +
          (v < 0 ? 50 - w : 50) +
          "%;width:" +
          w +
          "%;background:" +
          (v < 0 ? "#ac532d" : "#077663") +
          '"></i></div><b>' +
          pp(v, 4) +
          "</b></div>"
        );
      })
      .join("") +
    '<div class="ext-signs"><span class="good">' +
    count +
    " higher</span><span>" +
    (effects.length - count - losses) +
    ' tied</span><span class="bad">' +
    losses +
    " lower</span></div>";
  const zero = metric.interval_pp[0] <= 0 && metric.interval_pp[1] >= 0;
  const interp = zero
    ? "The interval includes zero. The sample does not resolve which strategy would score higher on other sources."
    : "The interval excludes zero here. It represents variation across these source tables with the policies held fixed.";
  $("external-finding").innerHTML =
    '<div class="eyebrow">External check · ' +
    e(engineName[state.agent]) +
    "</div><h2>" +
    e(title) +
    '</h2><div class="big">' +
    pp(metric.effect_pp, 4) +
    " <span>pp</span></div><small>95% source bootstrap interval<br>" +
    pair(metric.interval_pp) +
    "</small><p>" +
    interp +
    (flagged ? " Catalogue flags add an information cost." : "") +
    "</p><small>Range after leaving out one source at a time<br>" +
    pair(metric.leave_one_pp) +
    '</small><div class="stats">' +
    [first, second]
      .map(
        (k) =>
          "<div><small>" +
          titles[k] +
          "</small><strong>" +
          pct(policies[k].balanced_accuracy, 4) +
          "</strong></div>",
      )
      .join("") +
    "</div>";
  const scenario = whole
    ? "The complete pipeline applies all chosen preprocessing steps at the same time. We scored every distinct set of actions, weighting it by how often it occurs under random selection."
    : "Each decision changes a single column. Other columns use their defaults. Each action is fitted on the training rows and tested on the same held-out rows.";
  const conditions = whole
    ? wrap("Matched allocations per model", n(s.allocations)) +
      wrap("Pipeline fits across all models", n(ext.fits.whole))
    : wrap("Inspections that helped / tied / hurt", s.better + " / " + s.same + " / " + s.worse) +
      wrap("Single-column fits shared by models", n(ext.fits.single));
  const firstNote =
    '<article class="panel"><div class="eyebrow">Study design</div><h2>How was it tested?</h2><p>' +
    scenario +
    "</p>" +
    conditions +
    wrap("Distinct source groups", ext.sources.length) +
    "<p>This follow-up used different public tables selected after the OpenML pilot. It has its own internal plan. Results from the two studies are kept separate.</p></article>";
  const flagTitle = result.flag_vs_gain
    ? "What does an extra flag change?"
    : "How much can the router distinguish?";
  const common = wrap(
    "Identical inputs across a batch",
    s.bounds.indistinguishable_batches + " of " + s.bounds.batches,
  );
  const flagDetail = result.flag_vs_gain
    ? common +
      wrap("After adding the flag", s.flag_constant + " of " + s.bounds.batches) +
      wrap("Replaced inspections", s.flag_replaced + " of " + s.inspections) +
      wrap("Change from the original router", pp(result.flag_vs_gain.effect_pp, 4) + " pp") +
      "<p>The flag identifies more than two training levels or rounded missingness of at least 10%. It is derived for every field in every training split and reused by both classifiers. Creating it requires additional access.</p>"
    : common +
      wrap("Tied inspection slots", s.audit.slots_in_ties + " of " + s.inspections) +
      wrap("Summary changed the action", s.changed + " of " + s.n) +
      "<p>The portable baseline learned its choices from pilot development data. The extra-flag experiment covered only the language models.</p>";
  $("external-details").innerHTML =
    firstNote +
    '<article class="panel"><div class="eyebrow">Information cost</div><h2>' +
    flagTitle +
    "</h2>" +
    flagDetail +
    "</article>";
  const items = [
    "gain",
    "random",
    "default",
    "flag",
    "selective",
    "schema",
    "confidence",
    "profile_rule",
    "always",
    "hindsight",
  ];
  $("external-policies").innerHTML = items
    .filter((k) => policies[k])
    .map((k) => {
      const v = policies[k];
      const cost = ["default", "schema"].includes(k)
        ? 0
        : ["always", "profile_rule"].includes(k)
          ? s.n
          : s.inspections;
      return (
        '<tr class="' +
        (k === "gain" ? "best" : "") +
        '"><td>' +
        e(titles[k]) +
        "</td><td>" +
        pct(v.balanced_accuracy, 4) +
        "</td><td>" +
        v.macro_f1.toFixed(5) +
        "</td><td>" +
        cost +
        "</td><td>" +
        (k === "flag" ? s.n / 2 : 0) +
        "</td></tr>"
      );
    })
    .join("");
  $("external-cost").textContent =
    "Inspections count extra profiles exposed to the decision model. The summary rule uses all profiles locally. The catalogue flag is shared by both classifiers. Hindsight uses measured test scores and cannot be deployed. The source average weighs each table equally.";
  $("external-register").innerHTML = ext.sources
    .map(
      (r) =>
        "<tr><td><details><summary>" +
        e(r.name) +
        "</summary><p>" +
        e(r.reason) +
        "</p><p>Target · " +
        e(r.target) +
        (r.entity_removed ? "<br>Entity duplicates removed · " + n(r.entity_removed) : "") +
        '</p></details><a href="' +
        e(r.reference) +
        '" rel="noopener noreferrer" target="_blank">UCI ' +
        r.id +
        " ↗</a></td><td>" +
        n(r.source_rows) +
        "</td><td>" +
        n(r.n) +
        "</td><td>" +
        r.encoding +
        "</td><td>" +
        r.imputation +
        "</td><td>" +
        r.classes +
        "</td><td>" +
        r.folds.reduce((a, b) => a + b.overlap, 0) +
        "</td></tr>",
    )
    .join("");
  $("save-holdout").onclick = () => {
    const list = [
      [
        "uci_id",
        "agent",
        "endpoint",
        "policy",
        "baseline",
        "balanced_accuracy",
        "baseline_balanced_accuracy",
        "effect_pp",
        "sample_size",
      ],
    ];
    for (const src of ext.sources) {
      const g = "uci-" + src.id;
      list.push([
        src.id,
        state.agent,
        view,
        first,
        second,
        policies[first].by_group[g].balanced_accuracy,
        policies[second].by_group[g].balanced_accuracy,
        metric.groups[g],
        src.n,
      ]);
    }
    download(
      list.map((row) => row.join(",")).join("\r\n"),
      "Information-Sufficiency-UCI-" + state.agent + "-" + view + "-" + mode + ".csv",
      "text/csv",
    );
  };
}
$("external-nav").hidden = !report.external;
$("endpoint").onchange = externalPage;
$("comparison").onchange = externalPage;

function tab(name) {
  state.tab = name;
  for (const id of ["results", "trace", "validation", "external", "csv", "methods"])
    $(id).hidden = id !== name;
  for (const b of document.querySelectorAll("[data-tab]")) {
    const yes = b.dataset.tab === name;
    b.classList.toggle("active", yes);
    b.setAttribute("aria-pressed", String(yes));
  }
  $("study-controls").hidden = !["results", "trace", "validation", "external"].includes(name);
  $("export").hidden = $("study-controls").hidden || ["validation", "external"].includes(name);
  $("budget-panel").hidden = ["validation", "external"].includes(name);
  $("scope-field").hidden = name === "external";
  $("score-field").hidden = name !== "external";
  $("title").textContent =
    name === "results"
      ? "When is a summary worth it?"
      : name === "validation"
        ? "What explains the result?"
        : name === "external"
          ? "Does the result carry over?"
          : "Follow a preprocessing decision";
  if (["results", "trace", "validation", "external"].includes(name)) refresh();
  if (name === "methods") methodsPage();
  window.scrollTo(0, 0);
}
document
  .querySelectorAll("[data-tab],[data-go]")
  .forEach((b) => (b.onclick = () => tab(b.dataset.tab || b.dataset.go)));
$("agent").onchange = () => {
  state.agent = $("agent").value;
  resetTrace();
  refresh();
};
$("scope").onchange = () => {
  state.scope = $("scope").value;
  resetTrace();
  refresh();
};
$("budget-group").innerHTML = budgets
  .map((v, i) => '<button data-budget="' + i + '">' + pct(v, 0) + "</button>")
  .join("");
function chooseBudget(i) {
  state.idx = i;
  state.page = 0;
  refresh();
}
document
  .querySelectorAll("[data-budget]")
  .forEach((b) => (b.onclick = () => chooseBudget(Number(b.dataset.budget))));
function refresh() {
  if (state.tab === "external") return externalPage();
  const p = point(),
    count = p.policies.gain.inspections;
  $("context").textContent = "Exploratory pilot  /  " + Object.keys(sources).length + " public datasets";
  $("tiles").innerHTML = Array.from(
    { length: 32 },
    (_, i) => '<i class="' + (i < Math.round((32 * count) / p.n) ? "on" : "") + '"></i>',
  ).join("");
  $("allocation").innerHTML =
    "<strong>" +
    n(count) +
    " of " +
    n(p.n) +
    " cases inspected</strong><span>" +
    pct(count / p.n, 1) +
    " used</span>";
  document.querySelectorAll("[data-budget]").forEach((b) => {
    const yes = Number(b.dataset.budget) === state.idx;
    b.classList.toggle("active", yes);
    b.setAttribute("aria-pressed", String(yes));
  });
  if (state.tab === "trace") trace();
  else if (state.tab === "results") results();
  else if (state.tab === "validation") validation();
}
function chart() {
  const curve = study().curve;
  const mobile = window.innerWidth <= 550;
  const width = mobile ? 355 : 665,
    height = mobile ? 225 : 242,
    pad = mobile ? 60 : 73,
    span = width - pad - 21;
  const vals = lines.flatMap(([name]) => curve.map((p) => p.policies[name].balanced_accuracy * 100));
  const min = Math.min(...vals),
    max = Math.max(...vals),
    middle = (max + min) / 2;
  const step = Math.max(0.005, Math.ceil(((max - min) * 1.3) / 0.02) * 0.005);
  const bottom = middle - 2 * step,
    top = middle + 2 * step;
  const x = (i) => pad + span * budgets[i],
    y = (v) => 18 + ((height - 60) * (top - v)) / (top - bottom);
  const size = mobile ? 10 : 12;
  let svg =
    '<svg viewBox="0 0 ' +
    width +
    " " +
    height +
    '" role="img" aria-label="Balanced accuracy by maximum permitted inspections. Exact values shown in the policy table.">';
  for (let i = 0; i <= 4; i++) {
    let v = bottom + step * i;
    svg +=
      '<path d="M' +
      pad +
      " " +
      y(v) +
      "H" +
      (width - 21) +
      '" stroke="#dfe8e7"/><text x="' +
      (pad - 10) +
      '" y="' +
      (y(v) + 4) +
      '" text-anchor="end" font-size="' +
      size +
      '" fill="#526971">' +
      v.toFixed(step < 0.05 ? 3 : 2) +
      "%</text>";
  }
  svg +=
    '<path d="M' +
    x(state.idx) +
    " 12V" +
    (height - 42) +
    '" stroke="#91aaa5" stroke-width="1.5" stroke-dasharray="3 3"/>';
  for (const [name, color, style] of lines.slice().reverse()) {
    const values = curve.map((p) => p.policies[name].balanced_accuracy * 100);
    svg +=
      '<polyline fill="none" stroke="' +
      color +
      '" stroke-width="' +
      (name === "gain" ? 2.8 : 1.9) +
      '" stroke-dasharray="' +
      (style === "dash" ? "7 5" : style === "dot" ? "2 4" : "none") +
      '" points="' +
      values.map((v, i) => [x(i), y(v)].join(",")).join(" ") +
      '"/>';
    if (name === "gain" || name === "random")
      for (const [i, v] of values.entries()) {
        svg +=
          '<circle cx="' +
          x(i) +
          '" cy="' +
          y(v) +
          '" r="' +
          (i === state.idx ? (name === "gain" ? 5 : 7) : 3.3) +
          '" fill="' +
          color +
          '" stroke="white" stroke-width="1.5"/>';
      }
  }
  for (const [i, b] of budgets.entries()) {
    svg +=
      '<text x="' +
      x(i) +
      '" y="' +
      (height - 17) +
      '" text-anchor="middle" font-weight="' +
      (i === state.idx ? 700 : 400) +
      '" font-size="' +
      size +
      '" fill="#264c46">' +
      pct(b, 0) +
      "</text>";
    const w = mobile ? 25 : 40;
    svg +=
      '<rect data-tick="' +
      i +
      '" x="' +
      (x(i) - w / 2) +
      '" y="0" width="' +
      w +
      '" height="' +
      height +
      '" fill="transparent" style="cursor:pointer"><title>' +
      lines
        .map(([name]) => methodName[name] + " " + pct(curve[i].policies[name].balanced_accuracy))
        .join(" • ") +
      "</title></rect>";
  }
  $("chart").innerHTML = svg + "</svg>";
  $("chart")
    .querySelectorAll("rect[data-tick]")
    .forEach((r) => (r.onclick = () => chooseBudget(+r.dataset.tick)));
}
function results() {
  const s = study(),
    p = point(),
    g = p.policies.gain,
    interval = p.interval_pp,
    delta = p.effect_pp;
  $("sample").textContent = Object.keys(p.groups).length + " evaluation groups";
  $("subtitle").textContent = "Group-weighted mean across two downstream classifiers";
  $("legend").innerHTML = lines
    .map(
      ([name, c, style]) =>
        '<span class="key"><i class="' +
        style +
        '" style="--c:' +
        c +
        '"></i>' +
        methodName[name] +
        "</span>",
    )
    .join("");
  chart();
  $("chart-note").textContent =
    "The vertical scale is zoomed. Overlapping lines indicate similar scores. Select a budget to see exact results below.";
  const diff = 100 * (g.balanced_accuracy - p.policies.default.balanced_accuracy);
  const same = p.budget === 1 || p.budget === 0;
  const meaning =
    s.policy && Object.values(s.policy.coefficients).every((x) => x === 0) && !same
      ? "Every routing score tied. The fixed tie-break alone produced this difference."
      : same
        ? "At this budget both strategies inspect the same cases."
        : interval[0] <= 0 && interval[1] >= 0
          ? "The interval includes zero. This pilot gives no clear advantage to either routing strategy."
          : delta < 0
            ? "Random inspection scored higher here. The difference is small. Treat this as a pilot estimate."
            : "The router scored higher here. The small number of source groups limits precision.";
  $("finding").innerHTML =
    '<div class="eyebrow">Held-out comparison</div><h2>Learned router vs. random</h2><div class="big">' +
    pp(delta, 4) +
    " <span>pp</span></div><small>95% bootstrap interval in percentage points<br>" +
    pp(interval[0], 4) +
    " to " +
    pp(interval[1], 4) +
    "</small><p>" +
    meaning +
    '</p><div class="stats"><div><small>Balanced accuracy</small><strong>' +
    pct(g.balanced_accuracy) +
    "</strong></div><div><small>vs. defaults</small><strong>" +
    pp(diff, 3) +
    " pp</strong></div></div>";
  $("policyrows").innerHTML = methods
    .map((name) => {
      const a = p.policies[name];
      return (
        '<tr class="' +
        (name === "gain" ? "best" : "") +
        '"><td>' +
        methodName[name] +
        "</td><td>" +
        pct(a.balanced_accuracy, 4) +
        "</td><td>" +
        a.macro_f1.toFixed(5) +
        "</td><td>" +
        n(a.inspections) +
        "</td><td>" +
        n(a.calls) +
        "</td><td>" +
        n(a.tokens) +
        "</td></tr>"
      );
    })
    .join("");
  $("table-note").textContent =
    "Costs show the uncached policy path. Random selection is an expectation. Hindsight sees the scores and cannot be deployed. Every inspection uses only a rounded training summary. The scoring models process the data locally. The budget rounds down for each dataset, split and classifier.";
  const max = Math.max(0.00001, ...Object.values(p.groups).map(Math.abs));
  $("family-chart").innerHTML =
    '<h2>Effects by source group</h2><p class="muted">Learned minus random, in percentage points</p>' +
    Object.entries(p.groups)
      .sort((a, b) => b[1] - a[1])
      .map(([name, v]) => {
        const w = (Math.abs(v) / max) * 50;
        const title =
          name === "heart"
            ? "Heart · 2 sources"
            : Object.values(sources).find((s) => s.group === name)?.name || name;
        return (
          '<div class="barRow"><span>' +
          e(title) +
          '</span><div class="axis"><i style="left:' +
          (v < 0 ? 50 - w : 50) +
          "%;width:" +
          w +
          "%;background:" +
          (v < 0 ? "#ac532d" : "#077663") +
          '"></i></div><b>' +
          pp(v, 4) +
          "</b></div>"
        );
      })
      .join("");
  $("behavior").innerHTML =
    '<h2>What did a summary change?</h2><p class="muted">Paired replay across all ' +
    p.n +
    ' evaluation cases, independent of the selected budget</p><div class="track">' +
    [s.helped, s.tied, s.hurt].map((v) => '<span style="width:' + (100 * v) / p.n + '%"></span>').join("") +
    '</div><div class="breakdown">' +
    ["Improved", "Tied", "Worsened"]
      .map(
        (a, i) =>
          '<div class="' +
          ["good", "", "bad"][i] +
          '"><b>' +
          n([s.helped, s.tied, s.hurt][i]) +
          "</b><small>" +
          a +
          "</small></div>",
      )
      .join("") +
    '</div><p class="muted">The chosen action changed in <strong>' +
    s.changed +
    ' cases</strong>. A different action can still produce the same balanced accuracy.</p><br><button class="text" id="changes">Show changed decisions →</button>';
  $("changes").onclick = () => {
    resetTrace();
    $("filter").value = "changed";
    tab("trace");
  };
}
function resetTrace() {
  const ids = new Set(study().rows.map((r) => r.source));
  $("dataset").innerHTML =
    option("", "All evaluation datasets") +
    Object.entries(sources)
      .filter(([i]) => ids.has(+i))
      .sort((a, b) => a[1].name.localeCompare(b[1].name))
      .map(([i, s]) => option(i, s.name))
      .join("");
  for (const key of ["filter", "search", "downstream"]) $(key).value = "";
  state.page = 0;
  state.caseId = "";
}
function filtered() {
  const source = $("dataset").value,
    model = $("downstream").value,
    mode = $("filter").value,
    search = $("search").value.toLowerCase().trim();
  return study()
    .rows.filter(
      (r) =>
        (!source || r.source === Number(source)) &&
        (!model || model === r.model) &&
        r.column.toLowerCase().includes(search) &&
        (!mode ||
          {
            inspected: picked(r),
            changed: r.schema.action !== r.summary.action,
            helped: impact(r) > 1e-9,
            hurt: impact(r) < -1e-9,
          }[mode]),
    )
    .sort(
      (a, b) =>
        Number(picked(b)) - Number(picked(a)) ||
        Math.abs(impact(b)) - Math.abs(impact(a)) ||
        a.id.localeCompare(b.id),
    );
}
function trace() {
  const rows = filtered(),
    size = 8,
    count = Math.ceil(rows.length / size);
  state.page = Math.max(0, Math.min(count - 1, state.page));
  const page = rows.slice(state.page * size, (state.page + 1) * size);
  const r = page.find((r) => r.id === state.caseId) || page[0];
  if (!r) {
    $("caselist").innerHTML =
      '<div class="panel"><h3>No matching cases</h3><p class="muted">Change the filters or select a different budget.</p><br><button id="reset" class="text">Reset filters</button></div>';
    $("reset").onclick = () => {
      resetTrace();
      trace();
    };
    $("detail").innerHTML = '<p class="muted">Select a case to see the evidence.</p>';
    return;
  }
  state.caseId = r.id;
  $("caselist").innerHTML =
    '<div class="flex"><h2>' +
    n(rows.length) +
    ' cases</h2><button id="reset" class="text">Reset filters</button></div><div class="scroll"><table><thead><tr><th>Column and source</th><th>Model</th><th>Access</th><th>Gain if seen</th></tr></thead><tbody>' +
    page
      .map(
        (v, i) =>
          '<tr data-i="' +
          i +
          '" class="' +
          (r === v ? "selected" : "") +
          '"><td><button>' +
          e(v.column) +
          "</button><small>" +
          e(sources[v.source].name) +
          " · fold " +
          (v.fold + 1) +
          "</small></td><td>" +
          v.model.toUpperCase() +
          "</td><td>" +
          (picked(v) ? '<span class="pill">Summary</span>' : "Schema") +
          '</td><td class="' +
          tone(impact(v)) +
          '">' +
          pp(impact(v), 3) +
          " pp</td></tr>",
      )
      .join("") +
    '</tbody></table></div><div class="pages"><button class="outline" id="prev" ' +
    (state.page === 0 ? "disabled" : "") +
    ">Previous</button><span>" +
    (state.page + 1) +
    " of " +
    count +
    '</span><button class="outline" id="next" ' +
    (state.page === count - 1 ? "disabled" : "") +
    ">Next</button></div>";
  $("reset").onclick = () => {
    resetTrace();
    trace();
  };
  $("prev").onclick = () => {
    state.page--;
    trace();
  };
  $("next").onclick = () => {
    state.page++;
    trace();
  };
  $("caselist")
    .querySelectorAll("[data-i]")
    .forEach(
      (el) =>
        (el.onclick = () => {
          state.caseId = page[Number(el.dataset.i)].id;
          trace();
          if (innerWidth < 1050) $("detail").scrollIntoView({ block: "start" });
        }),
    );
  const action = (picked(r) ? r.summary : r.schema).action;
  const peers = study().rows.filter(
    (x) =>
      x.fold === r.fold &&
      x.source === r.source &&
      x.model === r.model &&
      x.estimated_gain_pp === r.estimated_gain_pp,
  ).length;
  const priority = r.rank.gain + " of " + r.batch_size + (peers > 1 ? " · " + peers + " tied" : "");
  const priorNote =
    peers > 1
      ? '<p class="muted">An ID hash breaks equal scores. Tied columns have no learned priority over one another.</p>'
      : "";
  $("detail").innerHTML =
    '<div class="eyebrow">' +
    human(r.task) +
    " · Fold " +
    (r.fold + 1) +
    "</div><h2>" +
    e(r.column) +
    '</h2><p class="muted">' +
    e(sources[r.source].name) +
    " / " +
    human(r.model) +
    '</p><div class="step"><strong>1 · Before inspection</strong>' +
    wrap("Header hint", r.request.tag) +
    wrap("First choice", human(r.schema.action)) +
    wrap("Predicted gain", pp(r.estimated_gain_pp, 4) + " pp") +
    wrap("Priority", priority) +
    priorNote +
    '</div><div class="step"><strong>2 · ' +
    (picked(r) ? "Summary requested" : "Schema retained") +
    '</strong><p class="muted">' +
    (picked(r)
      ? "Only these rounded fields entered the second decision."
      : "The router skipped this summary. It was measured separately for comparison.") +
    '</p><div class="summary">' +
    Object.entries(r.profile)
      .map(
        ([k, v]) =>
          "<span>" +
          e(k.replace(/_pct$/, "").replaceAll("_", " ")) +
          " · " +
          e(v) +
          (k.endsWith("pct") ? "%" : "") +
          "</span>",
      )
      .join("") +
    "</div>" +
    wrap("With summary", human(r.summary.action)) +
    '</div><div class="step"><strong>3 · Held-out balanced accuracy</strong>' +
    Object.entries(r.ba)
      .map(([k, v]) => wrap(human(k) + (k === action ? " · chosen" : ""), pct(v, 3)))
      .join("") +
    '<p class="muted">The scorer tries every option after the decision. The router cannot read these scores.</p></div>';
}
for (const id of ["filter", "dataset", "downstream", "search"])
  $(id).oninput = () => {
    state.page = 0;
    state.caseId = "";
    trace();
  };
function methodsPage() {
  const s = study();
  const inventory = Object.values(sources),
    sum = (k) => inventory.reduce((a, b) => a + b[k], 0);
  $("version-id").textContent = report.digest ? "Study fingerprint · SHA-256 · " + report.digest : "";
  const cards = [
    [
      "Question",
      "Which columns deserve a summary?",
      "For a fixed preprocessing request, compare the action chosen with a schema hint to the action chosen with an extra training summary. Each action is scored on identical held-out rows. Gain is the difference in balanced accuracy, expressed in percentage points.",
    ],
    [
      "Data",
      "Independent sources for evaluation",
      n(sum("rows")) +
        " rows across " +
        inventory.length +
        " public classification datasets. Up to 3,000 rows per source and six requests per task. Three stratified folds keep identical feature rows together. Related heart datasets share a group. The earlier three smoke-test sources stay on development.",
    ],
    [
      "Model",
      "How a choice is made",
      "The local language models rank three action letters in three different orders. The lab aligns and averages their probabilities. The portable baseline learns relative action values from development data, with source-level cross-fitting. It requires no LLM. All models use fixed allowed actions.",
    ],
    [
      "Controlled access",
      "What information is visible?",
      "The first choice receives only a task, classifier and an allowlisted header hint. Where permitted, a local function returns coarse training statistics. No target values or raw cells enter the model prompt. The scorer handles full data locally. This is a data-minimization measure, without a formal privacy guarantee.",
    ],
    [
      "Router",
      "Training and budget",
      "A ridge regressor learns from " +
        n(s.train_n) +
        " development decisions for the current setup. It ranks estimated improvements before inspecting. Batches use a fixed dataset, fold and classifier. The limit rounds down per batch. A 10% budget on six decisions permits zero inspections.",
    ],
    [
      "Comparison",
      "How the estimate is computed",
      "The main comparison uses a 25% limit and the exact expected gain under uniform random inspection. Average within datasets, then source groups, then weight each group equally. Intervals resample whole evaluation groups 10,000 times. They describe this pilot with the trained policy held fixed.",
    ],
    [
      "Scoring",
      "What the table means",
      n(sum("fits")) +
        " downstream fits were shared across agents. The two scoring models are class-balanced logistic regression and histogram gradient boosting. Balanced accuracy averages class recall. Macro F1 averages class F1 scores. A single-column benchmark holds other features fixed. A CSV test scores the combined pipeline separately.",
    ],
    [
      "Limitations",
      "How far the results travel",
      "This exploratory pilot includes small, derived and historical datasets. Both Qwen sizes belong to one family. Granite is an additional sensitivity check when present. Prompt exposure and cost differ from previous experiments. Rare effects and few sources can produce unstable intervals. Confirm the design on fresh sources before making a publication claim.",
    ],
  ];
  $("explainer").innerHTML = cards
    .map(
      ([a, b, c]) =>
        '<div class="panel"><div class="eyebrow">' + a + "</div><h2>" + b + "</h2><p>" + c + "</p></div>",
    )
    .join("");
  $("register").innerHTML = Object.entries(sources)
    .map(
      ([id, s]) =>
        '<tr><td><a target="_blank" rel="noopener noreferrer" href="https://www.openml.org/d/' +
        Number(id) +
        '">' +
        e(s.name) +
        " ↗</a><small>OpenML " +
        Number(id) +
        "</small></td><td>" +
        s.version +
        "</td><td>" +
        e(s.partition) +
        "</td><td>" +
        n(s.rows) +
        "</td><td>" +
        n(s.population) +
        "</td><td>" +
        n(s.fits) +
        "</td></tr>",
    )
    .join("");
}
/* CSV section */
const initialAdvice =
  '<div class="eyebrow">Local processing</div><h2>Compare pipelines on one split</h2><p>The lab reserves about one third of rows for the test. It compares simple defaults, the schema-only choices and the combined choices after inspection on the same rows. A fourth version can decline a change and use the default. The optional supervised search chooses each action by cross-validation on training data.</p><div class="notice">Use a non-sensitive dataset. Exclude unique identifiers, fields recorded after the outcome and any columns that reveal the answer.</div><p>Only the loopback server on this computer receives your file. It checks types and missingness on training data for every column. The budget limits additional profiles shown to the decision model. The local scorer still uses all retained columns.</p><p>The portable version uses ridge models learned from public datasets. The optional language models run locally when installed. Files are processed in memory and are never added to the training set.</p>';
let raw = "",
  headers = [],
  defaults = {},
  fileSequence = 0;
function mapFields() {
  $("fields").innerHTML = headers
    .filter((h) => h !== $("target").value)
    .map(
      (h) =>
        "<label>" +
        e(h) +
        '<select data-col="' +
        e(h) +
        '">' +
        option("auto", "Auto") +
        option("ignore", "Ignore") +
        option("encoding", "Categorical") +
        option("imputation", "Impute") +
        option("transform", "Transform") +
        "</select></label>",
    )
    .join("");
  for (const field of $("fields").querySelectorAll("select")) {
    if (Object.hasOwn(defaults, field.dataset.col)) field.value = defaults[field.dataset.col];
  }
}
function clearOutput() {
  $("outcome").innerHTML = initialAdvice;
  $("form-error").textContent = "";
}
function loadText(text, name, defaultTarget, presets = {}) {
  defaults = presets || {};
  $("example-note").textContent = "";
  raw = "";
  headers = [];
  clearOutput();
  $("target").innerHTML = option("", "Select target");
  $("fields").innerHTML = "";
  $("filename").textContent = "Choose or drop a CSV";
  if (new TextEncoder().encode(text).length > 4000000) throw Error("Choose a CSV up to 4 MB.");
  const first = text.replace(/^\uFEFF/, "").split(/\r\n|\r|\n/, 1)[0];
  let quoted = false,
    word = "";
  for (let i = 0; i < first.length; i++) {
    const v = first[i];
    if (v === '"' && quoted && first[i + 1] === '"') {
      word += '"';
      i++;
    } else if (v === '"') quoted = !quoted;
    else if (v === "," && !quoted) {
      headers.push(word.trim());
      word = "";
    } else word += v;
  }
  headers.push(word.trim());
  if (
    quoted ||
    headers.length < 2 ||
    headers.length > 40 ||
    headers.some((h) => !h || h.length > 100) ||
    new Set(headers).size !== headers.length
  )
    throw Error("Use 2–40 unique column names and a single header line.");
  raw = text;
  $("filename").textContent = name;
  $("target").innerHTML = option("", "Select target") + headers.map((h) => option(h, h)).join("");
  $("target").value = defaultTarget || headers.find((h) => /^(target|class|label|outcome)$/i.test(h)) || "";
  mapFields();
}
async function localFile(file) {
  if (!file || state.active) return;
  const seq = ++fileSequence;
  try {
    if (file.size > 4000000) throw Error("Choose a CSV up to 4 MB.");
    const bytes = await file.arrayBuffer();
    if (seq === fileSequence && !state.active)
      loadText(new TextDecoder("utf-8", { fatal: true }).decode(bytes), file.name);
  } catch (err) {
    if (seq === fileSequence) {
      clearFile();
      $("form-error").textContent = err.message;
    }
  }
}
function validation() {
  const s = study(),
    p = s.primary,
    b = s.bounds,
    sel = s.selective;
  const a = report.diagnostics?.[state.agent]?.[state.scope];
  const combined = report.composed?.[state.agent]?.[state.scope];
  const stress = report.stress?.[state.agent]?.[state.scope];
  const summary = (label, title, body) =>
    '<article class="panel"><div class="eyebrow">' +
    label +
    "</div><h2>" +
    title +
    "</h2>" +
    body +
    "</article>";
  const desc = (t) => "<p>" + t + "</p>";
  const head =
    '<div class="notice explain">These additional checks use a fixed 25% cap. The ' +
    n(p.n) +
    " cases come from " +
    Object.keys(p.groups).length +
    " source groups. The results are exploratory and reuse the pilot data.</div>";
  const group = (...items) => '<div class="grid methodgrid validation-grid">' + items.join("") + "</div>";
  let text = head;
  if (s.flexible) {
    const f = s.flexible[2];
    text +=
      '<div class="panel references"><h2>What if the router can stop early?</h2><p>Inspecting only for positive predicted gains uses <strong>' +
      f.inspections +
      " of " +
      f.capacity +
      " slots</strong> and scores <strong>" +
      pct(f.balanced_accuracy, 4) +
      "</strong> balanced accuracy. " +
      (f.inspections
        ? "That is " +
          pp(f.effect_pp, 4) +
          " pp relative to random selection with the same number of inspections in each batch."
        : "With no inspections, this is the schema-only result.") +
      " The original experiment fills every available slot. We added this comparison after seeing that some predicted gains were negative.</p></div>";
  }
  if (b && a) {
    text += group(
      summary(
        "01 · Information limits",
        "What can the router distinguish?",
        desc(
          "In <strong>" +
            b.indistinguishable_batches +
            " of " +
            b.batches +
            " batches</strong>, every candidate had the same task, classifier and allowed header hint. A router seeing just those inputs cannot systematically prefer one column.",
        ) +
          wrap("Realized difference vs. random", pp(p.effect_pp, 4) + " pp") +
          wrap("After averaging over tied scores", pp(a.tie_averaged_minus_random_pp, 4) + " pp") +
          wrap("Inspections decided by a tie", a.slots_in_ties + " of " + a.inspections) +
          desc(
            "The main experiment breaks ties using a fixed hash. The second estimate averages over all equally ranked choices at the cutoff.",
          ),
      ),
      summary(
        "02 · Hindsight",
        "How much room is there to improve?",
        desc(
          "Two comparisons use the measured results to estimate the opportunity above random inspection. Both are optimistic.",
        ) +
          wrap("Best ranking of visible groups", pp(b.context_pp, 4) + " pp") +
          wrap("Best ranking of individual cases", pp(b.individual_pp, 4) + " pp") +
          desc(
            "The first ranks groups of indistinguishable requests by their observed mean benefit, then samples within each group. The second can pick individual columns using their actual gains. Neither could run on a new table.",
          ),
      ),
    );
  }
  if (sel) {
    text += group(
      summary(
        "03 · Abstention",
        "When should a suggestion be declined?",
        desc(
          "An optional check keeps a change only if at least three development groups proposed it and the mean benefit stays positive after leaving out each group in turn.",
        ) +
          wrap("Changes declined", sel.abstentions + " of " + sel.nondefault_proposals) +
          wrap("Coverage including direct defaults", pct(sel.coverage, 1)) +
          wrap("Balanced accuracy with fallback", pct(sel.balanced_accuracy, 4)) +
          wrap("Difference vs. simple defaults", pp(sel.vs_default.effect_pp, 4) + " pp") +
          desc(
            "Declined changes use the default. Every test row and every inspection still counts. This is a stability check with no guarantee of future benefit.",
          ),
      ),
      summary(
        "04 · Calibration",
        "Can the first choice be trusted?",
        desc(
          "For this diagnostic, a choice is acceptable if its measured score is within 0.5 percentage points of the highest scoring option.",
        ) +
          wrap("Acceptable first choices", pct(s.calibration.schema.accuracy, 1)) +
          wrap("Brier score", s.calibration.schema.brier.toFixed(3)) +
          wrap("Calibration error · 10 bins", s.calibration.schema.ece.toFixed(3)) +
          wrap("Failure detection AUROC", s.calibration.schema.failure_auc?.toFixed(3) ?? "Unavailable") +
          (a ? wrap("Area under risk–coverage curve", a.views.schema.risk.aurc.toFixed(3)) : "") +
          desc(
            "Lower Brier and calibration error are better. AUROC near 0.5 suggests limited ranking power. Choice probabilities are descriptive. These diagnostics give each case equal weight.",
          ),
      ),
    );
  }
  if (combined) {
    const table = ["default", "schema", "random", "gain", "selective", "always", "hindsight"]
      .map((k) => {
        const m = combined.policies[k];
        return (
          '<tr class="' +
          (k === "gain" ? "best" : "") +
          '"><td>' +
          (k === "selective" ? "Router with fallback" : methodName[k]) +
          "</td><td>" +
          pct(m.balanced_accuracy, 4) +
          "</td><td>" +
          m.macro_f1.toFixed(4) +
          "</td><td>" +
          pp(100 * (m.balanced_accuracy - combined.policies.default.balanced_accuracy), 4) +
          " pp</td></tr>"
        );
      })
      .join("");
    text +=
      '<div class="panel tablepanel"><div class="flex"><div><h2>Whole pipelines</h2><p class="muted">Each experiment applies every nominated action together on one fold. These scores use a different comparison from the single-column study.</p></div></div><div class="scroll"><table><thead><tr><th>Strategy</th><th>Balanced accuracy</th><th>Macro F1</th><th>vs. defaults</th></tr></thead><tbody>' +
      table +
      '</tbody></table></div><div class="footnote">Across ' +
      combined.batches +
      " batches, we counted every one of " +
      n(combined.allocations) +
      " possible random allocations, including duplicates. Learned minus random was " +
      pp(combined.effect_pp, 4) +
      " pp. The 95% group bootstrap interval was " +
      pp(combined.interval_pp[0], 4) +
      " to " +
      pp(combined.interval_pp[1], 4) +
      " pp.</div></div>";
  }
  const drift = stress
    ? summary(
        "05 · Data integrity",
        "How much do header hints matter?",
        desc(
          "With the actual columns held fixed, change only the hint visible to the model. This is a metadata sensitivity test.",
        ) +
          [
            ["unknown", "Hide every hint"],
            ["code", "Use the same “code” hint"],
          ]
            .map(
              ([k, label]) =>
                wrap(label, stress[k].action_changed + " of " + stress[k].n + " actions changed") +
                wrap("Change in balanced accuracy", pp(stress[k].effect_pp, 4) + " pp"),
            )
            .join("") +
          desc(
            "The task is fixed and the raw header never enters the prompt. Free text is filtered locally. This test cannot establish general security or privacy.",
          ),
      )
    : "";
  const transfer = s.transfer
    ? summary(
        "06 · Transfer",
        "Does another model’s router do better?",
        desc(
          "Keep the " +
            engineName[state.agent] +
            " choices fixed. Apply each learned ranking and compare against random inspection at the same capacity.",
        ) +
          Object.entries(s.transfer)
            .map(([k, v]) =>
              wrap(engineName[k] + (k === state.agent ? " · own router" : ""), pp(v.effect_pp, 4) + " pp"),
            )
            .join("") +
          desc(
            "All routers used the same development sources. The transfer checks reuse the evaluation cases.",
          ),
      )
    : summary(
        "06 · Scoring models",
        "Does the classifier matter?",
        desc("Learned minus random for the two downstream classifiers, using the same cap.") +
          ["lr", "hgb"].map((k) => wrap(human(k), pp(s.by_model[k].effect_pp, 4) + " pp")).join(""),
      );
  text += group(drift, transfer);
  const meta = state.scope === "primary" && report.metadata?.[state.agent];
  if (meta) {
    text += group(
      summary(
        "07 · Extra metadata",
        "Would one more flag help?",
        desc(
          "We simulated a catalogue that already marks categories with more than two levels or numerical columns with rounded missingness of at least 10%. Only the ranking model received this extra yes/no flag.",
        ) +
          wrap("Indistinguishable batches before", meta.original_constant + " of " + meta.batches) +
          wrap("Indistinguishable batches after", meta.new_constant + " of " + meta.batches) +
          wrap("Different inspection slots", meta.replaced + " of " + meta.inspections) +
          desc(
            "We used " +
              meta.flags +
              " training-field flags across three folds, shared by the two classifiers. Building them from scratch would require reading every candidate field.",
          ),
      ),
      summary(
        "08 · Paired replay",
        "What changed in the scores?",
        desc(
          "Both versions still use " +
            meta.inspections +
            " full summaries. Differences are in percentage points of balanced accuracy. The ranking with flags has a higher information cost.",
        ) +
          wrap("Single column vs. original router", pp(meta.vs_original.effect_pp, 4) + " pp") +
          wrap("Single column vs. random", pp(meta.vs_uniform.effect_pp, 4) + " pp") +
          wrap("Single column vs. random, ties averaged", pp(meta.ties_vs_uniform.effect_pp, 4) + " pp") +
          wrap("Whole pipeline vs. original router", pp(meta.whole_vs_original.effect_pp, 4) + " pp") +
          desc(
            "This follow-up reuses the held-out sources. The live CSV tool retains the original ranking, without catalogue flags.",
          ),
      ),
    );
  }
  if (state.scope === "primary") text += referencePanels("openml");
  $("validation-content").innerHTML = text;
  exercise();
  $("compat-openml").innerHTML = "";
  if (state.scope === "primary") installSufficiency("openml");
}

const samples = {
  penguins: [
    "Palmer penguins",
    "344 rows · Mixed measurements and categories, with missing data. Target species.",
    "https://allisonhorst.github.io/palmerpenguins/",
    "Horst, Hill & Gorman · CC0",
  ],
  phishing: [
    "Phishing indicators",
    "3,000 rows · All 30 indicators are categorical. This sample overlaps the pilot, uses all inputs and contains no live links.",
    "https://doi.org/10.24432/C51W2X",
    "Mohammad & McCluskey · Sampled from OpenML 4534 · CC BY 4.0",
  ],
  wine: [
    "Wine classification",
    "178 rows · Numerical measurements. Target class.",
    "https://archive.ics.uci.edu/dataset/109/wine",
    "UCI Machine Learning Repository",
  ],
};
const sourceNote = (k) =>
  samples[k][1] +
  ' <a target="_blank" rel="noopener noreferrer" href="' +
  samples[k][2] +
  '">' +
  samples[k][3] +
  " ↗</a>";
function resultMarkup(a, key, stored = false) {
  const delta = 100 * (a.pipeline.balanced_accuracy - a.default.balanced_accuracy);
  const matrix = a.matrices_b64;
  const scoreboard = [
    ["Simple defaults", "default"],
    ["Schema only", "schema"],
    ["Learned router", "pipeline"],
    ["Router with fallback", "selective"],
    ["Supervised search", "supervised"],
  ]
    .filter(([, k]) => a[k])
    .map(
      ([label, k]) =>
        '<tr class="' +
        (k === "pipeline" ? "best" : "") +
        '"><td>' +
        label +
        "</td><td>" +
        pct(a[k].balanced_accuracy, 2) +
        "</td><td>" +
        a[k].macro_f1.toFixed(4) +
        "</td></tr>",
    )
    .join("");
  return (
    '<div class="eyebrow">' +
    (stored ? "Recorded · " : "") +
    engineName[key] +
    " · " +
    human(a.model) +
    '</div><h2>Held-out balanced accuracy</h2><div class="big">' +
    pct(a.pipeline.balanced_accuracy, 2) +
    '</div><p class="' +
    tone(delta) +
    '">' +
    pp(delta, 2) +
    " pp vs. simple defaults</p>" +
    '<div class="scroll"><table><thead><tr><th>Pipeline</th><th>Balanced accuracy</th><th>Macro F1</th></tr></thead><tbody>' +
    scoreboard +
    "</tbody></table></div>" +
    wrap("Training / test rows", a.n_train + " / " + a.n_test) +
    wrap("Inspections", a.inspections + " of " + a.decisions.length) +
    (a.positive_only ? wrap("Slots left unused", a.capacity - a.inspections) : "") +
    wrap("LLM passes / input tokens", a.calls + " / " + n(a.input_tokens)) +
    (a.selective
      ? wrap(
          "Changes declined",
          a.abstentions +
            " of " +
            a.decisions.filter((v) => v.screen?.abstain || v.screen?.reason !== "Matches default").length +
            " proposals",
        )
      : "") +
    (a.inner_audit
      ? '<div class="notice">The supervised search used ' +
        n(a.inner_audit.inner_fits) +
        " extra classifier fits on labeled training data. Its selected pipeline was refitted for the same held-out rows. Expand any field to compare the actions.</div>"
      : "") +
    (a.review
      ? '<details class="split-detail"><summary>Split checks · ' +
        a.review.classes +
        " target classes</summary>" +
        wrap("Smallest class · train / test", a.review.least_train + " / " + a.review.least_test) +
        wrap("Repeated input rows", a.review.duplicates) +
        wrap("Identical inputs across split", a.review.overlap) +
        wrap("One-to-one training label copies", a.review.one_to_one_training_proxies) +
        "<p>These checks cannot rule out post-outcome data, hidden identities or indirect proxies. Confirm that each input would be available at prediction time.</p></details>"
      : "") +
    "<p>The optional fallback keeps changes with consistent support across development sources. Select a field to see the reason.</p>" +
    '<div class="feature-list">' +
    a.decisions
      .map(
        (v) =>
          "<details><summary><span>" +
          e(v.column) +
          '</span><span class="actionflag">' +
          (v.inspected ? "Summary" : "Schema") +
          "</span><b>" +
          human(v.after) +
          "</b></summary><div>" +
          wrap("Task", human(v.task)) +
          wrap("Header hint", v.tag) +
          wrap("First choice", human(v.before)) +
          wrap("Predicted gain", pp(v.estimated_gain_pp, 4) + " pp") +
          (v.profile
            ? '<div class="summary">' +
              Object.entries(v.profile)
                .map(
                  ([k, val]) =>
                    "<span>" +
                    e(k.replace(/_pct$/, "").replaceAll("_", " ")) +
                    " · " +
                    e(val) +
                    (k.endsWith("pct") ? "%" : "") +
                    "</span>",
                )
                .join("") +
              "</div>"
            : "<p>No additional profile was released.</p>") +
          (v.inner
            ? wrap("Supervised search", human(v.inner.action)) +
              "<p>Inner validation means used only for selection</p>" +
              Object.entries(v.inner.means)
                .map(([key, score]) => wrap(human(key), pct(score, 3)))
                .join("")
            : "") +
          (v.screen
            ? wrap("With fallback", human(v.screen.action)) + "<p>" + e(v.screen.reason) + ".</p>"
            : "") +
          "</div></details>",
      )
      .join("") +
    "</div>" +
    a.skipped.map((v) => "<p>" + e(v.column) + " excluded · " + e(v.reason) + "</p>").join("") +
    '<p>This is a single split. Repeating the test on the same file cannot establish independent validation. Decision logs include column names and rounded summaries.</p><div class="downloads"><button class="text" id="save-json">Download decision log ↓</button>' +
    (matrix ? '<button class="text" id="save-matrices">Download private matrices ↓</button>' : "") +
    "</div>"
  );
}
function showOutput(a, engine, stored = false) {
  $("outcome").innerHTML = resultMarkup(a, engine, stored);
  const { matrices_b64: archive, ...details } = a;
  $("save-json").onclick = () =>
    download(
      JSON.stringify({ engine, stored, ...details }, null, 2),
      "Information-Sufficiency-decisions.json",
      "application/json",
    );
  if (archive)
    $("save-matrices").onclick = () =>
      download(
        Uint8Array.from(atob(archive), (c) => c.charCodeAt(0)),
        "Information-Sufficiency-private-matrices.zip",
        "application/zip",
      );
}
function clearFile() {
  ++fileSequence;
  $("csv-form").reset();
  $("file").value = "";
  raw = "";
  headers = [];
  defaults = {};
  $("fields").innerHTML = "";
  $("target").innerHTML = option("", "Choose a CSV first");
  $("filename").textContent = "Choose or drop a CSV";
  $("example-note").textContent = "";
  clearOutput();
}
function setupCSV() {
  if (!token) {
    $("csv-form").hidden = true;
    document.querySelector("[data-tab=csv]").textContent = "Demos";
    const keys = Object.keys(report.demos || {}),
      have = keys.length > 0;
    $("offline").innerHTML =
      '<div class="panel"><div class="eyebrow">Offline viewer</div><h2>Run a new CSV on your computer</h2><p>Open <strong>Start Information Sufficiency.command</strong> on macOS or <strong>Start Information Sufficiency.cmd</strong> on Windows in the unzipped project. The local workbench opens in a browser. This HTML file can replay saved results without a server.</p><br><button class="text" data-back>Return to the study →</button></div>';
    $("offline").querySelector("button").onclick = () => tab("results");
    if (!have) {
      $("local-run").hidden = true;
      return;
    }
    $("csv").querySelector("h1").textContent = "Explore a recorded demo";
    $("local-run").insertAdjacentHTML(
      "afterbegin",
      '<div class="panel" id="saved-examples"><h2>Recorded examples</h2><p class="muted">These are saved runs with a 25% cap and logistic regression. No training runs in this viewer.</p><label>Dataset<select id="demo-select">' +
        Object.entries(samples)
          .map(([k, v]) => option(k, v[0]))
          .join("") +
        '</select></label><label>Decision model<select id="demo-engine">' +
        keys.map((k) => option(k, engineName[k])).join("") +
        '</select></label><p id="demo-source" class="muted"></p></div>',
    );
    function replay() {
      const key = $("demo-select").value,
        eng = $("demo-engine").value;
      $("demo-source").innerHTML = sourceNote(key);
      showOutput(report.demos[eng][key], eng, true);
    }
    $("demo-select").onchange = replay;
    $("demo-engine").onchange = replay;
    replay();
    return;
  }
  $("engine").innerHTML = engines.map((a) => option(a, engineName[a])).join("");
  clearOutput();
  $("file").onchange = () => localFile($("file").files[0]);
  $("clear-file").onclick = clearFile;
  $("drop").ondragover = (ev) => {
    ev.preventDefault();
    $("drop").classList.add("hover");
  };
  $("drop").ondragleave = () => $("drop").classList.remove("hover");
  $("drop").ondrop = (ev) => {
    ev.preventDefault();
    $("drop").classList.remove("hover");
    localFile(ev.dataTransfer.files[0]);
  };
  for (const key of Object.keys(samples)) {
    $(key === "wine" ? "example" : key).onclick = async () => {
      const nonce = ++fileSequence;
      try {
        const response = await fetch("/api/example/" + key);
        if (!response.ok) throw Error("Unavailable example");
        const result = await response.json();
        if (nonce !== fileSequence || state.active) return;
        $("file").value = "";
        loadText(result.raw, result.source, result.target, result.tasks);
        $("example-note").innerHTML = sourceNote(key);
      } catch {
        if (nonce === fileSequence)
          $("form-error").textContent = "Could not load the local example. Check the server.";
      }
    };
  }
  $("target").onchange = () => {
    mapFields();
    clearOutput();
  };
  $("matrices").onchange = () => {
    if ($("matrices").value === "supervised") $("cv-search").checked = true;
  };
  $("cv-search").onchange = () => {
    if (!$("cv-search").checked && $("matrices").value === "supervised") $("matrices").value = "";
  };
  $("csv-form").onchange = (ev) => {
    if (ev.target.id !== "file") clearOutput();
  };
  $("csv-form").onsubmit = async (ev) => {
    ev.preventDefault();
    if (state.active) return;
    if (!raw || !$("target").value) {
      $("form-error").textContent = "Select a file and a target column.";
      return;
    }
    ++fileSequence;
    const body = {
      raw,
      target: $("target").value,
      budget: +$("capacity").value,
      model: $("classifier").value,
      engine: $("engine").value,
      matrices: $("matrices").value || null,
      positive_only: $("spend").value === "positive",
      supervised: $("cv-search").checked || $("matrices").value === "supervised",
      tasks: Object.fromEntries(
        [...$("fields").querySelectorAll("select")].map((sel) => [sel.dataset.col, sel.value]),
      ),
    };
    state.active = true;
    clearOutput();
    $("csv-form")
      .querySelectorAll("input,select,button")
      .forEach((b) => (b.disabled = true));
    $("run").textContent = "Evaluating…";
    $("outcome").innerHTML =
      "<h2>Evaluating on this computer…</h2><p>Loading the decision model and fitting classifiers. Local language model runs may take several minutes.</p>";
    try {
      const r = await fetch("/api/test", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Aura-Token": token },
        body: JSON.stringify(body),
      });
      const a = await r.json();
      if (!r.ok) throw Error(a.error || "Could not evaluate the dataset.");
      showOutput(a, body.engine);
      if (innerWidth < 831) $("outcome").scrollIntoView({ block: "start" });
    } catch (err) {
      clearOutput();
      $("form-error").textContent =
        err instanceof TypeError
          ? "The local app is unavailable. Restart the app and reload this page."
          : err.message;
    } finally {
      state.active = false;
      $("run").textContent = "Run local evaluation →";
      $("csv-form")
        .querySelectorAll("input,select,button")
        .forEach((b) => (b.disabled = false));
    }
  };
}
setupCSV();
resetTrace();
tab("results");
window.addEventListener("resize", () => {
  if (state.tab === "results") chart();
});
