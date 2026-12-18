# Reproducing the public pilot

Use the project root as the working directory. The examples assume the virtual environment described in the [README](../../README.md). Replace `sufficiency` with `uv run --no-sync sufficiency` if it is not on your PATH.

## Path 1 · Reanalyse the recorded experiment

```sh
python -I -S scripts/audit_release.py
sufficiency check
sufficiency verify
sufficiency summarize --root results/records --out runs/recomputed
python scripts/compare_reports.py results/pilot runs/recomputed
sufficiency diagnose --report runs/recomputed --out runs/new-diagnostics
sufficiency metadata --out runs/flag-replay.json
python -m aura_proto.lab.external_report --check --folder results/external
```

The supplied records contain paired choices, permitted profiles, model costs and measured candidate scores. No LLM, download, original row or API is needed for these commands. The independent Python script checks the package SHA-256 manifest and reconstructs the single-column scores using only the CSVs. This needs Python 3.11+ with no packages. `sufficiency check` validates the pilot files. `sufficiency verify` joins model choices and held-out scores, checks the pipeline counts, examples, extra flag analysis and UCI tables. The summarizer refits the routers and portable model on the original development data. The comparison permits only small floating-point differences. The final three commands recompute diagnostics, the catalogue flag comparison and the UCI report from archived records. Recalculation is a check of the published analysis, not a fresh experiment.

Use a new output path for each changed analysis. A report is guarded by a local manifest, and each measurement has an embedded checksum. The checks detect accidental edits. They are not signatures or proof of external registration. Source files used in the recorded experiment must retain their original line endings. If you change measurement code, rerun that measurement with a new root. Keep this evidence copy intact.

## Path 2 · Refit the downstream models

```sh
sufficiency catalog
sufficiency fetch
python scripts/check_splits.py
sufficiency run scores --root runs/new
sufficiency compose --report results/pilot --out runs/new-composed
```

Only `fetch` accesses OpenML. It verifies every source against the pinned SHA-256. If a URL expires, verify upstream provenance and byte identity before replacing the cache. The scoring pass is resumable by dataset. A small check can use `sufficiency fetch --ids 61` and `sufficiency run scores --ids 61 --root runs/smoke`. A full report requires all sources.

Composition uses recorded model answers for the exact same requests and a fresh execution of the portable model. The gate recomputes the permitted summaries from the training rows, verifies actions and token costs, then fits complete pipelines. Exact random selection enumerates all subsets with the same inspection count. Identical plans are scored once and weighted by their multiplicities. This is an implementation check on known data.

For the recorded release, a second local process precomputed independent evaluation sources in reverse order while the main composition pass ran. The optional `scripts/precompute_pipelines.py` uses the same fold checks and scoring function. It adds a producer hash to these batch records. Running the single composition command is sufficient to reproduce the numerical comparisons. The extra process changes scheduling only.

## Path 3 · Rerun model inference

Use an Apple silicon Mac with sufficient disk and memory. Review the individual model licenses and [hash-pinned model lists](../../src/aura_proto/lab/models.json) including the [extra family](../../src/aura_proto/lab/replication.json). The three optional downloads total about 4 GB. Public network access is needed for package installation and the three explicit model download commands. Local model inference uses no cloud credentials.

```sh
uv sync --frozen --inexact --python 3.12 --extra local --extra web
sufficiency model large
sufficiency model small
sufficiency model granite
sufficiency run large --root runs/new
sufficiency run small --root runs/new
sufficiency run granite --root runs/new
sufficiency summarize --root runs/new --out runs/fresh/pilot
sufficiency diagnose --report runs/fresh/pilot --out runs/fresh/diagnostics --stress portable large small granite
sufficiency compose --report runs/fresh/pilot --out runs/fresh/composed
sufficiency demo --report runs/fresh/pilot --out runs/fresh/demos --agents portable large small granite
sufficiency metadata --report runs/fresh/pilot --root runs/new --composed runs/fresh/composed --out runs/fresh/diagnostics/metadata.json
sufficiency viewer --report runs/fresh/pilot --out runs/fresh/Viewer.html
sufficiency serve --allow-mlx --report runs/fresh/pilot --open
```

