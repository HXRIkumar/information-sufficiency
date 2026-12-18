# Engineering Assumptions

Reversible engineering defaults taken during implementation where the frozen research
documents are silent. Each is **recorded, not a research decision**: it can be changed
without revisiting the methodology, and none of them resolves a deferred research
question (those live in `docs/questions.md`). Each entry states what it assumes, why
it is safe, and how to reverse it.

---

## A-PILOT-1 · Self-consistency uses a separate sampling pass at temperature > 0

- **Where.** `pilot/elicitation.py` (E2); `pilot/runner.py` (`k_samples`).
- **Assumption.** Self-consistency dispersion is measured from a **separate sampling
  pass** of `k` draws, conceptually at `temperature > 0`, while the **decision pass**
  stays single-shot at `temperature = 0` (as in Phase 5A). The two confidence signals
  — verbalized confidence (decision pass) and dispersion (sampling pass) — are stored
  side by side; **no headline signal is chosen.**
- **Why it is safe / reversible.** This is an engineering default for *how* dispersion
  is captured, not *which* signal the study privileges. Offline, sampling is driven by
  an injected adapter (`StubAdapter` for tests; the live adapter would set the
  temperature), so behaviour is deterministic and the assumption is isolated behind
  the `SupportsSampling` protocol + `draw_samples` fallback. The exact dispersion
  estimator (agreement fraction + entropy normalized by `ln(n_parsed)`) is likewise a
  default, swappable in one function.
- **Does NOT decide.** The choice of the **headline confidence signal** (verbalized vs
  self-consistency vs a combination) is **Q9**, pilot-deferred — untouched here.

---

## A-PILOT-2 · The prompt template is frozen across L0/L2/L3

- **Where.** `agents/prompt.py` (reused unchanged); `pilot/runner.py`.
- **Assumption.** The minimal Phase 5A prompt template is held **constant** across the
  primary information levels `{L0, L2, L3}`; only the embedded representation text
  (`R_ℓ(d)`) varies. Thus **the information level is the sole manipulated variable**
  in the pilot elicitation — prompt wording is not co-varied with level.
- **Why it is safe / reversible.** Holding the prompt fixed is exactly what isolates
  the level effect (Methodology v1 §6); prompt variation is a dedicated robustness
  ablation in a later phase (Methodology v1 §16), not part of this measurement. The
  template lives in one function, so a future ablation can vary it without touching
  the runner.
- **Does NOT decide.** Any later prompt-robustness ablation (a separate phase) is out
  of scope and unaffected by this default.
