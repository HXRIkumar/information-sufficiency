# Information Sufficiency

**When should an AI ask for more information before it prepares a table for machine learning?**

This research prototype tests whether seeing a rounded training summary helps a model choose how to encode a category or fill a missing value. You can replay the recorded study offline or try a new labeled CSV locally. No API key is needed.

[Guide brief · 2 pages](docs/briefs/Information-Sufficiency-Guide.pdf) · [Team walkthrough · 1 page](docs/briefs/Information-Sufficiency-Team.pdf) · [Meeting notes](docs/lab/MEETING.md) · [Research draft](docs/lab/PAPER.md) · [Replication](docs/lab/REPRODUCE.md)

**Fastest start** — download the project ZIP from GitHub, extract it, then double-click [Information-Sufficiency.html](Information-Sufficiency.html). The offline viewer needs no installation. For a new evaluation, use the launcher described below.

## Measured results

We used 30 OpenML datasets in the pilot. Seventeen were assigned to development, thirteen to evaluation. Nine evaluation datasets in eight groups had the tasks for the primary analysis. We then froze the decision policies and tested twelve additional UCI sources. Each collection has a different composition. We report them separately.

| Qwen3 4B · single-column test | OpenML pilot | UCI follow-up |
|---|---:|---:|
| Summaries used | 72 of 384 | 84 of 426 |
| Simple defaults | 73.129% | 69.196% |
| Uniform inspection | 73.121% | 69.158% |
| Learned inspection | 73.088% | 69.168% |
| Learned minus uniform | −0.0323 pp | +0.0102 pp |
| Descriptive 95% group bootstrap interval | −0.0612 to −0.0050 pp | −0.0165 to +0.0346 pp |

Scores are the balanced accuracy of the resulting classifiers. The differences use unrounded scores in percentage points. The learned policy did not consistently outperform uniform selection or simple defaults. The two studies used 45,704 and 19,557 sampled rows respectively.

**What the negative result tells us.** In 24 of 54 pilot batches and 24 of 72 UCI batches, all initial requests looked identical. We enumerated every allowed subset for the full pipeline, averaged over tied priorities and compared with an extra catalogue flag. An additional supervised search spent 5,238 inner classifier fits. It scored 72.790% and 69.181% on whole pipelines, compared with 73.129% and 69.196% for defaults.

A second analysis asks when one action could have worked for every field with the same hints. At a 0.5-point tolerance the retrospective minimum misses were 33 of 384 and 35 of 426, respectively. Richer profiles dramatically reduced these counts, but random splits into groups of the same sizes did nearly as well. See the [method, evidence and limitations](docs/lab/PAPER.md). None of the exploratory comparisons establishes originality, production safety or acceptance for publication.

