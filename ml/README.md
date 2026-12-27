# ML track

Runs in parallel with the application phases. Nothing here is downloaded,
trained or evaluated yet.

## Primary dataset: DDXPlus

Fansi Tchango, A., Goel, R., Wen, Z., Martel, J., Ghosn, J. (2022).
*DDXPlus: A New Dataset For Automatic Medical Diagnosis.*
NeurIPS Datasets and Benchmarks Track.

- Repository and documentation: https://github.com/mila-iqia/ddxplus
- Data: https://figshare.com/articles/dataset/DDXPlus_Dataset/20043374
- Licence: CC BY 4.0, attribution required. The dataset card adds a
  research-use condition and states it must not be used for clinical
  decision making.

### What it contains

- 49 pathologies
- 223 evidences, made up of 110 symptoms and 113 antecedents
- Roughly 1.3 million synthetic patient records
- Evidences are binary, categorical or multi-choice, with some organised
  in a hierarchy
- Each record carries socio-demographic data, a ground truth pathology,
  and a ground truth differential diagnosis as conditions with
  probabilities

### Stated limitations

The dataset is synthetic. Its authors state that patients were generated
using a proprietary medical knowledge base and a commercial rule-based
diagnosis system. A model trained on it learns that system's rules, not
clinical reality.

The authors also note the data was built for acute care and is biased
toward high mortality and morbidity pathologies, and that a subset of
diseases was chosen, so the differentials are smaller than a physician's
would be.

These limitations go into the project report before any number does.

## Intended pipeline

```
DDXPlus
  -> preprocessing
  -> feature representation
  -> train / validation / test (official splits kept intact)
  -> baseline classifiers
  -> model comparison
  -> final classifier
  -> probability distribution over conditions
  -> information gain question selection
  -> ranked possible conditions
```

## Evaluation plan

Top-1 and top-3 recovery of the ground truth pathology, plus the overlap
between the ranked output and the ground truth differential. Reported as
retrieval performance on a synthetic benchmark, never as diagnostic
accuracy.

No single headline accuracy number.

Interaction length, measured as average turns to a confident answer,
compared between the fixed question order and the information gain
policy. Entropy per turn plotted for the report.

## What the system must not claim

No claim of clinical diagnostic accuracy, in the interface, the report or
the presentation. See ../docs/ai-safety.md.

## Directory layout

- `data/raw/` downloaded files, gitignored
- `data/processed/` derived splits and encodings, gitignored
- `notebooks/` exploration and experiments, committed
- `src/` reusable loading, feature, training and evaluation code
- `models/` trained artifacts, gitignored
- `reports/` figures and result tables for the project report

## How to run it

```
python ml/src/explore.py   --data-dir ml/data/raw
python ml/src/train.py     --data-dir ml/data/raw
python ml/src/simulate.py  --data-dir ml/data/raw
```

`train.py` makes three choices worth defending in the viva:

1. **Masked copies of training rows.** The model trains on complete records
   but serves on partial ones: whatever has been asked so far. Each training
   row gets a second copy keeping the opening complaint plus a random 20 to
   80 percent of the rest. Without this, a model can look excellent on full
   records and be poor mid-conversation.
2. **Selection on validation, partial evidence.** Four models are compared.
   The one with the best validation top-3 on masked evidence is kept,
   because that is the condition it runs under.
3. **Test used once.** Only the chosen model is scored on the test split.

`simulate.py` holds everything fixed except the question policy and
compares information gain against a fixed frequency order and random
questions, answering each question from the patient's true record.

## Verified so far

The full pipeline (explore, train, simulate, artifact save and load) has
been run on `ml/tests/make_fixture.py`, a fake data set with made-up codes.
That proves the code runs. It proves nothing about performance. No figure
from the fixture may appear in the report, and its output files were
deleted.

## Status

DDXPlus not downloaded. No real model trained. No real results exist yet.
