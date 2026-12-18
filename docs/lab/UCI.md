# External UCI source register

The [analysis plan](HOLDOUT.md) was recorded after the pilot and before measuring UCI outcomes. This is a purposeful follow-up on separate source tables, without external registration or independent human adjudication. The [machine-readable register](../../src/aura_proto/lab/holdout.json) records every input, its assigned role, the expected download size, public CSV link and SHA-256. Unlisted fields are excluded.

## Sources and selection

Open a source title for its UCI documentation, authors, citation and license. The linked identifier records the dataset or associated study referenced by UCI. It does not always identify the particular processed CSV. The records report sampled row counts after any entity restriction. The two task counts indicate encoding and numerical imputation fields, respectively.

| UCI source | Rows available | Eligible | Used | E / I | Minimum held-out class | Source or paper |
|---|---:|---:|---:|---:|---:|---|
| [46 · Hepatitis](https://archive.ics.uci.edu/dataset/46/hepatitis) | 155 | 155 | 155 | 0 / 5 | 10 | [DOI](https://doi.org/10.24432/C5Q59J) |
| [89 · Solar Flare](https://archive.ics.uci.edu/dataset/89/solar+flare) | 1,389 | 1,389 | 1,389 | 6 / 0 | 72 | [DOI](https://doi.org/10.24432/C5530G) |
| [161 · Mammographic Mass](https://archive.ics.uci.edu/dataset/161/mammographic+mass) | 961 | 961 | 961 | 3 / 1 | 148 | [DOI](https://doi.org/10.24432/C53K6Z) |
| [296 · Diabetes 130-US Hospitals for Years 1999-2008](https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008) | 101,766 | 71,518 | 3,000 | 6 / 0 | 84 | [DOI](https://doi.org/10.24432/C5230J) |
| [336 · Chronic Kidney Disease](https://archive.ics.uci.edu/dataset/336/chronic+kidney+disease) | 400 | 400 | 400 | 2 / 6 | 50 | [DOI](https://doi.org/10.24432/C5G020) |
| [468 · Online Shoppers Purchasing Intention Dataset](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset) | 12,330 | 12,330 | 3,000 | 6 / 0 | 154 | [DOI](https://doi.org/10.24432/C5F88Q) |
| [529 · Early Stage Diabetes Risk Prediction](https://archive.ics.uci.edu/dataset/529/early+stage+diabetes+risk+prediction+dataset) | 520 | 520 | 520 | 6 / 0 | 66 | [DOI](https://doi.org/10.24432/C5VG8H) |
| [563 · Iranian Churn](https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset) | 3,150 | 3,150 | 3,000 | 4 / 0 | 155 | [DOI](https://doi.org/10.24432/C5JW3Z) |
| [697 · Predict Students' Dropout and Academic Success](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success) | 4,424 | 4,424 | 3,000 | 6 / 0 | 178 | [DOI](https://doi.org/10.24432/C5MC89) |
| [878 · Cirrhosis Patient Survival Prediction](https://archive.ics.uci.edu/dataset/878/cirrhosis+patient+survival+prediction+dataset-1) | 418 | 418 | 418 | 2 / 6 | 8 | [DOI](https://doi.org/10.24432/C5R02G) |
| [936 · National Poll on Healthy Aging (NPHA)](https://archive.ics.uci.edu/dataset/936/national+poll+on+healthy+aging+%28npha%29) | 714 | 714 | 714 | 6 / 0 | 43 | [DOI](https://doi.org/10.3886/ICPSR37305.v1) |
| [967 · PhiUSIIL Phishing URL (Website)](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset) | 235,795 | 219,103 | 3,000 | 6 / 0 | 399 | [DOI](https://doi.org/10.1016/j.cose.2023.103545) |

These 12 sources supplied 19,557 sampled rows. The 71 nominated fields generated 426 distinct field, fold and classifier cases. Sample indices are summarized by a digest, without raw patient records, site addresses, descriptions or labels. The term “new” means unused by this project's fitted policy. Pretraining of a language model may include older public benchmarks.

## What the model is asked to decide

The downstream classifier receives all retained columns. Only nominated fields are candidates for intervention. All other features use the reference recipe. The decision model receives an allowlisted task, classifier, header hint and, when collected, a limited training profile. The external protocol does not use the table name or these human descriptions to make a decision.

### 46 · Hepatitis records

Target field `Class`. Use numeric measurements with missing values. Exclude histology.

- **Imputation** · `Bilirubin` (6 missing), `Alk Phosphate` (29 missing), `Sgot` (4 missing), `Albumin` (16 missing), `Protime` (67 missing)
- **Fixed numeric** · `Age`
- **Fixed categorical** · `Sex`, `Steroid`, `Antivirals`, `Fatigue`, `Malaise`, `Anorexia`, `Liver Big`, `Liver Firm`, `Spleen Palpable`, `Spiders`, `Ascites`, `Varices`

### 89 · Solar activity

Target field `common flares`. Classify any common flare against none. Exclude both other flare outcomes. Random folds do not test future forecasting.

- **Encoding** · `modified Zurich class`, `largest spot size`, `spot distribution`, `activity`, `evolution`, `previous 24 hour flare activity`
- **Fixed categorical** · `historically-complex`, `became complex on this pass`, `area`, `area of largest spot`

### 161 · Mammography records

Target field `Severity`. Exclude the assessment score BI-RADS. Retain the observed feature missingness.

- **Encoding** · `Shape`, `Margin`, `Density`
- **Imputation** · `Age` (5 missing)

### 296 · Hospital readmissions

Target field `readmitted`. Keep one record per patient. Use intake fields and prior utilization. Omit encounter ID, discharge codes, hospital course and treatment features.

- **Encoding** · `race`, `gender`, `age`, `admission_type_id`, `admission_source_id`, `medical_specialty`
- **Fixed numeric** · `number_outpatient`, `number_emergency`, `number_inpatient`
- **Entity handling** · Removed 30,248 repeated records using `patient_nbr` before sampling. This field is excluded from both models.

### 336 · Kidney records

Target field `class`. Use two cell appearance fields and six measurements with natural missingness. Keep clinical context at default settings.

- **Encoding** · `rbc`, `pc`
- **Imputation** · `age` (9 missing), `bp` (12 missing), `bgr` (44 missing), `sc` (17 missing), `hemo` (52 missing), `rbcc` (131 missing)
- **Fixed categorical** · `pcc`, `ba`, `htn`, `dm`, `cad`, `appet`, `pe`, `ane`

### 468 · Online shopping

Target field `Revenue`. Limit input to visitor, calendar and device context. Omit page value, browsing behavior, duration and exit aggregates.

- **Encoding** · `Month`, `OperatingSystems`, `Browser`, `Region`, `TrafficType`, `VisitorType`
- **Fixed numeric** · `SpecialDay`
- **Fixed categorical** · `Weekend`

### 529 · Symptom questionnaire

Target field `class`. Six binary symptom requests. This is a test of preprocessing, without any diagnostic use.

- **Encoding** · `polyuria`, `polydipsia`, `sudden_weight_loss`, `weakness`, `polyphagia`, `visual_blurring`
- **Fixed numeric** · `age`
- **Fixed categorical** · `gender`, `itching`, `irritability`, `delayed_healing`, `partial_paresis`, `muscle_stiffness`, `alopecia`, `obesity`

### 563 · Telecom subscriptions

Target field `Churn`. Treat charge bands as categorical. Exclude status, customer value and the redundant age column.

- **Encoding** · `Complains`, `Charge  Amount`, `Age Group`, `Tariff Plan`
- **Fixed numeric** · `Call  Failure`, `Subscription  Length`, `Seconds of Use`, `Frequency of use`, `Frequency of SMS`, `Distinct Called Numbers`

### 697 · University enrollment

Target field `Target`. Only entry information. Exclude semester results, fee status and fields collected after enrollment.

- **Encoding** · `Application mode`, `Course`, `Daytime/evening attendance`, `Previous qualification`, `Displaced`, `International`
- **Fixed numeric** · `Age at enrollment`, `Application order`, `Admission grade`, `Previous qualification (grade)`

### 878 · Cirrhosis records

Target field `Status`. Classify the recorded status. Exclude ID, follow-up time and staging. Status includes censoring. This does not estimate survival probability.

- **Encoding** · `Sex`, `Edema`
- **Imputation** · `Cholesterol` (134 missing), `Copper` (108 missing), `Alk_Phos` (106 missing), `SGOT` (106 missing), `Tryglicerides` (136 missing), `Platelets` (11 missing)
- **Fixed numeric** · `Age`, `Albumin`, `Bilirubin`
- **Fixed categorical** · `Drug`, `Ascites`, `Hepatomegaly`, `Spiders`

### 936 · Aging survey

Target field `Number_of_Doctors_Visited`. Use six coded questionnaire fields and the sleep indicators. Age is constant. Keep coded nonresponses as distinct categories.

- **Encoding** · `Physical_Health`, `Mental_Health`, `Dental_Health`, `Employment`, `Trouble_Sleeping`, `Prescription_Sleep_Medication`
- **Fixed categorical** · `Stress_Keeps_Patient_from_Sleeping`, `Medication_Keeps_Patient_from_Sleeping`, `Pain_Keeps_Patient_from_Sleeping`, `Bathroom_Needs_Keeps_Patient_from_Sleeping`, `Uknown_Keeps_Patient_from_Sleeping`

### 967 · Phishing indicators II

Target field `label`. One record per normalized host. Keep only historical measurements. Omit URLs, filenames, titles and corpus-derived similarity or probability scores. No website visits.

- **Encoding** · `TLD`, `IsDomainIP`, `HasObfuscation`, `IsHTTPS`, `HasTitle`, `HasFavicon`
- **Fixed numeric** · `URLLength`, `DomainLength`, `NoOfSubDomain`
- **Entity handling** · Removed 16,692 repeated records using `Domain` before sampling. This field is excluded from both models.

## Limits and reuse

The measurements have no clinical, screening, school-placement or operational threat-detection purpose. No data collection from live websites is part of the study. In the two entity-filtered datasets the first record refers to file order. Host normalization leaves potential links across owners, subdomains and templates. Several datasets are historical and do not expose complete time or subject metadata.

The full external CSVs are not bundled. Use the [replication guide](REPRODUCE.md) to fetch and verify them. Consult the original licensors before redistribution. Keep any raw data and reviewer notes out of the package.