**How reliable is the answer key?** We tried three options for each column. In 257 of 384 pilot cases and 275 of 426 UCI cases, two or more choices came within half a percentage point of the best observed score. That margin was chosen for exploration. A single winning label would hide how often alternatives performed similarly. See the [split-by-split check](docs/lab/PAPER.md#how-often-is-the-oracle-unambiguous).

## Run the demo

1. Extract the entire project. Open **Information-Sufficiency.html** in a browser to use Results, Decisions, Validation, UCI check, Demos and Methods offline. Recorded examples are clearly labeled. No Python or internet connection is required for this file.
2. For new runs, open **Start Information Sufficiency.command** on macOS or **Start Information Sufficiency.cmd** on Windows. Linux users can run `bash "Start Information Sufficiency.command"`. Keep the terminal open during use. Press Ctrl+C to stop. If the browser does not appear, use the local address printed in that window.
3. Select **Test a CSV → Penguins → Run local evaluation**. Try **Phishing** next. Its 30 indicator fields are predefined as categorical and no live websites are accessed. Try the option to inspect only when predicted gains are positive.
4. Open a column to see its first choice, permitted summary and fallback reason. Save a decision log if needed. To export data, expand **Optional train and test download**, choose a recipe and run. Keep the numerical matrices private.

The first live installation on another machine requires [uv](https://docs.astral.sh/uv/) or Python 3.11 or newer and internet access to install dependencies. Python 3.12 and the checked-in lockfile match the reference environment. An existing working installation and local models are reused. The optional MLX models require Apple silicon and separate downloads. Every platform can use the CPU baseline and replay all saved models. No API key is needed for the lab.

### Terminal setup

From this folder, with uv installed, run the following. The inexact flag preserves optional packages already installed in this environment.

```sh
uv sync --frozen --inexact --python 3.12 --extra web
uv run --no-sync sufficiency check
uv run --no-sync sufficiency verify
uv run --no-sync sufficiency serve --open
```

To use a pre-existing Python environment instead, install `python -m pip install ".[web]"` and use `python -m aura_proto.lab.cli` in place of `uv run --no-sync sufficiency`. The pip route resolves compatible versions and may differ from the lockfile. On macOS the command file can also be launched with `bash "Start Information Sufficiency.command"` from the project folder. Use `--port 8766` if the manual server port is occupied.

### Demo for a guide meeting

On **Validation**, choose the primary scope and Qwen3 4B. Leave Bank marketing, Logistic regression and Fold 1 selected. Pick the first card, start over and pick the second. The same transformation on two different columns changed held-out balanced accuracy in opposite directions. The demo replays measured classifier fits. All 7,176 selectable combinations across the four decision models have a recorded score.

The new **information sufficiency** section lets you vary the gap from the best observed action. Compare schema-only hints, one extra flag and full rounded profiles with arbitrary groupings of the same sizes. These comparisons deliberately use hindsight. The UCI panel repeats the check on the additional datasets.

## Use your own classification table

Use a non-sensitive, UTF-8 comma-separated file with a unique header, 60–3,000 rows, 2–40 columns including the target and at most 4 MB. Choose a target with 2–10 classes, at least six rows each, no blanks, and representation in both sides of the split. Empty cells and standalone question marks denote missing data. Exclude IDs, post-outcome fields, target proxies and free text. Mark numeric category codes as categorical. The live app checks training data for exact label copies, including one-to-one recodings. Review the named column position if it stops a run. A legitimate feature can also perfectly predict a small training set. Automatic screening can miss indirect leakage. For time-ordered data or repeated people, use a separate time- or entity-aware design.

```sh
uv run --no-sync sufficiency apply src/aura_proto/lab/examples/penguins.csv --target species --model lr --budget 0.25
uv run --no-sync sufficiency apply src/aura_proto/lab/examples/penguins.csv --target species --positive-only --recipe selective --matrices private-example.zip
```

Optionally select **Compare with supervised search**. This costs three additional inner training folds and tries every alternative using labeled training rows. It does not alter the original router. The output reports the number of extra fits. On the command line, use the following example.

```sh
uv run --no-sync sufficiency apply src/aura_proto/lab/examples/penguins.csv --target species --supervised --recipe supervised --matrices private-search.zip
```

A JSON file supplied to `--tasks` maps column names to `auto`, `ignore`, `encoding`, `imputation` or `transform`. Decisions use the extended scope models. Detailed logs contain column names and rounded summaries. The app uses a single stratified split with exact predictor duplicates grouped. All policies use the same rows. Repeated tests on this single split cannot establish generalization.

### What the budget limits

A batch is one dataset, fold and downstream classifier. The standard router uses floor(number of requests × budget) additional column summaries. The optional stopping rule may use fewer. **The local data loader and scorer process full rows.** The router and language models receive a closed task, classifier, allowed header hint and, only when selected in a live run, a coarse profile. They receive no raw cell values or targets. The paired benchmark separately records *both* views to score possible policies. The research result concerns modeled summary access. It supplies no formal privacy or anonymization guarantee.

The server listens on loopback only. It permits one local evaluation at a time, checks origin and a session token, and does not store uploaded CSV files. The optional local LLM uses a temporary cache of hashed prompts and numerical votes. The displayed cost counts logical model passes before caching. Model weights, public ARFF downloads and caches are excluded from the shared ZIP. The [two packaged public CSV examples](src/aura_proto/lab/examples/README.md) have separate data licenses.

## Verify and reproduce

For a fast, independent arithmetic check of the extracted package, run `python -I -S scripts/audit_release.py` using Python 3.11 or newer. It verifies the distribution hashes, reconstructs the original 25% ranking and computes the expected uniform score directly from both decision CSVs. This path requires only the Python standard library. Use `--scores-only` while editing your own copy to replay scores without checking the original distribution manifest.

- [The external protocol](docs/lab/HOLDOUT.md), [catalogue experiment](docs/lab/METADATA.md) and [source register](docs/lab/UCI.md) separate follow-ups from the first pilot. [Two reviewer packets](docs/lab/review/README.md) are prepared for human review. No human ratings are supplied.

- [Replication instructions](docs/lab/REPRODUCE.md) cover reanalysis without any model download, all-source execution on Apple silicon and integrity checks.
- [Pilot plan](docs/lab/PILOT_PLAN.md) and [source register](docs/lab/SOURCES.md) give the original rules and dataset links. [Additional family](docs/lab/REPLICATION.md), [whole pipelines and header shifts](docs/lab/FOLLOW_UP.md), [tie diagnostics](docs/lab/DIAGNOSTICS.md), [abstention and transfer](docs/lab/SELECTIVE.md) and [early stopping](docs/lab/STOPPING.md) document follow-ups.
- [Results](results/README.md) explains the decision-level records and what can be added together. The numerical tables are in `results/pilot/`. The web interface is in `src/aura_proto/lab/site/`. Offline tests are under `tests/lab/`.
- This work extends the earlier synthetic study. The [original July README](docs/lab/JULY_README.md) is a historical snapshot whose paths refer to the project root. The original code, design packets and API gates remain separate. The [scope changes](docs/lab/SCOPE.md) list the proposed revisions for guide approval. Do not use the historical synthetic claims to describe this public pilot.

## About the repository

This is a standalone continuation of the supplied July research instrument. The public-facing project is **Information Sufficiency**. The internal Python module `aura_proto`, the original `aura` command alias, environment variable names, and frozen protocols are retained for reproducibility. Local model weights, full raw datasets, run caches, secrets and private outputs are excluded. The included [data examples and their licenses](src/aura_proto/lab/examples/README.md) are separate from the MIT-licensed software.

## Development

```sh
uv sync --frozen --inexact --python 3.12 --extra dev
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync python -m pytest -o addopts='' -q
```

Leave RUN_LIVE and OPENAI_API_KEY unset for local tests. The historical external-API test should skip. The public lab does not require that API.

### Maintaining the release

The numerical record checks and the complete distribution manifest serve different purposes. After reviewing and staging an intentional change, run `python scripts/write_manifest.py` and stage `SHA256SUMS`. This updates the packaged file hashes. It cannot repair or certify altered research measurements. Use fresh result locations and retain prior measurements for any changed experiment.

The [guide document](docs/briefs/Information-Sufficiency-Guide.docx) and [team document](docs/briefs/Information-Sufficiency-Team.docx) are editable. Preserve the originals if you want to rerun the package audit unchanged.
