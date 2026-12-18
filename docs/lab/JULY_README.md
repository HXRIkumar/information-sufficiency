# aura-proto

**AURA information-sufficiency study — research instrument.**

When an AI agent prepares a data table for machine learning, some choices can be
made from the column names and descriptions alone, while others are only safe
after actually looking at the data. This project measures whether a large
language model knows the difference: we generate synthetic datasets with known
correct preprocessing answers, show the model progressively less information
about each dataset, and check — against a model-trained ground-truth "oracle" —
when its decisions stop being right, whether it falls back on misleading
assumptions, and whether its confidence reflects any of this. It is a scientific
instrument, **not** a product: no service, UI, database, or deployment.

## Current state (2026-07)

| Milestone | Status |
|---|---|
| Instrument (phases 1–5: data, representations, oracle, agent, engine, stats) | ✅ built, tested, frozen where marked |
| **Pilot study** (live, 2026-07-02) | ✅ executed — see [`docs/Pilot_Report_v1.md`](docs/Pilot_Report_v1.md) |
| **Confirmatory study** (live, pre-registered, 2026-07-03) | ✅ executed, results accepted as final — see [`docs/Confirmatory_Report_v1.md`](docs/Confirmatory_Report_v1.md) |
| **Phase 6 design** ([`docs/decisions/Phase6_Design_v1.md`](docs/decisions/Phase6_Design_v1.md)) | ✅ ratified |
| Next live step | **Measured Prior Manifest** (the one-time, frozen prior-elicitation step; gated on its own signed budget authorization) |

Scientific results are deliberately **not** summarized here — read the two
reports above. For the always-current map of documents, decisions, and open
questions, start at [`docs/PROJECT_INDEX.md`](docs/PROJECT_INDEX.md) and
[`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).

## Quickstart (offline — no API key needed)

```bash
python -m pip install -e ".[dev]"   # Python >= 3.11
ruff check . && ruff format --check .
pytest                              # ~4-5 min: the oracle tests train real models
```

The full suite is green with **no key and no network**: live-API tests skip
unless both `OPENAI_API_KEY` and `RUN_LIVE` are set. For live work, copy
`.env.example` to `.env` and paste your key (`.env` is gitignored; the key is
read only from the environment and never written anywhere). Note: the
`.env.example` model default is a convenience — each executed study pinned its
model by signed authorization (both studies used `gpt-4o-mini-2024-07-18`).

## Repository layout

```
src/aura_proto/
  common/           schemas, seeds, hashing, append-only record store, provenance
  datasets/         dataset manager + seeded synthetic generators (planted truth)
  instances/        frozen decision-type registry (A_t) + instance enumeration
  representation/   the L0–L4 information ladder renderer (what the agent sees)
  oracle/           TRUTH SIDE: leakage-guarded downstream oracle, τ band, OD-1 two views
  labeling/         TRUTH SIDE: regime/conflict labels, independent of any agent
  confirmatory/     TRUTH SIDE: confirmatory cell families + offline D4 verification
  agents/           MEASUREMENT SIDE: adapter contract, robust parser, OpenAI adapter
  pilot/            MEASUREMENT SIDE: elicitation runner, self-consistency, the
                    read-only oracle-agent join, descriptive metrics
  evaluation/       neutral experiment engine: authorization gates, budget hard-caps,
                    the executed live-run entrypoints (`--plan` for cost pre-flight)
  stats/            the pre-registered confirmatory analysis (McNemar/Holm/Wald)
  features/ predictor/   Phase 6 placeholders (regime predictor, Q13)
docs/               frozen specs, decision packets, reports, living trackers
tests/              mirrors src/; includes the independence guard
runs/               experiment artifacts (gitignored — local only; SHA-256 manifests)
```

**The load-bearing invariant:** the truth side may never import the measurement
side, and vice versa — they meet only as immutable records at the join. This is
enforced by `tests/test_independence_guard.py` in CI, not by convention.

## Where the truth lives

- **Frozen specifications** (the science; code follows, never redesigns):
  `docs/Research_Specification_v1.md`, `Methodology_Specification_v1.md`,
  `Experiment_Specification_v1.md`, `Research_Decisions_v1.md`,
  `Prototype_Design_v1.md`, `Oracle_Design_v1.md`.
- **Decision packets & amendments**: `docs/decisions/` — versioned, signed
  ratification packets (OD-1 and its harness, pilot and confirmatory design
  packets, Phase 6 design) with a changelog in `docs/decisions/README.md`.
- **Living trackers**: `docs/questions.md` (every open/resolved question),
  `docs/checkpoints.md` (the de-facto changelog), `docs/assumptions.md`,
  `docs/future_notes.md`.

## Governance

Anything that **spends money or makes a scientific claim requires the Lead
Investigator's signature** on a ratification packet first — thresholds, model
pins, and hard budget caps are fixed before data is seen, and the gates are
enforced *in code*: live entrypoints refuse to run without a cleared
authorization, and a budget guard blocks every API call at the signed cap.
Analyses are pre-registered; nulls are reported in full; deviations must be
documented. Engineers extending this repo: read `docs/PROJECT_INDEX.md` first,
and treat any module or document marked frozen as append-only.
