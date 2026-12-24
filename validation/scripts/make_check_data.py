"""Simulated datasets for the hand checks of Steps 16 and 16b in Colab
(docs/RELEASE_CHECKLIST_1.2.0.md). Pre-calculated effect sizes: load them in
Step 2 as 'Pre-calculated (Effect/SE)' with yi as the effect, vi as the
variance and id as the study.

    python make_check_data.py [--out DIR] [--seed S] [--copy-sd SD]

Writes check_45_studies.csv (45 studies: at or above 40, no small-study
caution or power note) and check_25_studies.csv (25 studies: below 30 and
40, the warning, the cautions and the power note). Both have a 0.4 step in
dose at 5, dose_copy (dose plus normal noise of SD --copy-sd, so strongly
correlated with dose and with no effect of its own), and noise, ph and site
(no effect). Three-level structure as in Validation 29: τ = 0.1 between
studies, σ = 0.05 within, v ~ U(0.005, 0.03).
"""
import argparse, os
import numpy as np
import pandas as pd


def make(n_st, seed, copy_sd):
    rng = np.random.default_rng(seed)
    k = rng.integers(2, 5, n_st)
    g = np.repeat(np.arange(n_st), k)
    n = len(g)
    dose = rng.uniform(0, 10, n)
    v = rng.uniform(0.005, 0.03, n)
    y = 0.4 * (dose > 5) + rng.normal(0, 0.1, n_st)[g] + rng.normal(0, 0.05, n) + rng.normal(0, np.sqrt(v))
    return pd.DataFrame({'id': [f"S{j + 1:02d}" for j in g], 'yi': np.round(y, 5), 'vi': np.round(v, 6),
                         'dose': np.round(dose, 3), 'dose_copy': np.round(dose + rng.normal(0, copy_sd, n), 3),
                         'noise': np.round(rng.normal(size=n), 3), 'ph': np.round(rng.uniform(4, 8, n_st)[g], 2),
                         'site': rng.choice(['north', 'south', 'east'], n_st)[g]})


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='.')
    ap.add_argument('--seed', type=int, default=2024)
    ap.add_argument('--copy-sd', type=float, default=0.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for n_st, off in ((45, 0), (25, 1)):
        d = make(n_st, a.seed + off, a.copy_sd)
        f = os.path.join(a.out, f'check_{n_st}_studies.csv')
        d.to_csv(f, index=False)
        print(f, len(d), 'rows,', n_st, 'studies; Spearman rho(dose, dose_copy) =',
              round(d['dose'].corr(d['dose_copy'], method='spearman'), 3))