Run Path 2’s fetch and scores steps before Path 3. A smoke test may use a new root and `--ids 61`. Never use an existing answer cache to claim fresh inference. Inputs are memoized by model revision and templated token sequence, so repeated prompts avoid redundant local passes. The tests compare reported logical costs with the requests a given policy would make without caching. A new hardware or software environment can change next-token probabilities, runtimes and borderline decisions. Compare regenerated case IDs, ranks and outcomes before claiming replication. A new inference run will have different timing metadata, so the strict recorded-report comparator is intended for Path 1.

## Path 4 · Refit the external checks

The follow-up deliberately uses the fixed published OpenML pilot and catalogue weights. Keep those original files under `results/`. The modules below verify their hashes. No holdout label enters the router fit. To validate the frozen report using only records, use Path 1 instead.

```sh
python -m aura_proto.lab.external_collect fetch
python -m aura_proto.lab.external_collect audit
python -m aura_proto.lab.external_scores
python -m aura_proto.lab.external_collect portable
python -m aura_proto.lab.external_collect large
python -m aura_proto.lab.external_collect small
python -m aura_proto.lab.external_collect granite
python -m aura_proto.lab.external_compose
python -m aura_proto.lab.external_report
python -m aura_proto.lab.external_report --check
```

Only the explicit fetch reads files from UCI. Each download must match its recorded size and hash. Source files stay in `.uci-data/`. Only the three LLM collection commands need the optional Apple silicon packages and local models from Path 3. The external loss records, answers, full action plans and tables are written under `runs/external/`. Caches use `runs/external-cache/`. For independent inference repeats, set a new `--cache` directory for each trial and choose matching new `--out` and `--folder` locations. Commands reuse previously verified source files on resume. The report writer refuses to replace prior tables. The release ran the optional composition `--ids` subsets as sources became available, then verified the full set.

For fresh OpenML and UCI studies using different weights, create a new protocol and output folder. Do not edit stored evidence or silently bind a new pilot to this holdout.

## Path 5 · Check the supplementary analyses

```sh
python -m aura_proto.lab.reference_report --folder results/references --check
python -m aura_proto.lab.sufficiency --out results/diagnostics/sufficiency.json --check
python -m aura_proto.lab.oracle_stability --out results/diagnostics/oracle-stability.json --check
python -m aura_proto.lab.partition --out results/diagnostics/partition.json --check
```

These commands require only the installed CPU dependencies and saved measurements. The last control reads the fixed sufficiency report. The [oracle check](ORACLE_STABILITY.md) joins every candidate score to the independent inner selection for the same field. The single `sufficiency verify` command also runs all four checks. For a fresh supervised run after downloading the hash-matched OpenML and UCI files, run the following from the project root. The program trains on the inner training rows and compares against the stored outer split identifiers, per-action scores and sampling rules. It halts on a discrepancy.

```sh
python -m aura_proto.lab.inner_run --out runs/supervised
python -m aura_proto.lab.reference_report --folder runs/supervised
python -m aura_proto.lab.reference_report --folder runs/supervised --check
```

Read [the supervised and pipeline plans](REFERENCES_PLAN.md), [the consistency conditions](SUFFICIENCY_PLAN.md) and [the random grouping control](PARTITION_CONTROL.md). These are explorations on existing outcomes.

## Browser QA

With Playwright for Python and Chrome available, run `python scripts/browser_smoke.py Information-Sufficiency.html`. To test uploads and exports, start the local app in another terminal and run `python scripts/browser_smoke.py http://127.0.0.1:8765/` using its actual port. Add `--screens runs/browser/` for screenshots. These optional checks use public examples and generated test rows. They cover five widths and guard against external page requests.

For a full offline exercise replay, run `python scripts/check_exercise.py`. It compares all 7,176 available subset selections with the measured plan records, allowing the displayed three-decimal rounding. This check also requires Playwright and Chrome.

## Interpretation limits

This internal plan has no external registration or guide sign-off. The study compares chosen actions using observed held-out utility. Empirical maxima are optimistic reference values. The sample includes older and derived data. Model familiarity and unobserved entity overlap remain possible. Bootstrap intervals describe variation over a small set of held-out source groups with policies fixed. Do not interpret them as correction for all exploratory analyses, training uncertainty or temporal drift. Never count folds, prompt rotations, multiple agents or the two overlapping scopes as independent datasets.
