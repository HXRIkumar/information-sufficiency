# Dataset register

Each link points to the source page for citation and reuse terms. The version, URL, target, feature exclusions, task registry and SHA-256 for every ARFF are in [catalog.json](../../src/aura_proto/lab/catalog.json). OpenML labels some data public without specifying a redistribution license. This package omits the full ARFF collection. Review the source terms before redistribution.

The last column counts nominated fields in order of encoding, imputation and numeric transformation. Each field contributes three test folds and two downstream classifiers. A single decision means one column, one fold and one classifier. The same test cases appear for every decision model. The extended scope includes all primary cases. Do not add these analyses together.

## Development sources

| Source | Label | OpenML name | Target | Rows used / available | E / I / T |
|---|---|---|---|---:|---:|
| [3 v1](https://www.openml.org/d/3) | Chess endgames | kr-vs-kp | class | 3,000 / 3,196 | 6 / 0 / 0 |
| [9 v1](https://www.openml.org/d/9) | Auto risk ratings | autos | symboling | 205 / 205 | 6 / 6 / 6 |
| [15 v1](https://www.openml.org/d/15) | Wisconsin cell measurements | breast-w | Class | 699 / 699 | 0 / 1 / 6 |
| [24 v1](https://www.openml.org/d/24) | Mushroom attributes | mushroom | class | 3,000 / 8,124 | 6 / 0 / 0 |
| [29 v1](https://www.openml.org/d/29) | Credit approval | credit-approval | class | 690 / 690 | 6 / 2 / 4 |
| [31 v1](https://www.openml.org/d/31) | German credit | credit-g | class | 1,000 / 1,000 | 6 / 0 / 6 |
| [35 v1](https://www.openml.org/d/35) | Dermatology | dermatology | class | 366 / 366 | 6 / 1 / 0 |
| [38 v1](https://www.openml.org/d/38) | Thyroid screening | sick | Class | 3,000 / 3,772 | 6 / 6 / 0 |
| [50 v1](https://www.openml.org/d/50) | Tic-tac-toe | tic-tac-toe | Class | 958 / 958 | 6 / 0 / 0 |
| [56 v1](https://www.openml.org/d/56) | Congressional votes | vote | Class | 435 / 435 | 6 / 0 / 0 |
| [61 v1](https://www.openml.org/d/61) | Iris | iris | class | 150 / 150 | 0 / 0 / 4 |
| [1590 v2](https://www.openml.org/d/1590) | Census income | adult | class | 3,000 / 48,842 | 6 / 0 / 4 |
| [6332 v2](https://www.openml.org/d/6332) | Printing defects | cylinder-bands | band_type | 540 / 540 | 6 / 6 / 1 |
| [40975 v3](https://www.openml.org/d/40975) | Car evaluation | car | class | 1,728 / 1,728 | 6 / 0 / 0 |
| [40982 v3](https://www.openml.org/d/40982) | Steel surface faults | steel-plates-fault | target | 1,941 / 1,941 | 0 / 0 / 6 |
| [40984 v3](https://www.openml.org/d/40984) | Image segments | segment | class | 2,310 / 2,310 | 0 / 0 / 6 |
| [45036 v4](https://www.openml.org/d/45036) | Credit defaults | default-of-credit-card-clients | y | 3,000 / 13,272 | 1 / 0 / 6 |

## Evaluation sources

| Source | Label | OpenML name | Target | Rows used / available | E / I / T |
|---|---|---|---|---:|---:|
| [2 v1](https://www.openml.org/d/2) | Steel annealing | anneal | class | 898 / 898 | 6 / 0 / 6 |
| [13 v1](https://www.openml.org/d/13) | Recurrence records | breast-cancer | Class | 286 / 286 | 6 / 0 / 0 |
| [23 v1](https://www.openml.org/d/23) | Survey responses | cmc | Contraceptive_method_used | 1,473 / 1,473 | 6 / 0 / 2 |
| [27 v2](https://www.openml.org/d/27) | Equine colic | colic | surgical_lesion | 368 / 368 | 6 / 6 / 0 |
| [41 v1](https://www.openml.org/d/41) | Glass types | glass | Type | 214 / 214 | 0 / 0 / 6 |
| [44 v1](https://www.openml.org/d/44) | Email spam | spambase | class | 3,000 / 4,601 | 0 / 0 / 6 |
| [49 v1](https://www.openml.org/d/49) | Cleveland heart | heart-c | num | 303 / 303 | 6 / 1 / 5 |
| [51 v1](https://www.openml.org/d/51) | Hungarian heart | heart-h | num | 294 / 294 | 6 / 3 / 3 |
| [54 v1](https://www.openml.org/d/54) | Vehicle silhouettes | vehicle | Class | 846 / 846 | 0 / 0 / 6 |
| [1461 v1](https://www.openml.org/d/1461) | Bank marketing | bank-marketing | Class | 3,000 / 45,211 | 6 / 0 / 6 |
| [4534 v1](https://www.openml.org/d/4534) | Phishing indicators | PhishingWebsites | Result | 3,000 / 11,055 | 6 / 0 / 0 |
| [40983 v2](https://www.openml.org/d/40983) | Tree wilt imagery | wilt | class | 3,000 / 4,839 | 0 / 0 / 5 |
| [45035 v2](https://www.openml.org/d/45035) | Albert challenge | albert | class | 3,000 / 58,252 | 6 / 0 / 6 |

## Interpretation

The Cleveland and Hungarian heart tables share a single evaluation group. Some tables are legacy records, games, derived benchmarks or anonymous challenge data. Random folds are a reproducible test of this task, with no guarantee of future performance or independence of unrecorded entities. Some inputs may be post-outcome proxies. Do not use these tables or models for real decisions about people. Retain raw data locally and publish only permitted derived measurements.

The frozen label “Forest cover” in the registry refers to OpenML 40983, Wilt. The user interface uses “Tree wilt imagery” to avoid confusion with the separate Covertype dataset. Sources are joined by ID and digest. The name correction does not affect task construction.

## Field exclusions and known exceptions

- 27 · Equine colic — excluded `outcome`, `surgery`.
- 38 · Thyroid screening — excluded `sick`, `TBG`, `TBG_measured`.
- 38 · Thyroid screening — the fixed registry included age for imputation, but the selected sample had no blanks in this field. Kept as a prespecified low-information case.
- 1461 · Bank marketing — excluded `V12`.
- 1590 · Census income — excluded `fnlwgt`, `education-num`.
- 6332 · Printing defects — excluded `timestamp`, `cylinder_number`, `customer`, `job_number`.
- 40984 · Image segments — excluded `region.centroid.col`, `region.centroid.row`, `region.pixel.count`.

## Application examples

The workbench includes a licensed sample of the public phishing indicators and the Palmer penguins table. [Credits, transformation notes and license links](../../src/aura_proto/lab/examples/README.md) accompany them. The third example loads numerical cultivar data from scikit-learn. Examples illustrate software operation and do not add independent evaluation groups.
