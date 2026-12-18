# Overnight Run — End-of-Run Report

**Date:** 2026-06-27 · **Mode:** unattended autonomous
**Entry state:** Phase 2 (Data Foundation) just completed.
**Exit state:** Phase 3 (Information Representation) complete; stopped at the
Phase 4 checkpoint.

---

## 1. Executive summary

Continued autonomously from the completed Phase 2 into **Phase 3 — Information
Representation (Roadmap C3 + C4)** and implemented it fully: a deterministic
representation builder that renders the agent-facing view `R_ℓ(d)` at every
information level `L0..L4`, plus the level metadata that marks the evidence
boundary and the primary/secondary split. Work then **stopped at the natural
architectural checkpoint before Phase 4 (Oracle)**, which requires research
decisions (pilot-set τ parameters, downstream model family/metric) and a new heavy
dependency — neither appropriate for unattended execution.

The repository is internally consistent and fully green: `ruff check` ✅,
`ruff format --check` ✅, `pytest` **132 passed** ✅, independence guard ✅. No
frozen specification was modified; no oracle/agent/labeling code was written; the
truth↛measurement invariant is intact. Phase 1 code was not modified at all this
session.

## 2. Modules completed

| Module | File | Roadmap | What it does |
|---|---|---|---|
| Level metadata | `representation/levels.py` | C3/C4 | `LevelSpec` per `L0..L4`: exposes/withholds, schema/rows/stats flags, primary `{L0,L2,L3}` vs secondary `{L1,L4}`, canonical ladder order |
| Representation builder | `representation/builder.py` | C3 (L3,L4) + C4 (L0,L1,L2) | `RepresentationBuilder` / `build_representation` → `Representation`; pure function of `(dataset, feature, level, render_seed)`; numeric/categorical L2 stats + pairwise Pearson relations; deterministic `render_text()` |
| Package API | `representation/__init__.py` | — | Public exports |

## 3. Repository tree changes

```
src/aura_proto/representation/
  __init__.py        (replaced placeholder → public API)
  levels.py          (new)
  builder.py         (new)
tests/representation/
  __init__.py        (new)
  test_levels.py     (new, 6 tests)
  test_builder.py    (new, 27 tests)
  test_instance_integration.py  (new, 2 tests)
docs/
  implementation_decisions.md   (new — engineering decision log)
  future_notes.md               (new — notes for later phases)
  overnight_progress.md         (new — 5-minute session summary)
  overnight_report.md           (new — this file)
README.md            (updated: Sprint-0 status table → phased status; layout)
```

No changes to `common/`, `datasets/`, or `instances/` source this session (Phase 1
untouched; Phase 2 untouched).

## 4. Tests added

35 new tests:
- `test_levels.py` (6) — all levels specced; primary/secondary partition; `is_primary`; ladder order; per-level evidence flags; L0-withholds-nothing / L4-withholds-names.
- `test_builder.py` (27) — per-level determinism + purity (parametrized over all 5 levels ×2); L0 all-rows; L1 bounded + reproducible + seed-sensitive + capped; L2 no-records + stats + relations; **encoded-categorical rendered with numeric stats (no truth-label leak)**; categorical-storage → categorical stats; L3 schema+semantics-no-data; L4 strips names/semantics + identifies feature by index; evidence boundary L0/L2-present-L3-absent; serialization round-trip (×5 levels); unknown-feature error; bad-config rejection; all-missing column.
- `test_instance_integration.py` (2) — every C2 instance renders at every level with the render seed drawn from `SeedRegistry`; rendering reproducible under the same registry.

## 5. Test results

```
ruff check .          → All checks passed!
ruff format --check . → 49 files already formatted
pytest                → 132 passed
independence guard    → 2 passed (truth ↛ measurement intact)
```

## 6. Coverage changes

| Scope | Coverage |
|---|---|
| `representation/builder.py` | 97% |
| `representation/levels.py` | 100% |
| `representation/__init__.py` | 100% |
| **New Phase 3 modules** | **97%** |
| **Whole package** | **98%** |

Uncovered lines are defensive branches (`pragma: no cover` exhaustive guards) and a
couple of rarely-hit formatting paths.

## 7. Refactoring performed

- None to existing code. New code only. (Two minor self-corrections within the new
  builder during development: consolidated the `random` import to module scope, and
  wrapped one long f-string for the line-length limit.)

## 8. Decisions made

Logged in full in `docs/implementation_decisions.md`. The Phase-3 ones:

1. **Renderer uses storage dtype only, never `logical_type`** — prevents leaking the
   planted truth label; encoded categoricals get numeric stats + `n_unique` so the
   distributional signal is still exposed at L0–L2 and absent at L3 (the evidence
   boundary). *Highest-importance decision; change with care.*
2. **L3 omits declared value domains** — none are schema-declared yet; deriving them
   from data would leak distributional evidence. Additive-later (see `future_notes` N2).
3. **L1 default sample size = 10** — configurable placeholder; exact size deferred to
   pilot (Q4).
4. **`Representation` is a re-derivable value object, not a persisted record** — the
   `ElicitationRecord` already stores `level` + `render_seed`.

## 9. Known limitations

- L3 carries name + dtype + semantic but **no declared value domains** (no schema
  field yet) — documented, additive later (N2).
- L1 sample size and the L1/L2 ordering finalization are **pilot-deferred** (Q4).
- Pairwise relations at L2 are **numeric–numeric Pearson only** (cheap, dependency-
  free); categorical associations are not computed (not required by the spec's
  "cheap pairwise relations").
- `render_text()` is a neutral data serialization, **not** a prompt template (prompt
  construction is Phase 5, deliberately out of scope).

## 10. Risks

- **R1 — DC-conflict L3 detectability (⚠️ research, `future_notes` N1).** The planted
  `region_code` semantic may reveal categoricalness at L3, potentially weakening the
  H3 trap. Deliberately not changed overnight; must be validated at the pilot.
- **R2 — Phase 4 leakage safety (engineering).** The oracle's train-fold-only fit and
  its leakage guard (U3/V2) are correctness-critical and should be human-reviewed;
  this is a key reason Phase 4 was not started unattended (N4).
- **R3 — cross-version float determinism (low, N6).** Hashes/stats are deterministic
  within a pinned Python version; bit-for-bit cross-version stability is not
  guaranteed. Environment is captured in provenance.

## 11. Suggested next phase

**Phase 4 — Oracle & Ground-Truth System.** Before starting, resolve (human/research):
1. τ band parameters `(α, δ)` source — pilot (Q3).
2. Downstream model family (Q8) + per-dataset metric.
3. Approve the new dependency (`scikit-learn` + `scipy`, or a deliberately minimal
   hand-rolled learner).
Then build **E-1 (P_ref + train-fold-only application) and its leakage guard (U3)
first**, and review it before any consumer uses oracle output.

(Phase 3's sibling, Phase 4, is the correct next step; Phase 5 needs both. Phase 3
also unblocks the measurement side of Phase 5 once Phase 4 lands.)

## 12. Files requiring manual review

- `docs/future_notes.md` **N1** — the DC-conflict semantic decision (research call).
- `docs/future_notes.md` **N4** — Phase 4 prerequisites: τ params, downstream family,
  and the `scikit-learn`/`scipy` dependency approval.
- `src/aura_proto/representation/builder.py` — confirm the **storage-dtype-only /
  no-`logical_type`** leak-avoidance rule matches intent (decision #1); it is the
  load-bearing correctness choice of this phase.
- `README.md` — confirm the updated phase-status table reads correctly.
