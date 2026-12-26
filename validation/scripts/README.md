# Scripts for the long validations

Validations 29c to 29g take hours. They are cells in `CoMeta.ipynb` and are off
by default (`V29C_RUN = False`, and so on). In Colab you run them by setting
the flag to `True`. These scripts run the same cells headless, so a long run
can be split across processes and pooled afterwards. The notebook is the source
of truth: the scripts run its setup cells, Step 16 and the validation cell,
then call the cell's own functions (`_v29e_worker`, `_v29e_summary`, ...).
They contain no simulation code of their own.

`run_validation.py` replaces the one-off scripts used for the reported runs.
It calls the same functions with the same seeds.

## Requirements

Python with the notebook's packages (numpy, pandas, scipy, scikit-learn, shap,
xgboost, statsmodels, matplotlib, ipywidgets, IPython). Run from any folder.
Set `COMETA_NB` to use a notebook other than `../../CoMeta.ipynb`.

## How to run

The quick Validation 29 (about 10 minutes), on the Curtis example data:

```bash
python run_validation.py v29
```

`--max-features sqrt` (or a fraction) overrides the forest's columns per split
for the run.

Every unit test (Validation 11), with the cells the tests check loaded first
(Steps 8–9, 12, 14, 16, 16b and 19, on the Curtis example data):

```bash
python run_validation.py unit
```

It prints pytest's log and exits with 0 only when every test passes. In Colab,
Validation 11 skips the tests of a step that has not been run in the session,
with the reason in the log and in the banner.

A long validation, split across K processes (here 4), each in its own terminal
or in the background:

```bash
for i in 0 1 2 3; do OMP_NUM_THREADS=1 python run_validation.py v29e worker $i 4 --out runs/ > runs/w$i.log 2>&1 & done
```

Each worker takes every K-th task and appends one JSON line per dataset to
`runs/v29e_w<i>.jsonl`.
- **29e, 29f and 29g:** workers skip any dataset already recorded in any
  worker's file. A stopped run can be restarted with the same command, and a
  spare process can share the remaining datasets. When the same dataset ends
  up in two files, the records are identical, because each record depends
  only on its own seeds. Pooling keeps one.
- **29c and 29d:** workers do not skip finished datasets. Restart them only
  into a fresh `--out` folder.

When all workers are done, pool the records and print the report:

```bash
python run_validation.py v29e pool --out runs/
```

This writes `runs/v29e_pooled.json`. `smoke` (29e–29h) runs one dataset
of each kind on seeds that no reported result uses.

Set `OMP_NUM_THREADS=1` so that the processes do not compete for cores.

## Reproducing a reported run

Each result in `docs/ML_AUDIT.md` (4.1) was made with the notebook at the
commit given below. **Before 1.2.0 the forest tried √p columns per split.** To
repeat a run made before then, check out its commit (recommended) or at least
pass `--max-features sqrt`. Validation 29f sets the value itself for each of
its two arms.

| Validation | What it tests | Datasets | Seeds (data) | Commit of the cell | CPU-hours |
|---|---|---|---|---|---|
| 29c | fewer studies (15, 20, 30) and missing moderators | 6,500 | 300000–346199 (bases 300000, 310000, 320000, 340000 + offsets 0–6000 + replicate); missing pattern + 500000 | `ac770d4` | about 37 |
| 29d | two candidate lead gates | 1,600 | 360000–391199; null simulations + 600000 | `819df63` | about 31 |
| 29e | the calibrated gate's robustness | 3,600 | 400000–462199; missing pattern + 100000; gate's null datasets + 5000 + b | `d25c1ab` | 33.9 |
| 29f | `max_features` 0.5 against √p | 1,000 pairs | 470000–491099; gate's null datasets + 5000 + b | `1a8888a` | 20.9 |
| 29g | drop-one against permutation importance | 800 | 1100000–1111199; dose2's noise + 50000 | `149d0ab` | 6.7 |
| 29h | the What-if interval and the benchmark verdict with the release forest (0.5), paired with 29b and 29c | 4,800 | the data seeds of 29b (296000–296699) and 29c; 40 studies, verdict only: 330000–331199 | (this commit's cell) | about 29 (estimate) |

29h needs the Step 16b, 29b and 29c cells as well; the runner loads them
(29b and 29c only for their definitions).

Wall time is about CPU-hours ÷ processes. A dataset takes 5–20 s without a
moderator effect and 80–110 s when the lead gate has to simulate.

In the reported runs, the following datasets were analysed more than once:
- **29f:** 5 datasets, by a helper process that shared the last datasets.
  Their records were identical apart from run times.
- **29d:** none. Its restart skipped the datasets already done.

## Data for the hand checks

`make_check_data.py` writes two simulated datasets, with 25 and 45 studies,
for the Colab hand checks in `docs/RELEASE_CHECKLIST_1.2.0.md`:

```bash
python make_check_data.py --out checks/
```
