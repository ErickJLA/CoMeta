# CoMeta 1.2.0 machine-learning module: technical audit

For a methodological reviewer who has not read the notebook. It describes
what the code does (branch `ML-Cometa`, December 2026): the statistics, the
algorithms, the constants and the edge cases. Interface code is left out.
Function names refer to `CoMeta.ipynb`. Cell 1b is the shared engine; Step 16
and Step 16b are cells of their own.

Notation:
- *i* indexes effect sizes and *j* studies.
- *y* is the effect size and *v* its sampling variance.
- *w* is the analysis weight and *m* the number of studies.
- "Fold" means a cross-validation fold.

---

## 1. Shared ML engine (Cell 1b)

### 1.1 Canonical data: `ml_prepare`, `ml_round_sig`

1. **Rows.** Effect sizes with a missing *y* or *v* are dropped, and so are
   rows where *v* ≤ 0 or *v* is not numeric. Moderator values may be missing:
   each step decides what to do with them (see 2.1 and 3.1).
2. **Moderators** are sorted alphabetically by name.
3. **Rounding.** *y*, *v* and every numeric moderator (not booleans) are
   rounded to 8 significant digits:
   x ↦ round(x·10^(7−⌊log₁₀|x|⌋)) / 10^(7−⌊log₁₀|x|⌋).
   0, NaN and ±∞ are left as they are. The reason: tree learners break ties
   between equally good splits on 15th-digit noise. Without rounding, the
   same data reloaded from a project file gave different forests.
4. **Row order.** Rows are sorted by (study label as text, *y*, *v*, each
   moderator in alphabetical order). The sort is a stable mergesort with
   missing values last; categorical moderators sort as text and missing as
   "". The result does not depend on the input order of rows or moderators.
   A unit test checks this.
5. **Studies** come from the cluster column (default `id`, as text). If that
   column is absent or has one value, every row is its own study and
   `grouped = False`.

### 1.2 Weights: `ml_weights`, `ml_null_tau2`

w_i = 1 / (v_i + τ²_tot), clipped below at 1e-8.

- τ²_tot is rounded to 4 significant digits, for the reproducibility reason
  in 1.1.
- **Source of τ²_tot** (`ml_null_tau2`):
  - If Step 7 has run: τ²_tot = τ² + σ² of its overall model (between- plus
    within-study variance of the three-level model), or τ² for a two-level
    model.
  - Otherwise: the DerSimonian–Laird τ² of the intercept-only model on the
    analysed rows, with inverse-variance weights 1/v. This fallback ignores
    the clustering.
- **Shared controls are *not* in these weights.** They use the diagonal *v*
  only. The sampling covariances of shared-control groups (from Step 6) enter
  only the multilevel meta-regression of Step 16b (see 3.2). The trees, the
  scores, the R² baseline and the CV+ interval all use the diagonal weights.
- τ²_tot is estimated once, on all rows, including the studies that are
  later held out (see 6.1).

### 1.3 Folds: `ml_study_folds`

There is no function called `ml_folds`; the fold function is
`ml_study_folds(groups, n_splits=5, n_repeats, seed, by_study=True)`.

For each repeat *r* = 0 … R−1, using one `numpy.random.default_rng(seed)`
stream across all repeats:

1. Let K = min(n_splits, m). If K < 2, it raises an error.
2. The studies are visited in a random order (`rng.permutation`). Each study
   joins the fold with the fewest effect sizes so far. Ties go to the lowest
   fold index (`argmin`). This is a greedy balance on effect-size counts, not
   on study counts.
3. Each fold's test set is all rows of its studies; the training set is the
   rest.

The result: every row is in exactly one test fold per repeat, and no study is
ever on both sides of a split. Fold sizes differ by at most the size of the
largest study. The same seed gives the same folds.

**Row-wise folds (leakage check).** With `by_study=False`, every row is
relabelled as its own study and the same algorithm runs. These folds are used
only in the leakage check of Step 16b.

**Where folds are used:**

| Use | K | Repeats | Seed |
|---|---|---|---|
| Step 16 permutation importance and CV R² | 5 | 1 | `random_state` (42) |
| Step 16 lead-gate R² (`ml_forest_cv_r2`) | 5 | 5 | `random_state` (42) |
| Step 16 drop-one importance (`ml_forest_drop_one`) | 5 | 5 | `random_state` (42): the gate's folds |
| Step 16b benchmark | 5 | 5 or 10 | Seed field (42) |
| Step 16b leakage check | 5, row-wise | same as benchmark | Seed field (42) |
| Nested tuning, inner folds | 3 | 1 | outer seed + 1 |
| What-if CV+ | 5 | 1 | benchmark seed (42) |
| Interaction-screen subsamples | 5 (training part of fold 0 kept) | 5 | `random_state` + 1000 + r |

### 1.4 Scores: `ml_mean_predictions`, `ml_oof_metrics`

Every model predicts each held-out row once per repeat. This gives a
prediction matrix of shape (R, n).

**Reference prediction (baseline).** A held-out row gets the weighted mean of
the *training* rows of its own fold:
ȳ_train(k) = Σ_{i∈train(k)} w_i y_i / Σ_{i∈train(k)} w_i.
The baseline therefore differs from fold to fold, and the full-data mean is
never used.

**Per repeat.** The held-out predictions of all K folds are pooled (rows with
a non-finite prediction are skipped). With e_i = y_i − ŷ_i and
e⁰_i = y_i − ȳ_train(k(i)):

- R² = 1 − Σ w_i e_i² / Σ w_i (e⁰_i)². It is NaN if the denominator is 0.
  R² = 0 means no better than the training-fold mean; a negative value means
  worse.
- RMSE = √( Σ w_i e_i² / Σ w_i ).
- MAE = Σ w_i |e_i| / Σ w_i.

**Across repeats.** The report gives the mean, the SD (ddof 1; 0 with one
repeat), the minimum and the maximum of the R per-repeat values (NaNs
ignored). No confidence interval is formed. The repeats reuse the same data,
so their spread shows the instability of the split, not sampling uncertainty.

**Step 16 OOB R².** This one is different. Each row is predicted by the trees
whose cluster bootstrap left its study out. The baseline is the weighted mean
of those out-of-bag rows (the full data, not a training fold).

---

## 2. Step 16: meta-forest and explanations

### 2.1 Forest specification: `ml_forest_pipeline`, `ClusterBootstrapForest`

**Preprocessing** is a scikit-learn `ColumnTransformer`, fitted on the
training rows of each fit:
- Numeric moderators: `SimpleImputer(strategy='median')`. Missing values are
  filled with the training median.
- Categorical moderators (text or category dtype):
  - missing values become a level of their own, `'Missing'`;
  - values are cast to text;
  - then `OneHotEncoder(handle_unknown='ignore', sparse_output=False)` makes
    one 0/1 column per level. A level unseen in training is coded as all
    zeros.

  Trees can therefore split any one level from the rest, and groups of
  levels over several splits; the level names play no role. The level
  columns are put in a fixed order (`ml_level_order`): most frequent level
  first, ties alphabetical. This matters because a split tries only a random
  subset of columns (below), and that subset is drawn by column position.
  Renaming the levels therefore leaves the forest bit-identical whenever no
  two levels have the same count; a unit test checks this. With tied counts,
  a renaming that changes the alphabetical order of the tied levels can
  change the random column subsets, and hence the forest, at Monte Carlo
  level. (Changed in 1.2.0; before, an `OrdinalEncoder` split levels as if
  ordered alphabetically.)

**The forest itself:**
- 500 trees. Each is a `DecisionTreeRegressor` with `min_samples_leaf=3` and
  `max_features=0.5` (`ML_FOREST_MAX_FEATURES`): at each split, ⌊p/2⌋ of the
  p coded columns are tried (at least 1). Dummy columns count, so a
  moderator with 5 levels adds 5 to p. (Changed in 1.2.0
  from `max_features=1.0`, which made it bagged trees: first to ⌊√p⌋ as in
  Breiman's random forest, then to 0.5 after Validation 29f, 4.1.) Other
  defaults differ: scikit-learn's regressor uses all columns, and R's
  `randomForest`, used by `metaforest`, uses p/3 for regression. With the 6
  coded columns of Validation 29, 0.5 tries 3, √p and p/3 try 2. For large
  p, 0.5 tries many more columns than √p, so the trees are more alike
  (6.2, item 6).
- **Cluster bootstrap.** For each tree, m studies are drawn with replacement.
  All rows of a drawn study enter, repeated as often as the study was drawn.
  The weights *w* are the trees' `sample_weight`.
- Within a tree, a study with many rows still adds many rows; this is
  deliberate and documented. Equalising rows per study would trade against
  precision weighting.
- `min_samples_leaf` counts rows, not studies.
- A single `RandomState(random_state)` (default 42) draws the clusters and
  the per-tree seeds.
- OOB R²: see 1.4. Without a study column, it falls back to an ordinary row
  bootstrap.
- The prediction is the unweighted mean of the trees.

**Weight diagnostic.** The Detailed Statistics of Steps 16 and 16b report
the largest single-study share of the total weight,
max_j Σ_{i∈j} w_i / Σ_i w_i (`ml_study_weight_share`). Above 25%
(`ML_MAX_STUDY_WEIGHT_SHARE`), the dashboard adds a caution that one study
steers the trees and the scores. Nothing is capped or changed.

**Rows and guardrails.** Step 16 uses every row with *y* and *v*. Missing
moderator values are imputed, not dropped. Step 16b instead uses complete
cases (see 3.1), so the two steps can use different rows. The step refuses
to run when:
- there are fewer than 30 effect sizes;
- there are fewer than 10 studies;
- no moderator is selected.

It warns below 30 studies, and lists the moderators that never vary within a
study (for those, the sample size is the number of studies).

**Permutation importance.**
- For each of the 5 study folds, a forest is fitted on the training studies.
  On the test rows, `sklearn.inspection.permutation_importance` then runs
  with 10 permutations and scores the negative weighted MSE. It permutes the
  original moderator columns (before coding), so a categorical moderator is
  permuted as one unit.
- The importance is the mean over folds; its SD is the spread across folds.
  The number of folds in which it is positive is stored (`PositiveFolds`)
  for the lead rule (2.5).
- The permutation shuffles **rows** of the test fold. A study-level moderator
  is therefore shuffled across rows of the same study (see 6.2, item 8).
- The out-of-fold predictions of these 5 forests give the CV R², RMSE and
  MAE (1 repeat).

**Repeated-split R² for the lead gate** (`ml_forest_cv_r2`, new in 1.2.0).
The R² of one 5-fold split moves with how the studies happen to fall into
the folds. The lead rule (2.5) is therefore gated on a second number: the
cross-validated R² averaged over 5 repeated 5-fold study splits
(`ML_LEAD_CV_REPEATS`), with lighter forests of 200 trees in the folds
(`ML_LEAD_CV_TREES`) to keep the run time down. The main forest and the
permutation importance still use 500 trees and one split. The Detailed
Statistics show both numbers, with the range of the repeated-split R² over
the 5 repeats; the project file stores it as `cv_r2_gate`. On the example
data set bundled with the notebook (Curtis & Wang 1998, elevated CO₂ effects
on woody plants: 102 log response ratios from 29 studies; moderators
`method`, `fungrp`, `time`, plus a `year` column that the test scripts fill
with random values, so it has no effect) the release forest gives a
single-split R² of −0.162, a repeated-split R² of −0.103 (−0.153 to −0.039
over the 5 repeats) and an out-of-bag R² of −0.139.
The extra 25 fits of 200 trees add about the run time of two 500-tree
importance passes.

**Drop-one importance** (`ml_forest_drop_one`, new in 1.2.0; the primary
importance display since the maintainer accepted Validation 29g). For each
moderator, the forest is refitted without it on the gate's 5 × 5 study
folds, with the gate's seed and 200 trees, and its importance is the loss in
cross-validated R²: drop = R²(all moderators) − R²(without it), per repeat,
then the mean, the smallest and largest drop, and the number of repeats
with a drop > 0. The full forest's R² per repeat is the gate's own (reused,
not refitted), and the reduced forests use the same folds, so each repeat's
drop is a paired difference. This is "leave one covariate out" (Lei et al.
2018), measured by cross-validation. It needs no prediction at moderator
combinations that do not occur in the data, which permutation importance
does (Hooker et al. 2021; 6.2, item 8). With one moderator the reduced
model is the training-fold mean, whose R² is 0 by definition.
- *What it measures:* a moderator's unique contribution, given the others.
  Two moderators that carry the same information (correlated, or one coding
  the other) can both show a drop near 0, because either can stand in for
  the other. The Detailed Statistics, the Explain figure caption and the
  Methods text say so. A unit test checks this with a duplicated moderator.
- *Not used by the lead rule.* Leads still come from the gate and the
  permutation importance per fold (2.5); the leads card, the Detailed
  Statistics and the Results text say so. Validation 29g (4.1) compares the
  two measures: both put a real step first in every dataset, and drop-one
  ranked an irrelevant correlated moderator above the noise moderators about
  half as often (0.31–0.35 against 0.58–0.67).
- *Displays (drop-one first):* dashboard card 1, drop-one bars (mean,
  smallest to largest drop, "lead" beside each lead), with the permutation
  bars below under "Permutation importance (used for the leads)". When the
  lead gate fails, card 1 shows no drop-one bars, only "The forest does not
  predict held-out studies better than their mean, so its importance values
  aren't meaningful here; see the Explain tab for details." (When the gate
  R² is > 0 but not above every null dataset, the sentence reads "… better
  than it does on data simulated with no moderator effect …".) The
  permutation bars stay, under the weak-fit caution. The summary above the
  cards then also leaves out the sentence naming the moderator with the
  largest drop; Detailed
  Statistics (section "Drop-one importance" before "Permutation
  importance": method, then each moderator as mean drop, range, repeats with
  a drop > 0); an Explain figure, "Importance: drop-one and permutation"
  (drop-one left, permutation right, ordered by drop-one); an Excel sheet;
  one paragraph in the Methods text and one sentence in the Results text,
  after the leads.
- *Notes on associated moderators* (`ml_moderator_association`,
  `ml_stand_in_notes`, `ml_strong_pairs_note`). The selected moderators are
  compared in pairs, on the rows with both values present: Spearman's rank
  correlation ρ for two numeric moderators (Spearman 1904), Cramér's V for
  two categorical ones (Cramér 1946), and for one of each the correlation
  ratio η of the numeric moderator's ranks across the levels (square root of
  the between-level share of the rank variance). All are 0 with no
  association and 1 (|ρ|) when one moderator determines the other. (1) A
  lead whose drop-one importance is ≤ 0 gets a note that it may be standing
  in for a correlated moderator, naming the selected moderator it is most
  associated with and the value (card 4, Detailed Statistics, Results).
  (2) When two selected moderators have |value| ≥ 0.7
  (`ML_DROP_ONE_ASSOC`, the ρ of Validation 29g's correlated design), a
  note says that drop-one can understate both (card 1, the importance
  figure's caption, Detailed Statistics, Results). The measures are
  descriptive; no test is made. The values are stored in the results as
  `moderator_assoc` (results saved before have no notes). Stored in the results
  as `drop_one_df` and `drop_one` (fits, seconds), so a restored project
  shows it; not in the project file's key results.
- *Cost:* P × 25 fits of 200 trees for P moderators. On one core: 13 s on
  the Curtis example (4 moderators, 102 rows; Step 16 took 27.5 s in all),
  17 s with 40 studies, 146 rows and 5 moderators. It grows with P and the
  number of rows. Below about 2 minutes on typical data it is always on, so
  there is no checkbox.
- *Curtis example:* the bundled Curtis data have no `year` column. The test
  scripts (`validation/scripts/fixture_curtis.py`) add one, with a random
  year per study (1985–1997, seed 2024), so it has no effect. Yet `year` has
  the largest drop, +0.117 (+0.048 to +0.145, > 0 in 5 of 5 repeats). The
  forest with all four moderators predicts held-out studies worse than their
  mean (gate R² −0.103), and without `year` worse still (−0.220).
- *Why a random moderator can show a positive drop.* Twelve fresh random
  years (seeds 0–11, same scheme) gave drops from −0.038 to +0.096, mean
  +0.042, positive in 10 of 12. A row-level N(0, 1) noise column in place
  of `year` gave −0.049 to +0.082, mean +0.021, positive in 9 of 12. So the
  fixture's +0.117 is at the top of the range (in part chance), and the
  shift above 0 is systematic. When the forest is worse than the mean
  (R² < 0), an extra irrelevant column takes part of the split candidates
  (`max_features = 0.5`). Its splits average out across trees and pull the
  predictions toward the mean. Here the weighted RMS of the held-out
  predictions around the training-fold mean fell from 0.067 to 0.063 with
  `year` added. Removing such a column then lowers the cross-validated R².
  Drop-one measures this correctly: it is the R² the forest loses. But with
  R² ≤ 0 that loss reflects less overfitting, not information in the
  moderator. The computation itself is checked by a unit test (each drop
  is exactly full − reduced on the same folds). The weak-fit caution ("may
  describe noise") is therefore shown on every drop-one display whenever
  the lead gate fails (2.5): dashboard card 1, the importance figure, the
  Detailed Statistics and the Results text. In Validation 29g, where the
  forest fits well (mean gate R² 0.47–0.52), the mean drops of the
  moderators with no effect (noise, ph, site) were −0.007 to +0.033; the
  largest, site at 20 studies, is a small version of the same effect.

### 2.2 SHAP: `ml_forest_shap`

The fitted trees are batched as follows:
1. They are placed in an empty `RandomForestRegressor` shell
   (`estimators_ = trees`, `n_outputs_ = 1`).
2. They go to `shap.TreeExplainer` in one call, which computes exact
   path-dependent tree SHAP in C++ (Lundberg et al. 2020).
3. Each tree's node weights are its own weighted training counts.

The forest prediction is the mean of the trees, and TreeExplainer averages
over the estimators in the same way. An additivity check is reported:
max |Σ_p SHAP + base − prediction|, which is about 1e-12. A unit test checks
it.

SHAP values are computed on the **coded** matrix (imputed numbers, one-hot
columns; `ml_forest_design`) and then summed back to one value per moderator:
the SHAP values of a categorical moderator's level columns are added. Sums of
SHAP values are SHAP values of the group (additivity), so Σ_p SHAP + base
still equals the prediction; the unit test checks this and that the summed
values do not change when the levels are renamed. Derived summaries:
- **Mean |SHAP|**: Σ w|φ| / Σ w.
- **Direction**:
  - numeric moderators: Spearman ρ between the moderator value and its SHAP
    value (missing rows excluded);
  - categorical moderators: the weighted mean SHAP per level.

**Missing values.** A row with a missing moderator was predicted at the
imputed value (the median, or the level `'Missing'`). Its SHAP value is the
contribution of that imputed value. In the figures these rows are drawn
apart: hollow grey markers, or a "missing" slot. The direction summary
excludes them and reports their count and their mean SHAP separately.

Without the `shap` package, no SHAP values, directions or interaction screen
are produced (`method = 'pdp'`). ALE and PDP/ICE are still produced.

### 2.3 ALE and PDP/ICE: `ml_ale`, `ml_pdp_ice`

**ALE is computed only for numeric moderators.** For categorical moderators
the Explain tab shows partial dependence per level instead. There is no
categorical ALE (no level ordering of the Apley & Zhu kind).

**ALE** (Apley & Zhu 2020), 20 bins:
1. The edges are the unique quantiles of the observed values at
   0, 0.05, …, 1.
2. Each row (with the moderator present) falls in interval k ∈ 1…K; the
   minimum joins interval 1.
3. The row is predicted with the moderator at the interval's lower and upper
   edges; its other moderators keep their observed values (imputed if
   missing, inside the pipeline).
4. The local effect is the w-weighted mean difference in each interval; the
   local effects are accumulated from 0.
5. The curve is centred so that the w-weighted mean, over rows, of the
   interval-midpoint values is 0.
6. Rows with that moderator missing are not used. With fewer than 2 distinct
   values, there is no ALE.

**PDP and ICE** (Friedman 2001; Goldstein et al. 2015):
- Grid: unique quantiles at 20 equally spaced probabilities (numeric), or
  every level (categorical).
- Every row (missing ones included) is predicted with the moderator set to
  each grid value.
- PDP is the w-weighted mean. ICE keeps 50 rows drawn at random with the
  seed.
- PDP extrapolates to unobserved combinations when moderators are
  correlated. The documentation says to prefer ALE in that case.

**Shape labels** (`_mf_shape`, on the ALE curve):
- "increasing" if the downward movement is ≤ 20% of the total absolute
  movement, and "decreasing" in the mirror case;
- "rises then falls" or "falls then rises" if an interior extremum stands at
  least 30% of the curve's range above (or below) both ends;
- otherwise "goes up and down"; "flat" if the curve has no movement.

### 2.4 Interaction screen: `_interaction_stability`, `ml_top_partner`, `ml_interaction_strength`

This is a screen, not a test. It needs `shap`.

1. **Top partner.** For moderator j, `shap.utils.approximate_interactions(j,
   SHAP, Xt)` ranks the other moderators by how strongly j's SHAP values
   follow them within bins of j. It works on one value column per
   moderator: the imputed number, or for a categorical moderator the
   position of its level in `ml_level_order` (most frequent = 0). That
   position is used only to bin and to measure modulation; the size measure
   (step 4) treats it as unordered levels.
   The first-ranked moderator is j's top partner. This is computed:
   - (a) in the full 500-tree forest;
   - (b) in R = 5 lighter forests of 100 trees. Each is refitted on the
     training studies of fold 0 of `ml_study_folds(groups, 5, 1,
     seed = random_state + 1000 + r)`, i.e. about 80% of the studies, with
     its own SHAP values.
2. **Stable partner.** The partner of j is the most frequent top partner
   across the 5 subsamples (ties: alphabetical). It is stable if it comes
   first in ≥ 0.8·R = 4 of the 5 subsamples (`ML_INTERACTION_MIN_REPEATS`).
3. **Mutual.** In the full forest, j's top partner is k, and k's is j.
4. **Size** (full forest only):
   - Bin j into 5 quantile bins, or by level for categorical or few-valued j.
   - Within each bin with at least 3 rows, centre j's SHAP values (weighted)
     and fit them on k: a weighted straight line through the bin mean, or
     weighted level means if k is categorical.
   - The size is the weighted root-mean-square of the fitted values, in
     effect-size units.
   - The relative size is size / SD_pred, where SD_pred is the weighted SD of
     Σ_p SHAP (the spread of the forest's predictions).
   - **The 5% cutoff** (`ML_INTERACTION_MIN_SIZE = 0.05`) applies to this
     relative size.
5. **A pair (j, k) is highlighted only if all of these hold:**
   - k is j's stable partner and j is k's;
   - both are stable;
   - the pair is mutual in the full forest;
   - min(relative size of j given k, relative size of k given j) ≥ 0.05.

Validation 29 measured how the rule behaves; see 4.1, part B.

**Power.** The screen misses weak interactions often when there are few
studies. With the weak interaction of Validation 29 (0.25), the pair was
highlighted in 0.47 of datasets with 20 studies and 0.87 with 40
(Validation 29f, 100 datasets each; the comparison with √p is in 4.1).
Below 40 studies the Detailed Statistics, the Results text and the SHAP
dependence caption say that no highlighted interaction does not mean no
interaction (`ml_power_note`).

### 2.5 Post hoc flag (Steps 9, 12, 14)

When Step 9 (subgroups), 12 (meta-regression) or 14 (spline) runs, it calls
`meta_forest_posthoc_html(moderators)`. That function reads
`ANALYSIS_CONFIG['meta_forest_results']` of the same session. The **leads**
(`ml_forest_leads`, via `ml_forest_result_leads`; also stored as `leads` in
the results, used by the dashboard's "What to do next" card and the Results
text) are empty unless the **lead gate** passes. Since 1.2.0 that is the
calibrated gate (below): the forest's repeated-split cross-validated R²
(2.1: 5 × 5 folds, 200 trees in the folds) must be > 0 AND above the same R²
on each of 19 datasets simulated with no moderator effect. If it passes, the
leads are:
- every moderator whose permutation importance is positive in at least 4 of
  the 5 held-out folds (`ML_LEAD_MIN_FOLDS`);
- both members of any highlighted interaction.

(Changed in 1.2.0. Before 1.2.0, any moderator with a positive *mean*
importance was a lead, whatever the R². The gates tried in earlier builds
of 1.2.0, and why the calibrated one was chosen, are in Appendix A.2.
Validation 29, part E, grades the rule on a truth with no moderator effect
(4.1). Results saved before the repeated-split R² existed fall back to the
single-split R², then the OOB R²; results saved without `lead_gate` keep
the simple gate, R² > 0.)

**One gate decides both the leads and the cautions.** `ml_forest_gate_r2`
(Cell 1b) returns the repeated-split cross-validated R² (`cv_r2_gate`); for
results saved before it existed, the single-split cross-validated R²
(`cv_r2`), else the out-of-bag R² (`oob_r2`). `ml_forest_r2_positive` is
true when the lead gate passes: with the calibrated gate, the stored verdict
`lead_gate['passed']`; for results saved without `lead_gate`, that R²
finite and > 0. `ml_forest_gate_reason` says why it failed (R² ≤ 0; R² > 0 but within
what null datasets give; the null model could not be fitted), and every
"no lead" and "may describe noise" message quotes it. Every display uses
these functions:
- the leads (`ml_forest_leads`, via `mf_leads`) and the post hoc note of
  Steps 9, 12 and 14;
- the dashboard: the summary sentence ("no better than their mean" / "explains
  about x%"), the R² card, and the "What to do next" card;
- the caution "may describe noise the forest fitted", shown above every
  figure of the Explain tab (SHAP, ALE, partial dependence) and in each
  figure caption;
- the Results text.

So a user never sees leads together with the caution, and the two cannot
disagree because two different R² values or gates were read. A unit test
covers both directions: single-split R² > 0 with repeated-split R² ≤ 0,
and the reverse.

**What the rule protects against.** With no moderator effect, nearly all
of the protection comes from the gate: on pure noise, nearly every dataset
that passed the gate gave a lead (Validation 29d: all passes but 2), so the
"positive in ≥ 4 of 5 folds" condition removes almost no false lead once
the gate is passed. That condition matters when the forest does predict:
it keeps out moderators that help only in some folds. The rule therefore
says "the forest as a whole predicts held-out studies better than it does
on data with no moderator effect, and this moderator helps consistently";
it does not test any single moderator. The calibrated gate was chosen in
Validation 29d under a decision rule written before the run (4.1). The
simple gate it replaced (R² > 0) let through 12–19% false leads below 40
studies (Appendix A.2).

**The calibrated gate**, `ml_forest_lead_gate` (Cell 1b; switch
`ML_LEAD_GATE = 'calibrated'`, with `'simple'` kept for comparison and for
the validation cells; the interface uses only `'calibrated'`):
- *Null model.* Inside Step 16, on the rows the forest analyses, the
  intercept-only three-level model is fitted by REML (`fit_mv`; a study
  effect u_j with variance τ², an effect-size effect e_ij with variance σ²),
  with the sampling covariance blocks of Step 6 where they exist and align
  with the rows (`ml_forest_vcv_blocks`, sliced by row identity as in the
  other steps), else the sampling variances. Step 7's estimates are not
  reused (they may come from other rows), and the DerSimonian–Laird
  fallback of the weights (1.2) is not used: it ignores clustering, and null
  datasets without study-level correlation would make the gate too lenient.
  If the three-level fit fails, or no study has more than one effect size,
  or there is no study column, the two-level model (one random effect per
  effect size, σ²; no study correlation) is fitted; if that fails too, the
  gate fails and the cautions say that the null model could not be fitted
  (`ml_forest_null_model`).
- *Null datasets.* y* = μ̂ + u_j + e_ij + ε_ij, with u and e normal with the
  fitted variances and ε drawn from each study's sampling covariance block
  (Cholesky factor; `ml_forest_null_y`). The moderators, their missing
  values, the weights, the study labels and the folds stay exactly as
  observed. Null dataset b uses the seed `random_state + 5000 + b`, so the
  gate repeats exactly.
- *Test.* The same gate R² (5 × 5 study folds, 200 trees, the same seed) is
  computed on each null dataset. The gate passes only if the observed R² is
  > 0 AND above all 19 null R² values: a Monte Carlo test at the
  1/(19 + 1) = 5% level (Hope, 1968).
- *Early stopping.* No simulation runs when the observed R² is ≤ 0 (the
  null model is not even fitted). Otherwise the simulations stop at the
  first null R² that reaches the observed one; the gate has then failed.
  This gives the same decision as running all 19 (unit test) and keeps the
  test exact (sequential Monte Carlo testing; Besag & Clifford, 1991); the
  extra time is large only when the gate is close to passing or passes.
- *Cost.* Up to 19 extra gate runs (19 × 25 forests of 200 trees). With 40
  studies and three moderators, Step 16 took 83 s instead of about 20 s on
  one core when the gate passed (all 19 run), 59 s when it stopped at the
  11th null dataset, and no extra time when R² ≤ 0.
- *Assumptions.* The calibration is exact only if the null model is right:
  normal study and effect-size effects, the given sampling (co)variances,
  and no moderator effect. Heavy-tailed or skewed study effects,
  heteroscedastic within-study noise, shared controls and missing
  moderator values were tested in Validation 29e (4.1): the false-lead
  rate stayed at 0.025–0.070 in all 14 settings with 15–40 studies (every
  setting holds under its pre-registered rule). These are the departures
  tested; others (for example a strongly misspecified variance, or
  dependence between studies) were not.
- *Power.* The calibration costs power on weak effects. A 0.2 step in dose
  was a lead in 0.620 (exact 95% interval 0.549–0.688) of datasets with 20
  studies and 0.905 with 40 (Validation 29e, run with √p columns per split;
  4.1 says why it was not rerun). The simple gate of earlier builds found
  it more often, at the price of more false leads (Appendix A.2). A 0.4 step was a lead in every
  dataset (Validations 29e and 29f). Below 40 studies, the dashboard's "What
  to do next" card, the Detailed Statistics and the Results text add: "No
  lead does not mean no effect: with about 20 studies, weak moderator
  effects and interactions are often missed." (`ml_power_note`, shown with
  or without leads).
- *Reporting.* The Detailed Statistics show the verdict, the null datasets
  beaten ("k of 19", or how many were run before stopping), the largest
  null R², the seeds and the null model (model, μ̂, τ², σ², the source of
  the sampling errors). They are stored in the results (`lead_gate`) and in
  the project file's key results (format 2).

If a tested moderator is a lead, a warning box says the test is post hoc and
its p-values optimistic. It also names the interaction when both of its
members are being tested. The flag is a display only:
- p-values are **not** adjusted;
- the note is not added to those steps' Methods text;
- it disappears if Step 16 is not run in the session.

---

## 3. Step 16b: benchmark, what-if and nested CV

### 3.1 Data and models: `ml_benchmark`

**Rows.** Only *complete cases* on the selected moderators are used. Every
model is fitted and scored on the same rows, the same folds, the same weights
and the same baseline. A selected moderator that is constant on these rows is
dropped and reported.

If rows were dropped, a reference row reports XGBoost on **all** rows, with
missing values handled natively by the trees. It uses its own folds on all
rows and is scored on all rows and on the complete rows separately. It is not
part of the head-to-head comparison.

**Models:**

| Key | Model | Specification |
|---|---|---|
| `null` | Weighted mean | The training-fold weighted mean (the baseline); R² = 0 by construction. |
| `mv` | Multilevel meta-regression | See 3.2. Fixed effects: intercept + numeric moderators, standardised on the training rows with the w-weighted mean and SD (SD 0 → 1) + one indicator per non-reference level. Reference level: the largest total training weight (ties: alphabetical). Linear terms only; no interactions. REML; random effects for studies (τ²) and effect sizes within studies (σ²); σ² is fixed at 0 when no study has more than one row. |
| `forest` | Meta-forest | As in 2.1: 500 trees, cluster bootstrap, seeded with the benchmark seed (default 42). The pipeline is refitted per fold (imputers too). |
| `xgb` | XGBoost, fixed settings | `objective='reg:squarederror'`, `enable_categorical=True`, `n_estimators=300`, `learning_rate=0.05`, `max_depth=3`, `min_child_weight=3`, `subsample=0.8`, `colsample_bytree=0.8`, `reg_lambda=1`, `tree_method='hist'`, `max_cat_to_onehot=1` (always partition splits on unordered level sets), `n_jobs=1`, `random_state` = the benchmark seed (default 42). Categoricals are pandas `Categorical`, with the level list fixed from all compared rows so every fold codes the levels the same way; missing values are NaN. Weights are rescaled to mean 1 (w/mean(w)), so `min_child_weight` ≈ that many rows of average precision. |
| `xgb_tuned` | XGBoost, nested CV (opt-in) | See 3.4. |

There is also a diagnostic: XGBoost's `pred_contribs` SHAP values from a fit
on all compared rows. It reports the weighted mean |SHAP| per moderator and
an additivity check (single precision, about 1e-6).

### 3.2 Fold safety of the meta-regression: `ml_mv_design`, `ml_mv_fit_predict`, `ml_study_blocks`

- **Sampling covariances.** `ml_study_blocks` takes each study's block of
  the Step 6 variance–covariance matrix and slices it by row identity, so
  shared-control covariances are kept. Folds never split a study, so each
  training fold receives whole blocks. If no matrix is stored, or the rows
  cannot be matched, the block is diagonal(*v*).
- **Unseen level.** A test row whose level is absent from the training rows
  gets, in each indicator column L, the training weight share of L:
  W_L / Σ W. In effect it is predicted at the weight-averaged level. Such
  rows are counted and logged.
- **Constant or collinear columns.** Columns are added one at a time. A
  column that does not raise the matrix rank (`numpy.linalg.matrix_rank`) is
  dropped from that fold's model and logged. This covers levels missing from
  training, constant moderators and aliased terms.
- **A block that is not positive semi-definite** (or cannot be evaluated) is
  refitted with the diagonal of *V* (`V_fallback_blocks`).
- **Optimizer starts.** The full-data τ² and σ² are the first start; (0.1,
  0.1) and (0.01, 0.01) are alternatives. The fold estimates are still
  fold-specific: only the starting point uses the full data.
- **Non-convergence.** The estimates are used anyway and the event is
  logged. It does not trigger the fallback.
- **Fallback.** Any exception, or a non-finite prediction, sends the fold's
  test rows to the training-fold weighted mean (= the baseline). The status
  is logged as `failed`. The benchmark never stops because of the
  meta-regression. The dashboard counts failed folds, unseen-level rows and
  dropped terms.

### 3.3 Leakage check

Only when the data have a study column. The meta-forest and the fixed
XGBoost are re-scored with row-wise folds (1.3), using the same seed, repeats
and weights. The baseline is the training-fold mean of those folds.

The gap is R²_row-wise − R²_by-study. A gap > 0.05 (`BENCH_LEAK_GAP`) is
described as "random splits would overstate". This is descriptive and does
not change any verdict. The forest keeps its cluster bootstrap inside the
row-wise folds.

### 3.4 Nested tuning: `ml_xgb_tune`

Opt-in (a checkbox, off by default). It needs `xgboost` and m ≥ 20 studies
(`ML_MIN_STUDIES_TUNE`). With fewer studies the box is disabled in the
interface, and the engine skips tuning with a note.

- **Grid** (`ML_XGB_GRID`, 12 combinations): max_depth ∈ {2, 3, 4} ×
  learning_rate ∈ {0.03, 0.1} × min_child_weight ∈ {10, 3}. The other
  settings are the fixed ones. The list is ordered from most to least
  regularised, and `argmin` takes the first minimum, so exact ties go to the
  simpler model. The meta-forest is not tuned.
- **Inner loop.** Within each outer training set:
  `ml_study_folds(groups_train, 3, 1, seed + 1)`, i.e. grouped 3-fold CV.
  Each combination's score is the weighted MSE of its pooled inner
  out-of-fold predictions: Σ w(y − ŷ)² / Σ w, with the same random-effects
  weights. The minimum wins. The model is then refitted on the whole outer
  training set and predicts the outer test fold.
- **Reported:**
  - the choice in every outer fold;
  - counts per value of each setting;
  - the most frequent combination, its count and the number of distinct
    combinations;
  - the "final" settings, tuned the same way on all compared rows (used only
    in the What-if tab);
  - ΔR² = R²_tuned − R²_fixed per repeat: mean, minimum, maximum and the
    number of repeats with ΔR² > 0.
- **Tuning verdict.** "Improved" if mean ΔR² ≥ 0.02 and ΔR² > 0 in at least
  80% of the repeats. "Made worse" if mean ΔR² ≤ −0.02. Otherwise "did not
  clearly improve". A note is added when the chosen depth lies at the edge
  of a grid axis with more than 2 values.
- **Cost:** R·5·(1 + 12·3) + 12·3 extra XGBoost fits. The interface's
  run-time estimate times one fit on all rows and shows a 0.75× to 2× range.

### 3.5 Verdict and guardrails

**Benchmark verdict** (`bench_verdict`). Here R̄²(m) is the mean over
repeats. The verdict compares `mv` with **one primary tree model, P, named
before the run** (a dropdown next to *Run*; `forest` by default, `xgb` if
chosen and installed; stored in the project file). It does not take the best
of several tree models after seeing their scores, which would favour the
trees by selection (three tree models against one linear model).

1. If R̄²(mv) ≤ 0 and R̄²(P) ≤ 0 (or NaN): "neither predicted the held-out
   studies better than the weighted mean".
2. Else, if the mean ΔR² of P against `mv` is ≥ 0.02 (`BENCH_MIN_GAIN`) and
   ΔR² > 0 in at least 0.8·R repeats (`BENCH_MIN_SHARE`): "the primary tree
   model predicts better", a lead for non-linearity or interactions.
3. Else, if R̄²(mv) ≥ R̄²(P) − 0.02: "the linear meta-regression predicts as
   well".
4. Else: "ahead on average but not consistently".

The other tree models (`xgb`, `xgb_tuned`, or `forest` when P = `xgb`) are
reported after the verdict as **secondary comparisons** (their R² and ΔR²),
in the dashboard, the Detailed Statistics and the Results text; they do not
change it. The table still stars the model with the highest R² and labels P
"primary". Without tree models, only the linear-versus-mean statement is
made. The repeat counts are not a significance test (see 6.3). (Changed in
1.2.0; before, the verdict used the best of the three tree models.)

**Study-count guardrails** (`ml_study_check`, counted on complete rows):

| Studies | Behaviour |
|---|---|
| < 10 | No fit; an error message |
| 10–19 | Results are very uncertain; no tuning |
| 20–29 | Warning that results are uncertain |
| ≥ 30 | No warning |

Other warnings: moderators constant within studies, rows dropped for missing
moderators, and the meta-regression fold log.

**Measured behaviour by number of studies** (Validations 29b–29f, 4.1;
200 datasets per cell, every moderator observed unless stated; exact 95%
intervals in 4.1). The calibrated gate is the release rule; the simple
gate's column is kept because the cautions for results saved without
`lead_gate` quote it. Validations 29b–29e ran with √p columns per split;
29f, and 29h for the verdict and the forest's CI, with the release forest's
0.5 (29h used the datasets of 29b and 29c, so the two are paired).

| Studies | Step 16: false-lead rate, calibrated gate (29d; 29f with 0.5) | Superseded simple gate, R² > 0 (29b, 29c) | Verdict "trees" with no effect (29h; √p in 29c) | Verdict "trees" on a threshold (29h; √p in 29c) | Forest CI coverage, nominal 95% (29h, identical to 29b, 29c) |
|---|---|---|---|---|---|
| 15 | 0.050 | 0.185 | 0.130 (0.165) | 0.915 (0.880) | 0.755–0.890 |
| 20 | 0.040; 0.055 | 0.140 | 0.065 (0.075) | 0.945 (0.900) | 0.800–0.935 |
| 30 | 0.065 | 0.120 | 0.075 (0.090) | 0.970 (0.950) | 0.835–0.935 |
| 40 | 0.055; 0.025 | 0.075 | 0.065 (not measured) | 0.980 (not measured) | 0.875–0.925 |
| 20, missing values | 0.045 (29e) | 0.180 | 0.180 (0.210) | 0.880 (0.785) | 0.730–0.905 |
| 40, missing values | 0.030 (29e) | 0.090 | 0.085 (0.095) | 0.940 (0.880) | 0.850–0.920 |

What this means for the guardrails:
- With the calibrated gate the false-lead rate stays near the 5% the gate
  is built for at every simulated number of studies: 0.040–0.065 at 15–40
  studies (29d), 0.055 and 0.025 at 20 and 40 studies with the release
  forest (29f), 0.030–0.045 with missing moderator values (29e). A lead
  from few studies is therefore not more often false; what falls with the
  number of studies is power: a 0.2 step was a lead in 0.62 of datasets at
  20 studies and 0.905 at 40 (29e). Hence the power note below 40 studies
  (2.5). Leads remain exploratory at any number of studies.
- With the release forest, the verdict "the primary tree model predicts
  better" was false in 6.5–8.5% of null datasets at 20–40 studies, and in
  13% at 15 studies and 18% at 20 studies with missing values (where the
  benchmark keeps only the complete rows: on average 12.5 of 20 studies;
  Validation 29h). With √p, on the same datasets, it was 7.5–9.5%, 16.5%
  and 21% (29c). Paired over the five conditions, 24 null datasets were
  "trees" only with √p and 4 only with 0.5; on the threshold truth 51 were
  "trees" only with 0.5 and none only with √p (0.88–0.98 against
  0.785–0.95).
- Missing moderator values cost Step 16b most: with 20% of studies missing
  ph, 20% missing site and 10% of rows missing dose, the benchmark lost on
  average 43% of the rows (7.5 of 20 studies; 14.8 of 40).
- The What-if confidence interval covers less with fewer studies, for every
  model (3.6); the card gives the coverage at the simulated number of
  studies nearest to the user's.

**Cautions below 40 studies** (added at the maintainer's request after
Validation 29c; text only, no rule or threshold changed). Both use the
mapping of the What-if card: the simulated number of studies (15, 20, 30,
40) nearest to the user's, ties to the smaller (`ml_whatif_ci_coverage_studies`),
and quote a fixed table (`ML_SMALL_STUDY_RATES`, Cell 1b) copied from the
tables above, not recomputed.
- *Leads* (`ml_lead_caution`; shown when there is at least one lead and
  fewer than 40 studies, counted as Step 16's studies, or effect sizes
  without a study column). With the calibrated gate: "With
  fewer than 40 studies the forest has little to learn from. The lead gate
  is calibrated to give a false lead about 1 time in 20 on data with no
  moderator effect: in simulations with 15 to 40 studies it did so in
  4%–6.5% of datasets (Validation 29d). The calibration assumes that the
  model with no moderator effect fits the data (normal study effects)."
  Below 15 studies it adds that fewer were not simulated. The "k of 19"
  detail is in the Detailed Statistics (above). Results saved without
  `lead_gate` (simple gate) keep the earlier text: "With fewer than 40
  studies the leads are weaker. In simulations with k studies and no
  moderator effect at all, the rule flagged a false lead in r of datasets,
  above the 10% it was designed for (7.5% with 40 studies)", with r = 18.5%,
  14%, 12% at k = 15, 20, 30 (the mapping above). It appears on the Step 16
  dashboard (card 4), in its Detailed Statistics and Results text, and in
  the post hoc note of Steps 9, 12 and 14.
- *Verdict "trees"* (`ml_verdict_caution`; shown when the verdict is that
  the primary tree model predicts better and the benchmark compared fewer
  than 40 complete studies): "With fewer than 40 studies this verdict is
  less reliable. In simulations with k studies and no moderator effect at
  all, the benchmark said that the primary tree model predicts better in r
  of datasets (Validation 29h)", with r = 13%, 6.5%, 7.5% at k = 15, 20,
  30, and 8.5% at k = 40, which is the rate with missing moderator values
  (the text says so; 6.5% with every value observed, measured later on
  fresh seeds and not quoted). Until Validation 29h, which measured the
  release forest on the same datasets, the text quoted the √p rates of
  29c: 16.5%, 7.5%, 9% and 9.5%. It appears on the Step 16b dashboard, in its Detailed
  Statistics and in its Results text.

### 3.6 What-if predictions

**Data.** The same complete rows and weights as the benchmark (with the
benchmark's τ²_tot). The starting scenario is the median of each numeric
moderator and the most frequent level of each categorical one (ties:
alphabetical). The user can choose `mv`, `forest`, `xgb` or `xgb_tuned`.
**The default is the primary tree model named before the run** (3.5), not
the best by R², so the default involves no choice by score. The dropdown
marks the primary model and the highest-R² one. When another model is
chosen, the card, the Detailed Statistics and the Methods text say that it
is not the primary model, and that if it was picked after seeing the scores,
that choice is not reflected in the intervals, which treat the model as
fixed in advance. (Changed in 1.2.0; before, the default was the best by
mean R².)

**Point prediction.** The model is fitted on all compared studies (forest:
500 trees).

**Confidence interval** (`ml_cluster_bootstrap_ci`; Field & Welsh 2007):
- B ∈ {100, 200, 500}, with RNG `default_rng(seed + 7919)`.
- Each resample draws m studies with replacement. A study drawn twice
  becomes two clusters: two bootstrap groups for the forest, two blocks for
  `mv`.
- The model is refitted on each resample:
  - forest: 100 trees (`ML_WHATIF_BOOT_TREES`);
  - XGBoost: seed + b;
  - `xgb_tuned`: the fixed "final" settings, **not re-tuned**.
- Each refit predicts the scenario. The CI is the α/2 and 1 − α/2 quantiles
  (`numpy.nanquantile`, linear interpolation) of these predictions.
- A resample that fails, or gives a non-finite prediction, is skipped and
  counted. The card shows the count.
- **The CI is labelled approximate** (card, Detailed Statistics, Methods
  text). It shows how much the prediction varies when the model is refitted
  on resampled studies. It does not correct for the smoothing bias of trees,
  which pull predictions at extreme moderator values toward the middle, so
  it need not cover the true mean effect at the scenario at the nominal rate.

**Measured coverage of the confidence interval** (Validation 29b, run with
√p columns per split, the setting of that time; Validation 29h repeated the
forest's intervals with the release forest's 0.5 on the same datasets and
every interval was identical, see below; opt-in
long cell; rule written before the run: INFO with Monte Carlo SE, a model
"under-covers" if its coverage is below 0.90 at any scenario). Design of
Validation 29 part C (40 studies, τ = 0.1), 200 datasets per truth on fresh
seeds, the notebook's interval (B = 200, forests of 100 trees, 95%
percentile), target the true mean effect μ(x). Scenarios use site = clay
(no site effect) except the last. Monte Carlo SE about 0.02 for each cell.

| Truth | Model | dose 2.5 | 4.5 | 5.5 | 7.5 | 7.5, sand | Mean width |
|---|---|---|---|---|---|---|---|
| linear | mv | 0.935 | 0.940 | 0.930 | 0.905 | 0.905 | 0.14 |
| linear | forest | 0.910 | 0.900 | 0.920 | 0.915 | 0.910 | 0.25 |
| linear | xgb | 0.925 | 0.885 | 0.920 | 0.935 | 0.915 | 0.26 |
| threshold | mv | 0.715 | 0.030 | 0.050 | 0.800 | 0.745 | 0.15 |
| threshold | forest | 0.910 | 0.885 | 0.910 | 0.875 | 0.925 | 0.25 |
| threshold | xgb | 0.930 | 0.950 | 0.925 | 0.910 | 0.935 | 0.26 |

By the rule, all three models **under-cover**, for different reasons:
- `mv` covers 0.905–0.94 when its linear form is right, and fails on the
  threshold truth (0.03 and 0.05 next to the step): a linear model cannot
  follow a step, so its interval is centred on the best straight line, not
  on μ(x). This is misspecification, not a fault of the bootstrap; it is
  the reason the benchmark compares the meta-regression with trees.
- `forest` is below 0.95 at every scenario (0.875–0.925), and below 0.90 at
  dose 4.5 and 7.5 of the threshold truth. Next to the step (dose 4.5,
  μ = 0) 21 of its 23 misses lie above μ, as the trees smooth the step; at
  dose 7.5 they fall on both sides (16 above, 9 below). This matches an independent
  reimplementation by a reviewer (89–93%, lowest at dose 7.5).
- `xgb` is near nominal on the threshold truth (0.91–0.95) and below 0.90
  at one scenario of the linear truth (0.885 ± 0.023).

The rule is strict. With a Monte Carlo SE of about 0.02 per cell, a method
whose true coverage is 0.92 falls below 0.90 in a given cell with
probability 0.12 (binomial, 200 datasets), so in at least one of a model's 5
cells per truth with probability 0.48, and of its 10 cells with probability
0.73. XGBoost's single 0.885 is therefore weak evidence of under-coverage;
the forest's two cells below 0.90, and its 10 of 10 cells below 0.95, are
stronger.

The interval is therefore labelled correctly as approximate: for the tree
models, read a nominal 95% interval as roughly a 90% interval at 40 studies.
The interval method was not changed after this result (see 6.4, item 18).

**Coverage with fewer studies** (Validation 29c, opt-in long cell, 4.1; the
same design, interval and scenarios with 15, 20 and 30 studies, 200 datasets
per truth on fresh seeds; reporting rule written before the run: the range
per model and number of studies is reported, and replaces the sentence
"coverage with fewer studies is not yet known" on the card). Lowest to
highest coverage over the five scenarios:

| Studies | Truth | mv | forest | xgb |
|---|---|---|---|---|
| 15 | linear | 0.825–0.860 | 0.805–0.890 | 0.870–0.915 |
| 15 | threshold | 0.300–0.830 | 0.755–0.890 | 0.865–0.930 |
| 20 | linear | 0.855–0.925 | 0.805–0.935 | 0.895–0.935 |
| 20 | threshold | 0.205–0.850 | 0.800–0.900 | 0.890–0.960 |
| 30 | linear | 0.870–0.940 | 0.890–0.935 | 0.915–0.955 |
| 30 | threshold | 0.120–0.825 | 0.835–0.915 | 0.890–0.940 |
| 40 (29b) | linear | 0.905–0.940 | 0.900–0.920 | 0.885–0.935 |
| 40 (29b) | threshold | 0.030–0.800 | 0.875–0.925 | 0.910–0.950 |
| 20, missing values | linear | 0.840–0.875 | 0.815–0.905 | 0.885–0.940 |
| 20, missing values | threshold | 0.280–0.835 | 0.730–0.885 | 0.835–0.960 |
| 40, missing values | linear | 0.895–0.925 | 0.855–0.920 | 0.910–0.925 |
| 40, missing values | threshold | 0.085–0.810 | 0.850–0.905 | 0.905–0.955 |

Reading: coverage falls as the number of studies falls, for every model.
Even the meta-regression, on the truth where its linear form is right,
covers only 0.825–0.86 with 15 studies: a percentile bootstrap that
resamples few clusters gives intervals that are too narrow, apart from any
smoothing bias. The boosted trees stay closest to nominal (0.865 or more
everywhere with complete data; their intervals are also the widest). The
forest falls to 0.755 at 15 studies next to the step. Next to the step the
meta-regression's coverage *rises* as studies fall (0.03 at 40, 0.30 at
15), because its intervals widen, not because it fits better. With missing
values the intervals use only the complete rows (on average 15.7 of 20
studies and 31.4 of 40), and coverage is close to that of complete data with
the same number of studies. No interval method was changed after this
result.

**With the release forest** (Validation 29h, 4.1). The forest rows of both
tables were measured with √p columns per split. 29h repeated them with 0.5
on the same 2,400 datasets (every condition above, both truths): all 2,400
forest intervals were identical, to the last digit, so the coverage values
and the table in the app are unchanged. This was expected: the What-if
forest uses only dose and site, 2 to 4 coded columns, and for 2, 3 and 4
columns ⌊√p⌋ and ⌊p/2⌋ are equal (1, 1, 2). The intervals of `mv` and `xgb`
do not depend on the setting and were not rerun.

**What the user sees** (added after Validation 29b; text only, the interval
is unchanged):
- *Measured coverage.* Next to the confidence interval, the card, the
  Detailed Statistics (one row per model used) and the Methods text give
  the coverage measured for the chosen model, from a fixed table
  (`ML_WHATIF_CI_COVERAGE`, Cell 1b) copied from the two tables above (the
  complete-data rows), not recomputed. The table used is the one for the
  simulated number of studies (15, 20, 30 or 40) nearest to the number of
  complete studies the What-if models were fitted on; a tie goes to the
  smaller number, the more cautious one (`ml_whatif_ci_coverage_studies`).
  The text names that number when it differs from the user's, says
  "coverage is likely lower still" below 15 studies and "more than 40
  studies were not simulated" above 40. At 40 studies: meta-forest
  87.5–92.5%, boosted trees 88.5–95%, meta-regression 90.5–94% when its
  linear form was right and as little as 3% next to a step. For the tuned
  boosted trees it says that coverage was not measured; for a level other
  than 95%, that it was measured only for 95%
  (`ml_whatif_ci_coverage_text`).
- *Meta-regression against the verdict.* When a scenario uses `mv` and the
  benchmark verdict is that the primary tree model predicts better
  (`bench_verdict` tone `'trees'`), the card shows a caution ("Linear form in
  doubt"): the intervals assume the linear form is right, the benchmark
  suggests it may not be, and near a step its confidence interval covered
  as little as 3% (the lowest value at the nearest simulated number of
  studies: 30% at 15, 21% at 20, 12% at 30). The Detailed Statistics add a
  row, and the Methods text a
  sentence (`ml_whatif_mv_caution`). With any other verdict, or any other
  model, there is no caution.

**Prediction interval** (`ml_cv_plus_interval`; CV+ of Barber et al. 2021,
grouped as in Dunn et al. 2023):
1. One 5-fold study split (`ml_study_folds(groups, 5, 1, seed)`, with the
   benchmark seed, 42 by default). For each
   fold k, a model μ̂₋ₖ is fitted without fold k's studies. Each held-out row
   i gets the absolute residual R_i = |y_i − μ̂₋ₖ₍ᵢ₎(x_i)|. The residuals are
   not studentised and not scaled by v_i.
2. For a new point x, each training row i contributes μ̂₋ₖ₍ᵢ₎(x) − R_i and
   μ̂₋ₖ₍ᵢ₎(x) + R_i.
3. **Per-study weighting.** Row i gets weight u_i = 1/n_{j(i)}, where n_j is
   the number of rows of study j, so every study has total weight 1. Studies
   are the exchangeable units.
4. Let q = (1 − α)(1 + 1/m). Then:
   - upper bound = weighted quantile at q of {μ̂₋ₖ₍ᵢ₎(x) + R_i};
   - lower bound = weighted quantile at 1 − q of {μ̂₋ₖ₍ᵢ₎(x) − R_i}.

   The weighted quantile is the smallest value whose cumulative weight share
   reaches the level; there is no interpolation.
5. If q > 1 (m < 1/α − 1, i.e. fewer than 19 studies at α = 0.05), q is
   capped at 1 (the extreme values) and the card warns that nominal coverage
   cannot be reached.

**Coverage guarantee.** For K-fold CV+ with m exchangeable units (here
studies), Barber et al. (2021, Theorem 4, parts (a) and (b); checked against
the text of arXiv:1905.02928v3) guarantee, for any model,

  coverage ≥ 1 − 2α − min{ 2(1 − 1/K)/(m/K + 1), (1 − K/m)/(K + 1) }

(`ml_cv_plus_floor`). At m = 40, K = 5, α = 0.05 this is 0.9 − min(0.178,
0.146) ≈ **0.754**; it tends to 1 − 2α = 0.90 only as m grows (0.89 at
m = 1000), and is not monotone in m (0.775 at m = 20). The 1 − 2α
jackknife+ bound does not apply to K-fold CV+. Coverage near 1 − α is
typical for stable models: about 0.97 in Validation 29 for all three models.
The Detailed Statistics and the Methods text state the floor computed for the
actual m and K. The per-study weighting (Dunn et al. 2023) is assumed to
carry the same guarantee with studies as the units; that is an assumption,
not a result proved here. Lee, Barber & Willett (2026) derive a hierarchical
form of exchangeability that extends jackknife+ and conformal prediction to
grouped data, which is the setting here; CoMeta's grouped K-fold CV+ with
weights 1/n_j was not checked against their construction.

The target is the *observed* effect size of one new study. Its sampling error
is included through the residuals, at the typical *v* of the training rows.
The interval does not depend on the new study's own *v*.

**Extrapolation checks** (`ml_extrapolation`):
- (a) **Range:** any numeric value outside [min, max] of the compared rows,
  or any level not in the data, is flagged.
- (b) **Gower distance** from the scenario s to each row i, over the P
  moderators:
  d(s, i) = (1/P) Σ_p δ_p.
  - Numeric moderator: δ_p = |x_ip − s_p| / (max_p − min_p), with the
    range 1 if it is 0.
  - Categorical moderator: δ_p = 1[x_ip ≠ s_p].
  - A study is *near* if its closest row has d ≤ 0.10 (`ML_NEAR_GOWER`).
  - Fewer than 3 near studies (`ML_NEAR_MIN_STUDIES`) flags the scenario as
    *sparse*.
  - The card lists the near and the nearest studies.
  - The 0.10 cutoff is a convention; it was not calibrated (see 6.6).

**Back-transformation** (`_bm_back`, the same table as Steps 7 and 9). Each
number is transformed: the point prediction and every interval endpoint.

| Effect size | Transform | Shown as |
|---|---|---|
| lnRR, log OR, log RR, lnCVR | exp | Ratio and % change: 100(e^x − 1) |
| Logit proportion | 1/(1 + e^(−x)) | % |
| Fisher's z | tanh | r |
| Others (SMD, MD, raw) | none | analysis scale only |

The intervals stay valid because the maps are monotone. The back-transformed
point is a median-type value, not a mean: no smearing or bias correction is
applied.

---

## 4. Validation 29 and unit tests

### 4.1 Validation 29 (simulation; cell before the validation summary)

**Common data-generating process** (`_v29_data`):
- m = 40 studies. Each has k_j ~ Uniform{1,…,6} effect sizes.
- y_ij = μ(x_ij) + u_j + e_ij + ε_ij, with:
  - u_j ~ N(0, τ²), τ = 0.1, except τ = 0.3 in part D;
  - e_ij ~ N(0, 0.05²);
  - ε_ij ~ N(0, v_ij), v_ij ~ U(0.005, 0.03).
- Moderators:
  - `dose` ~ U(0, 10), row-level;
  - `ph` ~ U(4, 9), study-level;
  - `site` ∈ {clay, loam, sand}, study-level and uniform;
  - `noise` ~ N(0, 1), row-level;
  - `site_code` ~ U(0, 1), study-level, used only in D.
- 20 replicates per scenario (`V29_N_REP`), seeded by scenario and replicate.
- Run time 12.6 min with the release code in the test container (A 0.8,
  B 2.3, C 1.2, D 0.6, E 7.8); earlier builds in Appendix A.4. Part E
  (`_v29_leads`) does not run drop-one importance. Time budget 15 min
  (`V29_MAX_MINUTES`). The replicates of all checks run in turn, and a new
  one starts only while the elapsed time is within the budget, so on a
  machine s times slower each check completes about 20 × 15 / (12.6 × s)
  replicates: all 20 up to about 1.2× slower (the last one may run past the
  budget), about 16 at 1.5× and 10 at 2.4×, still graded. A check falls
  below 5 replicates, and shows as INCOMPLETE, only on a machine about
  4.8× slower. The release checklist asks for the time in Colab.
- A graded check with fewer than 5 completed replicates (`V29_MIN_REP`;
  only possible when the time budget stops the cell) is **INCOMPLETE**: it is
  not graded and never counts as a pass. The validation registry counts it
  apart from PASS, FAIL and INFO, and the validation summary then lists
  Validation 29 as INCOMPLETE, not PASS (amber). INCOMPLETE rather than FAIL
  because a slow machine is not evidence that a method is wrong; but a check
  that would fail can no longer drop out of the grading unseen. (Changed
  after review; before, such a check became INFO.) The replicates run in
  turn across all checks, so a budget stop leaves every check partly done.
- The summary line reports the run time against the budget and, per part,
  the replicates completed and the minutes used. Last run (1.2.0): "run time
  12.6 min of a 15-min budget; replicates completed (minutes) per part: A
  20/20 (0.8), B 20/20 (2.3), C 20/20 (1.2), D 20/20 (0.6), E 20/20 (7.8)".
- Any engine error is a FAIL.

Results below are from the run with the release code (one-hot coding, half
of the coded columns per split, the calibrated lead gate). The values of
earlier builds are in Appendix A.1.

**The 17 graded checks** (rates over 20 replicates):

| # | Part | Truth μ(x) | Model | Measure | Pass if | Result |
|---|---|---|---|---|---|---|
| 1 | A | 0.4·1[dose > 5] | Step 16 forest (500 trees, Step 16's own `_explain`) on dose, noise, ph, site | dose has the largest weighted mean \|SHAP\| | rate ≥ 0.8 | 1.00 |
| 2 | A | same | same | Best single split of SHAP(dose) on dose (largest between-group sum-of-squares gain, ≥ 5 rows per side) within 5 ± 1 | rate ≥ 0.8 | 1.00 (mean 5.02) |
| 3 | A | same | same | ALE: middle of the interval with the largest increase within 5 ± 1 | rate ≥ 0.8 | 1.00 (5.02) |
| 4 | A | same | same | PDP: same rule on the PDP grid | rate ≥ 0.8 | 1.00 (5.00) |
| 5 | B | 0.05·dose + 0.3·1[ph > 6.5] + 0.4·1[dose > 5]·1[ph > 6.5] | same | dose × ph highlighted | rate ≥ 0.7 | 1.00 |
| 6 | B | 0.05·dose + 0.3·1[ph > 6.5] (additive) | same | Highlighted pairs / all 6 possible pairs, pooled | ≤ 0.05 | 0.025 (3 of 120) |
| 7–9 | C | 0.04·dose + 0.15·1[site = sand] | `mv`, `forest` (200 trees), `xgb`; moderators dose, site | Mean coverage of the 95% grouped CV+ PI over 400 new studies per replicate (one effect size each, with their own u, e and ε) | ≥ 0.92 | 0.965, 0.973, 0.977 |
| 10–12 | C | 0.35·1[dose > 5] + 0.15·1[site = sand] | same | same | ≥ 0.92 | 0.973, 0.977, 0.978 |
| 13 | D | none (μ = 0), τ = 0.3 | — | `ml_study_folds` (5 folds × 3 repeats): no study on both sides, and each row held out once per repeat | rate = 1 | 1.00 |
| 14 | D | same | — | Row-wise folds split at least one study | rate = 1 | 1.00 |
| 15 | D | same | Forest (200 trees) on site_code, noise | Mean study-grouped CV R² | ≤ 0.05 | −0.129 |
| 16 | D | same | same | Mean (row-wise R² − grouped R²) | ≥ 0.10 | +0.368 (row-wise 0.238) |
| 17 | E | none (μ = 0), τ = 0.1 | Step 16 forest and lead rule with the calibrated gate (2.5) on dose, noise, ph, site | Datasets with any lead | ≤ 0.10 | 0.05 (1 of 20) |

Part C uses τ²_tot = 0.0125 (= 0.1² + 0.05²) for the weights.

**The 7 INFO rows** (with part E's notes):
- ALE and PDP step size: max − min of the curve, 0.442 and 0.437, against a
  true 0.4.
  Noise wiggles add to the range and the smoothing of the step by averaged
  trees takes from it.
- Power for a weaker interaction (0.25 instead of 0.4): 0.85. On 100 datasets per number of studies (Validation 29f) the rates
  are lower: 0.47 with 20 studies, 0.87 with 40. The strong interaction is
  found 20 of 20 times.
- Share of additive datasets with any highlighted pair: 0.15 (3 of 20).
- **Part E, lead rule on a truth with no moderator effect** (check 17;
  μ = 0, τ = 0.1; dose, noise, ph, site; Step 16's own grouped permutation
  importance, 500 trees, 5 folds, 10 permutations; the calibrated gate,
  `ml_forest_lead_gate`, on the gate R² of `ml_forest_cv_r2`, 5 × 5 folds
  with 200 trees, with the weights and folds of Step 16; the interaction
  screen is run when either R² below is > 0). Graded: **0.05** (1 of 20):
  the gate R² was > 0 in 2 of 20 datasets (mean R² −0.120), the gate passed
  in 1 (22 null datasets simulated in all) and gave the leads dose and
  noise. Three INFO rows keep superseded rules for comparison (their
  history is in Appendix A.2):
  - the simple gate of earlier 1.2.0 builds (repeated-split R² > 0): 0.10
    (2 of 20);
  - the single-split gate, the first version of the 1.2.0 rule (R² of one
    5-fold split > 0): 0.15 (3 of 20);
  - the rule before 1.2.0 (any positive mean importance): 0.85; positive in
    ≥ 4 of 5 folds alone: 0.70.

**Criteria to note.**
- *Part E (check 17)* is graded at ≤ 0.10, the bar planned before the first
  run. Twenty replicates can barely separate a good rule from a poor one
  (with a bar of ≤ 2 of 20, a rule with a true rate of 10% passes 68% of
  the time, one with 15% passes 41% and one with 20% passes 21%), so the
  in-cell rate is a regression check, not the evidence. The evidence for
  the calibrated gate is the pre-registered long runs: Validation 29d
  (false-lead rate 0.040–0.065 at 15–40 studies), 29e (0.025–0.070 in 14
  settings that break its assumptions: heavy-tailed and skewed study
  effects, heteroscedastic noise, shared controls, missing moderators) and
  29f (0.055 and 0.025 at 20 and 40 studies with the release forest). The
  gate was revised during the build after this check first failed; that
  history, and Validation 29b's confirmation of the simple gate, is in
  Appendix A.2.
- *Part B (check 6 and its per-dataset INFO row)* were defined after a
  pilot showed that the per-dataset rate of false pairs is not near zero
  (Appendix A.3). The screen's 5% size cutoff was not changed, because
  raising it costs a lot of power. With the release forest: 3 false pairs
  of 120 (0.025 per pair; bar 0.05), in 3 of 20 additive datasets (0.15).
  Over the pilots and runs the per-dataset rate has ranged from 3 to 20 in
  100, depending on design and seed.

The coverage criterion (≥ 0.92) is one-sided. Over-coverage (about 0.97) is
reported but not graded.

**Validation 29b (long, opt-in; the cell after Validation 29).** It is off by
default and not part of the validation summary: the full run took 5.1
CPU-hours (1 h 45 min on 3 processes; its replicates depend only on their
own seeds, so they can be split and pooled). Its reporting and decision
rules are written in the cell and were committed before the first run. It
ran with √p columns per split and, for the lead rule, the simple gate, both
the settings of that time.
1. *Coverage of the What-if confidence interval* of μ(x): results and
   reading in 3.6. All three models under-cover by the rule (coverage below
   0.90 at one or more scenarios); for the tree models, coverage was
   0.875–0.95.
2. *Lead rule on 200 fresh null datasets, superseded simple gate*
   (replicates 1000–1199, data seeds 295000–295199, which no other run
   used; the lead rule of that time, with the repeated-split gate R² > 0,
   unchanged).
   Decision rule: confirmed if the rate is ≤ 0.10 and the upper end of its
   exact 95% interval ≤ 0.15. (With 200 datasets this needs at most 19
   leads: 20 of 200 gives an upper end of 0.1502.) Result: **15 of 200 =
   0.075, exact 95% interval 0.043–0.121: confirmed.** The repeated-split R²
   was > 0 in 15 datasets and each gave a lead; with R² ≤ 0, none (as
   designed). With a single split's R² as the gate the rate would have been
   0.125. Ten of the 15 false leads had a gate R² below 0.035 (range
   0.0015–0.116). Pooled with the earlier 80 replicates (7 of 80): 22 of
   280 = 0.079 (exact 95% interval 0.050–0.117).

**Validation 29c (long, opt-in; the cell after Validation 29b).** Off by
default and not part of the validation summary. It repeats the key checks
with fewer studies and with missing moderator values. Its design, its
reporting and decision rules and its seeds are written in the cell, and
were committed (commit `ac770d4`) before the first run.
- *Conditions:* 15, 20 and 30 studies with every moderator observed; 20
  studies with missing values (the same datasets as the 20-study condition,
  so the losses are paired); 40 studies with missing values. Missing values
  are missing completely at random, on their own seed: ph in 20% of the
  studies, site in another random 20% of the studies, dose in 10% of the
  effect sizes. Step 16 keeps every row (median, or the level 'Missing';
  2.1); Step 16b and the What-if intervals use the complete rows.
- *Measures (200 datasets each unless stated):* the lead rule with no
  moderator effect; dose a lead AND the top mean |SHAP| on the threshold
  truth; dose × ph highlighted on the interaction truth of part B (100
  datasets); grouped CV+ prediction-interval coverage over 400 new studies
  and What-if confidence-interval coverage at the five scenarios, for `mv`,
  `forest` and `xgb`, on the linear and threshold truths of part C; the
  benchmark verdict (5 repeats, primary model `forest`) on the threshold and
  null datasets.
- *Rules:* every result INFO, with exact or Monte Carlo intervals; the lead
  rule holds if the rate is ≤ 0.10 and the exact upper end ≤ 0.15; the
  prediction interval holds if the mean coverage is ≥ 0.92 for every model
  and truth; the confidence-interval range per model replaces the "not yet
  known" sentence on the card; the false-positive rate of the verdict on the
  null data is reported.
- *Seeds:* data seed = condition base + measure offset + replicate (0–199);
  bases 300000 (15), 310000 (20, and 20 with missing values), 320000 (30),
  340000 (40 with missing values); offsets 0 (null), 1000 (threshold), 2000
  (interaction), 3000/4000 (prediction interval, linear/threshold),
  5000/6000 (confidence interval, linear/threshold); missing-value patterns
  on data seed + 500000. No earlier run used any of them. A smoke test used
  a separate block (349000) and is not part of the results.
- *Run time:* 36.6 CPU-hours, 9 h 15 min on 4 processes (6,500 tasks; each
  task depends only on its own seeds, and the cell can split and pool them).
- *Scripts:* `validation/scripts/run_validation.py v29c` (worker, pool; README there), with the notebook at commit `ac770d4` and √p columns per split (`--max-features sqrt`).

Results (exact 95% intervals in brackets):

| Measure | 15 | 20 | 30 | 20, missing | 40, missing |
|---|---|---|---|---|---|
| False leads, no effect, superseded simple gate (rule ≤ 0.10, upper ≤ 0.15) | 0.185 (0.134–0.246) **fails** | 0.140 (0.095–0.196) **fails** | 0.120 (0.078–0.173) **fails** | 0.180 (0.129–0.240) **fails** | 0.090 (0.054–0.139) holds |
| Threshold: dose a lead and top mean \|SHAP\| | 1.00 (0.982–1) | 1.00 | 1.00 | 1.00 | 1.00 |
| Interaction 0.4: dose × ph highlighted (100) | 0.47 (0.37–0.57) | 0.63 (0.53–0.72) | 0.88 (0.80–0.94) | 0.16 (0.09–0.25) | 0.52 (0.42–0.62) |
| Prediction interval: lowest mean coverage (rule ≥ 0.92) | 0.980 holds (capped) | 0.985 holds | 0.975 holds | 0.980 holds (capped) | 0.974 holds |
| Verdict "trees", no effect | 0.165 (0.116–0.224) | 0.075 (0.043–0.121) | 0.090 (0.054–0.139) | 0.210 (0.156–0.273) | 0.095 (0.058–0.144) |
| Verdict "trees", threshold | 0.880 | 0.900 | 0.950 | 0.785 | 0.880 |

- *Verdict distributions* (none / linear / trees / unclear), no effect:
  15: 154/12/33/1; 20: 174/10/15/1; 30: 169/12/18/1; 20 missing:
  148/9/42/1; 40 missing: 154/24/19/3. Threshold truth: 15: 0/23/176/1;
  20: 0/16/180/4; 30: 0/10/190/0; 20 missing: 1/35/157/7; 40 missing:
  0/21/176/3.
- *Prediction interval:* mean coverage 0.974–0.990 for every model, truth
  and condition, so the interval is conservative rather than short. With 15
  studies, and with 20 studies with missing values (13–16 complete
  studies), every interval was capped (fewer than 19 studies; the card
  warns); it still covered about 0.98, but is wide (mean width about 1.0
  on the effect-size scale, against about 0.85–0.95 at 30–40 studies).
- *Confidence interval:* table and reading in 3.6.
- *Complete-case losses* (Step 16b; means per dataset, range in brackets):
  the benchmark (four moderators) lost 29.7 rows [16–46] and 7.5 studies
  [6–10] of 20, and 59.2 rows [39–82] and 14.8 studies [11–18] of 40 (43%
  and 42% of the rows); the What-if intervals (dose and site only) lost 4.3
  studies [4–7] of 20 and 8.6 [8–12] of 40.
- *Interaction screen with missing values:* power falls sharply (0.63 →
  0.16 at 20 studies; 0.52 at 40, against 1.00 in Validation 29 with
  complete data). Part of this is particular to the design: ph is filled
  with its median, about 6.5, which is exactly the threshold of the
  interaction, so the filled-in studies sit on the boundary.
- *Threshold:* dose was a lead with the top mean |SHAP| in every dataset of
  every condition.

**Validation 29d (long, opt-in; the cell after Validation 29c).** Off by
default and not part of the validation summary. It compares two stricter
lead gates with the current one; the app is unchanged. The design, the
decision rule and the seeds are written in the cell and were committed
(commit `819df63`) before the first run.
- *Gates:* simple (the gate of that time), the mean of the 5 × 5
  repeated-split R² > 0; (b) R² > 0
  in at least 4 of the 5 repeats; (e) a calibrated gate: the intercept-only
  three-level model is fitted by REML, null datasets y* = μ̂ + u + e + N(0, v)
  are simulated with the observed moderators, study structure and v, the
  weights are recomputed on each, and the gate passes only if the observed
  mean gate R² exceeds the gate R² of all 19 (a Monte Carlo test at the 5%
  level; the simulations stop at the first null R² that reaches the
  observed one, which gives the same decision). Under each gate a lead also
  needs the existing fold and importance conditions.
- *Design:* 15, 20, 30 and 40 studies; the null truth (no moderator effect)
  and the threshold truth of Validation 29; 200 datasets per cell (1,600).
- *Rule:* a gate is eligible if its null false-lead rate is ≤ 0.10 with an
  exact upper bound ≤ 0.15 at every m; among eligible gates the one with the
  highest power for dose as a lead at m = 20 is proposed (ties: (b));
  nothing is adopted without the maintainer's agreement.
- *Seeds:* data seed = 360000 + 10000 × (index of m: 15, 20, 30, 40) + 1000
  (threshold) + replicate (0–199), i.e. 360000–391199; the null simulations
  of gate (e) use data seed + 600000 (960000–991199). No earlier run used
  any of them. A smoke test used 399000 and is not part of the results.
- *Run time:* 31.4 CPU-hours (about 35 s per null dataset and 97–117 s per
  threshold dataset, where gate (e) needs all 19 simulations); about 13 h on
  3–4 processes, with one restart (each dataset depends only on its own
  seeds and the loader keeps one record per dataset).
  The restart skipped the datasets already done, so none was analysed twice.
- *Scripts:* `validation/scripts/run_validation.py v29d` (worker, pool; README
  there), with the notebook at commit `819df63` and √p columns per split
  (`--max-features sqrt`).

Results (false-lead rate with no moderator effect, x/200 and exact 95%
interval; power = dose a lead on the threshold truth):

| m | simple | (b) 4 of 5 | (e) calibrated | power (e) |
|---|---|---|---|---|
| 15 | 0.225 (0.169–0.289) | 0.145 (0.099–0.202) **fails** | 0.050 (0.024–0.090) holds | 0.985 (0.957–0.997) |
| 20 | 0.155 (0.108–0.213) | 0.100 (0.062–0.150) **fails** | 0.040 (0.017–0.077) holds | 0.995 (0.972–1) |
| 30 | 0.135 (0.091–0.190) | 0.090 (0.054–0.139) holds | 0.065 (0.035–0.109) holds | 1.00 (0.982–1) |
| 40 | 0.080 (0.046–0.127) | 0.045 (0.021–0.084) holds | 0.055 (0.028–0.096) holds | 1.00 (0.982–1) |

- *Outcome under the rule:* (b) is not eligible (it fails at 15 studies,
  and at 20 by a hair: 20/200 gives an exact upper bound of 0.1502); (e)
  is eligible at every m, so the rule proposes (e); the maintainer adopted
  it, and it is the release gate (2.5). The power of the simple gate and
  of (b) was 1.00 in every cell; (e) missed dose in 3 of
  200 threshold datasets at 15 studies and 1 of 200 at 20.
- *Gate (e) on null data* passed in 4.0–6.5% of datasets, as expected for a
  Monte Carlo test at 1/20 = 5%; nearly every pass produced a lead (one
  pass at 15 and one at 40 studies did not).
- *Simple gate:* on these fresh datasets its false-lead rates (0.225,
  0.155, 0.135, 0.080) are a little above those of Validations 29c and 29b
  (0.185, 0.140, 0.120, 0.075), within sampling error. The cautions now
  quote 29d for the calibrated gate (the default) and 29h for the verdict;
  29c and 29b only for results saved with the simple gate (without
  `lead_gate`).
- *Cost of (e) in the app:* up to 19 extra 5 × 5 gate runs, about 19 times
  the cost of the simple gate when the observed R² passes (about 1.5–2
  minutes on one core with 40 studies here).
- *Difference from Step 16.* Validation 29d fitted the null model
  with the sampling variances only (its data had no covariances) and
  recomputed the weights on each null dataset; Step 16 keeps the observed
  weights, as the null datasets are meant to differ from the data only in
  the effect sizes. Validation 29 (part E) runs Step 16's version.

**Validation 29e (long, opt-in; the cell after Validation 29d).** Off by
default and not part of the validation summary. It tests Step 16's
calibrated lead gate (2.5) where its assumptions could break. The design,
the reporting rule and the seeds are written in the cell and were committed
(commit `d25c1ab`) before the first run.
- *What is run:* Step 16's code with the calibrated gate as in the app
  (observed weights, Step 6's covariance blocks when the data have them);
  permutation importance and the interaction screen only when the gate R²
  is > 0 (a lead needs the gate, so the leads are the same as Step 16's).
- *Settings with no moderator effect* (data of Validation 29: τ = 0.1,
  σ = 0.05, v ~ U(0.005, 0.03), moderators dose, noise, ph, site):
  heavy (study effects t with 3 df, scaled to SD 0.1); skewed (centred
  log-normal, log-SD 1, scaled to SD 0.1); hetero (SD of the within-study
  effect 0.05·v/0.0175, 0.014–0.086); shared (30% of the studies have 2–3
  effect sizes sharing one control group; raw two-group data, lnRR, Step 6's
  `detect_shared_controls` and `build_vcv_matrices`); missing (ph missing in
  20% of the studies, site in 20%, dose in 10% of the rows, completely at
  random, as in Validation 29c). 15, 20 and 40 studies (missing: 20 and 40).
- *Power* (normal effects): the threshold of Validation 29 part A,
  0.4·1[dose > 5], and a weaker one, 0.2·1[dose > 5]; 20 and 40 studies.
- *Rule:* a setting holds if its false-lead rate is ≤ 0.10 with an exact
  upper bound ≤ 0.15; power is INFO; a failing setting would not change the
  gate (it would get a caution naming the condition, and proposed fixes).
- *Seeds:* data seed = 400000 + 10000 × setting (0–6) + 1000 × (index of
  m: 15, 20, 40) + replicate (0–199), i.e. 400000–462199; missing-value
  patterns data seed + 100000; the gate's null datasets data seed + 5000 + b
  (Step 16's random_state is the data seed). No earlier run used any of
  them. A smoke test used base 600000 and is not part of the results.
- *Run time:* 33.9 CPU-hours for 3,600 datasets (11–17 s per no-effect
  dataset, 83–111 s per power dataset); about 8.5 h on 4 processes.
- *Scripts:* `validation/scripts/run_validation.py v29e` (worker, pool; README there), with the notebook at commit `d25c1ab` and √p columns per split (`--max-features sqrt`).
- *Forest setting:* this run used √p columns per split, the default before
  1.2.0. It is not rerun with 0.5: the gate's calibration does not depend
  on `max_features` (its null datasets are analysed with the same forest),
  and Validation 29f checked the no-effect false-lead rate with 0.5 at 20
  and 40 studies (0.055 and 0.025).

Results (any lead with no moderator effect, x/200 and exact 95% interval;
the simple gate, R² > 0, on the same datasets for comparison):

| Setting | 15 studies | 20 studies | 40 studies | simple gate (15 / 20 / 40) |
|---|---|---|---|---|
| heavy (t, 3 df) | 0.030 (0.011–0.064) | 0.070 (0.039–0.115) | 0.055 (0.028–0.096) | 0.165 / 0.165 / 0.090 |
| skewed (log-normal) | 0.030 (0.011–0.064) | 0.025 (0.008–0.057) | 0.040 (0.017–0.077) | 0.160 / 0.100 / 0.105 |
| hetero | 0.050 (0.024–0.090) | 0.055 (0.028–0.096) | 0.030 (0.011–0.064) | 0.195 / 0.175 / 0.065 |
| shared controls | 0.055 (0.028–0.096) | 0.045 (0.021–0.084) | 0.055 (0.028–0.096) | 0.180 / 0.185 / 0.125 |
| missing moderators | – | 0.045 (0.021–0.084) | 0.030 (0.011–0.064) | – / 0.125 / 0.080 |

| Power (dose a lead) | 20 studies | 40 studies |
|---|---|---|
| threshold 0.4 | 1.00 (0.982–1) | 1.00 (0.982–1) |
| threshold 0.2 | 0.620 (0.549–0.688) | 0.905 (0.856–0.942) |

- *Outcome under the rule:* every setting holds at every number of studies
  (largest rate 0.070, upper bound 0.115: heavy-tailed study effects at 20
  studies). No caution was added.
- *Shared controls:* on average 4, 6 and 12 studies per dataset had
  covariance blocks, and every null model used them.
- *Null model:* the three-level fit succeeded in every dataset where it was
  needed (no two-level fallback, no failure).
- *Power for 0.2:* the simple gate would have found dose in 0.895 and 0.980
  of these datasets (where R² > 0); the calibrated gate's 0.620 and 0.905
  is the price of its lower false-lead rate. The 0.4 threshold was found
  in every dataset.
- *Mean number of null datasets simulated:* 0.9–2.1 on no-effect data
  (most have R² ≤ 0 and need none), 13.9–19 on the power data.

**Validation 29f (long, opt-in; the cell after Validation 29e).** Off by
default and not part of the validation summary. It compares Step 16's
forest trying 3 of the 6 coded columns at each split (`max_features = 0.5`)
with √p (2 of 6), paired on the same datasets. The design, the decision rule
and the seeds are written in the cell and were committed (commit `1a8888a`)
before the first run.
- *Data:* Validation 29 (τ = 0.1, σ = 0.05, v ~ U(0.005, 0.03); moderators
  dose, noise, ph, site); 20 and 40 studies.
- *Measures:* null (μ = 0; 200 per m): any lead, with the calibrated gate;
  threshold (0.4·1[dose > 5]; 200 per m): dose is a lead; weak interaction
  (part B's 0.25 term; 100 per m): dose × ph highlighted by the interaction
  screen of the 500-tree forest (no gate, as in Validation 29 part B).
- *Decision rule:* 0.5 is proposed as the 1.2.0 default only if (1) all 17
  graded checks of Validation 29 pass with 0.5; (2) with 0.5 the null
  false-lead rate is ≤ 0.10 with exact upper bound ≤ 0.15 at 20 and 40
  studies; (3) threshold power with 0.5 is not lower than with √p by more
  than 0.02; (4) weak-interaction power with 0.5 is higher than with √p at
  20 and 40 studies. The default is not changed without the maintainer's
  agreement.
- *Seeds:* data seeds 470000–471199 (null), 480000–481199 (threshold),
  490000–491099 (interaction); the gate's null datasets data seed + 5000 + b.
  Smoke test: base 700000, not part of the results.
- *Run time:* 20.9 CPU-hours for 1,000 paired datasets (about 7 h on 4
  processes); per dataset and setting 6–11 s (null), 81–89 s (threshold),
  1–2 s (interaction). The two settings took the same time. Five datasets
  were analysed twice (a helper process shared the last ones); their
  records were identical apart from run times.
- *Scripts:* `validation/scripts/run_validation.py v29f` (worker, pool), with
  the notebook at commit `1a8888a`; the cell sets `max_features` for each
  arm itself.

Results (x/n and exact 95% interval; "only" counts paired datasets where
one setting succeeded and the other did not):

| Measure | Studies | √p (2 of 6) | 0.5 (3 of 6) | Difference | only 0.5 / only √p |
|---|---|---|---|---|---|
| null: any lead | 20 | 0.040 (0.017–0.077) | 0.055 (0.028–0.096) | +0.015 | 3 / 0 |
| null: any lead | 40 | 0.035 (0.014–0.071) | 0.025 (0.008–0.057) | −0.010 | 0 / 2 |
| threshold: dose a lead | 20 | 1.00 (0.982–1) | 1.00 (0.982–1) | 0 | 0 / 0 |
| threshold: dose a lead | 40 | 1.00 (0.982–1) | 1.00 (0.982–1) | 0 | 0 / 0 |
| weak interaction found | 20 | 0.27 (0.186–0.368) | 0.47 (0.369–0.572) | +0.20 | 21 / 1 |
| weak interaction found | 40 | 0.69 (0.590–0.779) | 0.87 (0.788–0.929) | +0.18 | 18 / 0 |

- *Validation 29 with 0.5* (rule 1; `ML_FOREST_MAX_FEATURES = 0.5` set
  after Cell 1b, same seeds as the app's run): 17 PASS, 7 INFO, 9.6 min.
  Part B, additive truth: 3 false pairs of 120 (0.025); part E: any lead in
  1 of 20 null datasets.
- *Outcome under the rule:* all four rules hold, so 0.5 was proposed; the
  maintainer agreed, and it is the default since 1.2.0 (limits: 6.2,
  item 6).
- *Gate pass rate on null data:* 0.040 / 0.035 (√p) and 0.055 / 0.025
  (0.5); mean gate R² on threshold data 0.457 / 0.495 (√p) and 0.485 /
  0.506 (0.5).
- *Weak-interaction power* is lower here than in the pilot (Appendix A.1; √p 0.27 against
  0.45, 0.5 0.47 against 0.85, at 20 studies); the pilot had 20 replicates.

**Validation 29g (long, opt-in; the cell after Validation 29f).** Off by
default and not part of the validation summary. It compares Step 16's two
importance measures, paired on the same datasets: permutation importance
(500 trees, 5 study folds, 10 permutations) and drop-one importance
(`ml_forest_drop_one`: 5 × 5 study folds, 200 trees, the gate's seed). The
design, the measures, the reporting rule and the seeds are written in the
cell and were committed (commit `149d0ab`) before the first run.
- *Data:* Validation 29 (τ = 0.1, σ = 0.05, v ~ U(0.005, 0.03)); 20 and 40
  studies; 200 datasets per design and number of studies;
  `max_features = 0.5`. *Threshold:* μ = 0.4·1[dose > 5]; moderators dose,
  noise, ph, site. *Correlated:* the same plus `dose2`, correlated with dose
  (mean ρ 0.699) and with no effect of its own.
- *Measures* ("above" means strictly larger): dose first (dose above every
  other moderator); dose2 above both ph and noise; substitution (dose and
  dose2 both below ph or noise).
- *Reporting rule:* all INFO. Drop-one is recommended as the primary display
  only if, at 20 and at 40 studies: (1) threshold, dose first with drop-one
  ≥ permutation − 0.02; (2) correlated, dose2 above with drop-one
  ≤ permutation − 0.10; (3) correlated, substitution with drop-one ≤ 0.10.
  The display is not changed without the maintainer's agreement.
- *Seeds:* data 1100000–1101199 (threshold) and 1110000–1111199
  (correlated); dose2's noise data seed + 50000 (1150000–1161199); Step 16's
  `random_state` = data seed. Smoke test: base 1200000, not part of the
  results.
- *Run time:* 6.7 CPU-hours for 800 datasets (about 1.9 h on 4 processes);
  per dataset 11.5 s for permutation importance and 18.7 s for drop-one
  (mean). No dataset was analysed twice.
- *Scripts:* `validation/scripts/run_validation.py v29g` (worker, pool), with
  the notebook at commit `149d0ab`.

Results (x/200 and exact 95% interval; "only" counts paired datasets where
one measure succeeded and the other did not):

| Design: measure | Studies | Permutation | Drop-one | Difference | only drop-one / only permutation | Rule |
|---|---|---|---|---|---|---|
| threshold: dose first | 20 | 1.00 (0.982–1) | 1.00 (0.982–1) | 0 | 0 / 0 | 1 holds |
| threshold: dose first | 40 | 1.00 (0.982–1) | 1.00 (0.982–1) | 0 | 0 / 0 | 1 holds |
| correlated: dose first | 20 | 1.00 (0.982–1) | 1.00 (0.982–1) | 0 | 0 / 0 | – |
| correlated: dose first | 40 | 1.00 (0.982–1) | 1.00 (0.982–1) | 0 | 0 / 0 | – |
| correlated: dose2 above ph and noise | 20 | 0.665 (0.595–0.730) | 0.350 (0.284–0.420) | −0.315 | 7 / 70 | 2 holds |
| correlated: dose2 above ph and noise | 40 | 0.580 (0.508–0.649) | 0.310 (0.247–0.379) | −0.270 | 6 / 60 | 2 holds |
| correlated: substitution | 20 | 0.000 (0–0.018) | 0.000 (0–0.018) | 0 | 0 / 0 | 3 holds |
| correlated: substitution | 40 | 0.000 (0–0.018) | 0.000 (0–0.018) | 0 | 0 / 0 | 3 holds |

- *Outcome under the rule:* all three rules hold at 20 and 40 studies, so
  drop-one was recommended as the primary display. The maintainer agreed:
  since 1.2.0 Step 16 shows drop-one first and permutation importance
  second, and the lead rule is unchanged (2.1).
- *Reading:* mean importances, correlated design, 20 / 40 studies:
  permutation dose 0.046 / 0.058, dose2 0.002 / 0.001, others about 0;
  drop-one dose 0.359 / 0.379, dose2 −0.007 / −0.001, others −0.007 to
  +0.003. With permutation importance dose2 was above 0 in 0.80 / 0.71 of
  datasets; with drop-one its drop was ≤ 0 in 0.64 / 0.59. Drop-one's
  remaining 0.31–0.35 is dose2 edging out two moderators whose drops are
  themselves about 0, not a sizeable credit.
- *Limits:* the stand-in here is partial (ρ ≈ 0.7) and dose has a strong
  effect, so dose kept a large unique contribution; its drop fell from 0.589
  / 0.624 (threshold) to 0.359 / 0.379 when dose2 was present. With a
  stronger correlation or a weaker effect, drop-one can show both
  moderators near 0; substitution was not seen here, so its rate under such
  conditions is not measured. Rule 3 held because neither measure
  substituted, not because drop-one beat permutation on it.

**Validation 29h (long, opt-in; the cell after Validation 29g).** Off by
default and not part of the validation summary. Validations 29b and 29c
measured the What-if confidence interval and the benchmark verdict with √p
columns per split, before the release forest (0.5) was adopted; the app
quoted those values. 29h measures the same two things with the release
forest. Its design, reporting rule and seeds were committed (commit
`7e57b5b`) before the first run.
- *Paired with the √p runs:* the data seeds are those of 29b (the 40-study
  intervals) and 29c (every other condition), so each 0.5 result sits on the
  same dataset as a √p result. Only the forest changes; `mv` and `xgb` were
  not rerun.
- *Measures (200 datasets each):* (1) the forest's What-if 95% interval at
  the five scenarios of part C, on the linear and threshold truths, with 15,
  20, 30 and 40 studies and with 20 and 40 studies with missing values
  (B = 200, forests of 100 trees); (2) the benchmark verdict (5 repeats,
  primary model `forest`) on the null and threshold datasets, same
  conditions. The verdict with 40 complete studies was never measured with
  √p, so it uses fresh seeds and is reported only.
- *Reporting rule:* all INFO, with exact or Monte Carlo intervals, next to
  the √p values. The forest entries of `ML_WHATIF_CI_COVERAGE` and
  `ML_SMALL_STUDY_RATES['verdict_trees_null']` are replaced by the 0.5
  values, whichever way they move (the 40-study rate stays the one with
  missing values, as before). No method, threshold or default changes.
- *Seeds:* CI at 40 studies: 296000 + replicate (+500 threshold), as 29b;
  other conditions: the CI and verdict seeds of 29c (4.1, 29c); verdict at
  40 complete studies: 330000–330199 (null) and 331000–331199 (threshold),
  not used before. Smoke test: base 900, not part of the results.
- *Run time:* 26.9 CPU-hours for 4,800 datasets (about 7 h on 4 processes;
  estimate before the run 29 h). The run was interrupted once by a restart
  of the machine; the workers resumed from the saved records and no dataset
  was analysed twice.
- *Scripts:* `validation/scripts/run_validation.py v29h` (worker, pool), with
  the notebook at commit `7e57b5b`.

Results. **What-if interval:** all 2,400 forest intervals were identical to
those of 29b and 29c, so every coverage value is unchanged (table in 3.6;
lowest to highest over the scenarios, linear / threshold: 15 studies
0.805–0.890 / 0.755–0.890; 20: 0.805–0.935 / 0.800–0.900; 30: 0.890–0.935 /
0.835–0.915; 40: 0.900–0.920 / 0.875–0.925; 20 with missing values:
0.815–0.905 / 0.730–0.885; 40 with missing values: 0.855–0.920 /
0.850–0.905; Monte Carlo SE 0.017–0.031). At 40 studies the forest still
under-covers by the rule of 29b (0.885 and 0.875 on the threshold truth).
The reason the intervals did not move is in 3.6.

**Benchmark verdict** (share "trees", exact 95% interval; √p from 29c on the
same datasets; "only" counts paired datasets that were "trees" with one
setting only):

| Condition | No effect, 0.5 | √p | only 0.5 / only √p | Threshold, 0.5 | √p | only 0.5 / only √p |
|---|---|---|---|---|---|---|
| 15 | 0.130 (0.087–0.185) | 0.165 | 0 / 7 | 0.915 (0.867–0.950) | 0.880 | 7 / 0 |
| 20 | 0.065 (0.035–0.109) | 0.075 | 1 / 3 | 0.945 (0.904–0.972) | 0.900 | 9 / 0 |
| 30 | 0.075 (0.043–0.121) | 0.090 | 0 / 3 | 0.970 (0.936–0.989) | 0.950 | 4 / 0 |
| 40 (fresh seeds) | 0.065 (0.035–0.109) | not measured | – | 0.980 (0.950–0.995) | not measured | – |
| 20, missing values | 0.180 (0.129–0.240) | 0.210 | 1 / 7 | 0.880 (0.827–0.922) | 0.785 | 19 / 0 |
| 40, missing values | 0.085 (0.050–0.133) | 0.095 | 2 / 4 | 0.940 (0.897–0.969) | 0.880 | 12 / 0 |

- *Verdict distributions* (none / linear / trees / unclear), no effect:
  15: 159/13/26/2; 20: 176/10/13/1; 30: 171/13/15/1; 40: 175/12/13/0; 20
  missing: 153/8/36/3; 40 missing: 155/28/17/0. Threshold truth: 15:
  0/16/183/1; 20: 0/8/189/3; 30: 0/5/194/1; 40: 0/4/196/0; 20 missing:
  1/17/176/6; 40 missing: 0/10/188/2.
- *Pairing:* the meta-regression's R² was identical on every paired dataset,
  so every change of verdict comes from the forest. Exact McNemar tests on
  the discordant pairs (not part of the rule; descriptive): no effect,
  p = 0.016 at 15 studies and 0.07–0.69 elsewhere; threshold, p = 0.016 at
  15, 0.004 at 20, 0.13 at 30, < 0.001 with missing values.
- *Outcome under the rule:* `verdict_trees_null` is now 0.130, 0.065, 0.075
  and 0.085 at 15, 20, 30 and 40 studies (was 0.165, 0.075, 0.090, 0.095),
  and the verdict caution names Validation 29h; the forest entries of
  `ML_WHATIF_CI_COVERAGE` keep their values. The verdict still says "trees"
  on 6.5–18% of null datasets below 40 studies, so its caution and the
  planned calibrated verdict (6.6, A1) stay.

### 4.2 Unit tests (Validation 11, pytest)

The filter `-k "ml_ and not spline"` selects 36 tests, but 3 of them are
REML/ML *estimator* tests whose names contain "ml_"
(`test_reml_estimator_zero_heterogeneity`,
`test_reml_estimator_positive_heterogeneity`, `test_ml_underestimates_reml`).
The machine-learning tests number **33**:

1. `round_sig_keeps_special_values`: 4-digit rounding is exact; 0 and NaN are
   kept; 1e-14 relative noise is removed.
2. `study_folds_hold_out_whole_studies`: 23 unequal studies, 5 × 3 folds.
   Each row is tested once per repeat; no study is shared between sides;
   fold sizes are within the largest study size; seeded; repeats differ;
   row-wise folds split studies; fewer than 2 studies raises an error.
3. `prepare_does_not_depend_on_row_or_moderator_order`: shuffled rows and
   moderator order give identical output; missing or zero-variance rows are
   dropped; ungrouped data work; the τ² of the weights is rounded to 4
   digits.
4. `study_check_and_study_level_moderators`: the 9/10/19/20/29/30-study
   boundaries; a study-level moderator is detected with a missing value
   treated as a value.
5. `oof_metrics_reference_points`: a perfect prediction gives R² = 1; the
   baseline gives 0; the baseline is the training-fold mean; a prediction
   halfway to the truth gives R² = 0.75; MAE formula.
6. `forest_shap_adds_up_to_the_forest_prediction`: SHAP + base equals the
   forest mean within 1e-10; an always-active moderator ranks above a
   conditional one; the top partner of the conditional moderator is its
   modulator.
7. `ale_and_pdp_recover_known_functions`: ALE slope 2 for f = 2a; ALE
   centring; categorical PDP level differences; no ALE for a constant
   moderator; direction with a missing value.
8. `interaction_strength_sees_only_real_modulation`: additive SHAP < 0.01;
   modulated > 0.05 and > 20× the additive value; a categorical modulator is
   detected.
9. `mv_design_handles_unseen_levels_and_aliased_columns`: a constant column
   is dropped; an unseen level gets the training weight share (0.5).
10. `mv_fit_predict_falls_back_and_logs_instead_of_raising`: a normal fold
    is ok; an unidentifiable fold (2 rows, 4 coefficients) returns the
    training weighted mean and logs `failed`.
11. `xgb_treats_levels_as_unordered`: relabelling levels so their
    alphabetical order changes gives the same predictions (1e-6).
12. `benchmark_compares_models_on_the_same_complete_rows`: counts of
    dropped rows and lost studies; every model's out-of-fold matrix has the
    shape (R, n_complete); baseline R² = 0; the all-rows XGB reference and
    its SHAP additivity; no reference row when nothing is dropped; fewer than
    10 studies blocks.
13. `weighted_quantile_and_whatif_defaults`: quantile definition; defaults
    are the median and the mode.
14. `extrapolation_flags_range_and_sparse_combinations`: in-range dense,
    out-of-range and sparse-combination scenarios.
15. `whatif_intervals_cover_new_studies_and_repeat_exactly`: `mv` CV+
    covers 300 new studies at between 0.88 and 1; repeated calls are
    identical; PI ⊃ CI.
16. `xgb_tune_holds_out_whole_studies_and_is_opt_in`: a spy on every inner
    fit (12 settings × 3 folds) confirms no study is on both sides; the same
    choice every run; the choice is the argmin of the scores; no tuning by
    default; skipped with a note below 20 studies.
17. `forest_one_hot_ignores_level_names_and_sums_shap_per_moderator`:
    renaming four levels with distinct counts (reversing their alphabetical
    order) gives bit-identical predictions; `max_features` is 0.5; one
    column per level; level codes by frequency; an unseen level predicts;
    SHAP summed per moderator adds up to the prediction and is the same
    after renaming.
18. `forest_leads_need_positive_cv_r2_and_four_of_five_folds`: leads only
    with R² > 0 and ≥ 4 positive folds; highlighted pair members count only
    when R² > 0; results without per-fold counts give no leads.
19. `study_weight_share_and_cv_plus_floor`: the largest study share and its
    caution above 25%; the K-fold CV+ floor equals the Barber et al. bound
    (0.754 at m = 40, K = 5, α = 0.05; 0.775 at m = 20; between 0.89 and 0.90
    at m = 1000).
20. `forest_cv_r2_averages_repeated_study_splits`: the lead-gate R² stores
    one R² per repeat and their mean; a clear step gives R² > 0.5; the same
    seed repeats exactly and another seed gives other splits.
21. `forest_one_r2_decides_leads_and_cautions`: with a single-split R² > 0
    and a repeated-split R² ≤ 0, there are no leads and the caution
    applies; in the reverse case, leads and no caution; the fallback order
    for old results (single split, then out-of-bag); and, when Step 16 has
    been run in the session, that the dashboard text and `mf_leads` agree
    in both cases.
22. `whatif_coverage_text_and_mv_caution`: the measured-coverage sentence
    for each model (87.5–92.5% forest, 88.5–95% boosted trees, 90.5–94% and
    3% meta-regression; "not been measured" for the tuned trees; "only for
    the 95% interval" at another level); the nearest simulated number of
    studies (10, 17, 18, 25, 26, 35, 36, 80 → 15, 15, 20, 20, 30, 30, 40, 40;
    ties to the smaller), the 15-study range for the forest (75.5–89%), the
    sentence naming the nearest number, "likely lower still" below 15 and
    "not simulated" above 40; the meta-regression caution only for `mv`
    with a `'trees'` verdict, quoting the lowest coverage at the nearest
    number (12% at 30); and,
    when Step 16b has been run in the session, on the card itself: shown for
    `mv` with a `'trees'` verdict, not shown with a `'linear'` verdict or for
    the forest.
23. `small_study_cautions_on_leads_and_verdict`: with the calibrated gate
    (the default) the lead caution says "1 time in 20", quotes 4%–6.5% and
    Validation 29d, names the normal-effects assumption, says that fewer
    than 15 studies were not simulated, and is empty at 40 or more; with the
    simple gate (results saved without `lead_gate`) it quotes
    18.5%, 14%, 12% and 7.5% at 15, 22, 30 and 38 studies (naming the
    nearest simulated number, "likely higher still" below 15) and is empty
    at 40 or more; the verdict caution quotes 13%, 6.5%, 7.5% and 8.5% at
    15, 20, 27 and 37 studies and Validation 29h, and says
    "missing moderator values" for the 40-study rate, only for a `'trees'`
    verdict below 40; with Steps 16 and 16b run in the session, the Step 16
    dashboard and Detailed Statistics show the lead caution at 20 studies
    and not at 45, and the Step 16b dashboard shows the verdict caution for
    a `'trees'` verdict at 20 studies, not at 45 and not for a `'linear'`
    verdict.
24. `lead_gate_null_datasets_repeat_and_use_the_covariance_blocks`: the
    same seed gives the same null dataset and another seed a different one;
    the block roots reproduce each sampling covariance block; over 4,000
    simulations the covariance of two effect sizes of one study is near
    their sampling covariance + τ²; Step 6's covariance block is found by
    row identity after `ml_prepare` reorders the rows.
25. `lead_gate_stops_early_with_the_same_verdict_and_skips_when_r2_not_positive`:
    over 40 random sets of null R² values, stopping early gives the same
    verdict as running all 19, never runs more, and runs no simulation (and
    fits no null model) when the observed R² is ≤ 0.
26. `lead_gate_passes_a_clear_step_and_fails_a_lucky_null`: with a cheap
    gate R² (1 split, 30 trees; 20 studies), a step of 0.5 beats all 19 null
    datasets, and a dataset with no moderator effect whose R² is > 0 by
    chance (0.093) fails at the 4th null dataset; the same data give the
    same gate.
27. `lead_gate_null_model_fallback_chain`: three-level when studies have
    replication; two-level when no study has two effect sizes or the
    three-level fit fails (forced); no model when both fail, and then the
    gate fails, the leads are empty and the reason says that the null model
    could not be fitted.
28. `lead_gate_decides_leads_and_cautions_together`: in seven cases (gate
    passed; R² > 0 but stopped at a null dataset; R² ≤ 0; null model
    failed; simple gate; results saved without `lead_gate`, with R² > 0
    and ≤ 0)
    the leads are non-empty exactly when `ml_forest_r2_positive` is true and
    the reason is empty; with Step 16 run in the session, the dashboard
    shows "No lead:" and "may describe noise" accordingly and the Detailed
    Statistics show the gate rows ("Null datasets beaten" only when null
    datasets were simulated).
29. `drop_one_importance`: the full forest's R² per repeat equals the gate's
    (`ml_forest_cv_r2`, same folds and seed), and each drop is exactly full
    − reduced on the same folds (paired); 40 fits, 30 when the gate's R² is
    reused; the table repeats exactly; two copies of one moderator both
    have |drop| < 0.05; noise < 0.03; without the copy, a clear step has a
    drop > 0.2 in both repeats; with one moderator the drop is the full
    R²; the Detailed Statistics rows.
30. `moderator_association_measures`: Spearman ρ equals scipy's and is
    signed; Cramér's V is 1 for relabelled levels and small for independent
    ones; the correlation ratio of ranks is 1 when the levels determine the
    numeric moderator; incomplete pairs are dropped, and a constant
    moderator or fewer than 3 pairs give None; pair order; the most
    associated moderator; JSON-ready.
31. `drop_one_stand_in_note_for_a_lead_with_drop_le_0`: leads with drop
    0.000 and −0.02 get a note naming their most associated moderator (by
    |value|, any measure); a lead with a positive drop and a non-lead get
    none; with Step 16 run, the dashboard shows the notes, the "leads come
    from the calibrated lead gate and permutation importance" sentence and
    drop-one before permutation importance; the Detailed Statistics show
    the drop-one section first, one "Lead …: drop ≤ 0" row per note and
    the lead-source sentence.
32. `drop_one_strong_pair_note`: |value| ≥ 0.7 (inclusive, either sign)
    gives the note and 0.69 does not; with Step 16 run, the note is in the
    importance figure's caption (drop-one panel first), on the dashboard
    and in the Detailed Statistics, and absent below 0.7.
33. `drop_one_displays_carry_the_weak_fit_caution`: three cases (gate R²
    −0.10; R² 0.05 with the gate not passed; gate passed at 0.20). Card 1
    shows the drop-one bars and their description only when the gate
    passes. When it fails, card 1 shows instead "The forest does not
    predict held-out studies better than their mean, so its importance
    values aren't meaningful here; see the Explain tab for details." (gate
    R² ≤ 0) or its null-dataset wording (R² > 0), and the permutation part
    carries the "may describe noise" caution. The dashboard summary names
    the moderator with the largest drop only when the gate passes. The
    Detailed Statistics drop-one section has a "Caution: weak fit" row, and
    the importance figure's caption the caution, exactly when the gate
    fails.

**The whole suite** (143 tests): in Colab, Validation 11 runs the tests of
the code in memory, so the tests of code defined in Steps 9, 12, 14 and 19
(18 tests) are skipped, each with the step to run as the reason, when that
step has not been run in the session; the banner names the steps. Headless,
`python validation/scripts/run_validation.py unit` loads those steps and
Steps 16 and 16b on the Curtis example data first: all 143 tests pass
(commit `1ce79a1`; the runner was added in `6fc737e`).

Steps 16 and 16b also have end-to-end checks (UI driver scripts) outside the
notebook (among them: the What-if default is the primary model, and a
restore with a saved seed of 7 runs the benchmark with seed 7), and Validation 12 compares Step 16 with R `metaforest` (INFO).

---

## 5. Reproducibility and dependencies

**Determinism:**
- Fixed seeds: 42 by default, and derived seeds as listed in 1.3 and 3.6.
  Step 16b has a Seed field (default 42) for its folds and models.
- Rounded inputs and canonical row order (1.1).
- XGBoost runs with `n_jobs=1`.
- Results were checked to be bit-identical: Step 16 before and after the
  engine refactor and after a project round trip; the Step 16b tree models
  after a round trip. The `mv` scores differ at about 1e-9 after a round
  trip (optimizer tolerance).

**Project file (.json).** Full result objects (`meta_forest_results`,
`ml_benchmark_results`) are **not** stored; they are in the skip list. The
project stores the options needed to re-run, and restoring re-runs the step:

| Step | Options stored | Key results stored (for checking after re-run) |
|---|---|---|
| 16 | moderators, `n_estimators`, `random_state` | OOB R², CV R², repeated-split CV R² of the lead gate (`cv_r2_gate`), the lead gate (`lead_gate`: method, verdict, observed R², null datasets run and beaten, largest null R², early stop, seed base; for the calibrated gate also the null model: model, μ̂, τ², σ², source of the sampling errors), top 5 permutation importances, top 5 mean \|SHAP\|, highlighted pairs, leads, largest study weight share |
| 16b | moderators, `n_repeats`, `seed`, `tune`, `primary_tree` | mean R² and range per model, best, primary tree, verdict, largest study weight share, rows and studies, leakage R², all-rows XGB R², final tuned settings, tuned − fixed ΔR² |

What-if scenarios are not stored. They appear in the Results text, the
Detailed Statistics and the Excel report of that session. The project file
format is 2. Drop-one importance (`drop_one_df`) and the moderator
associations are not key results: a restore recomputes them when it re-runs
Step 16. The saved `seed` is honoured: a restore puts it in the Seed field
and the benchmark runs with it. A restore that asks for
tuning in a session where it is unavailable stops with a note.

**Optional packages:**

| Missing | Effect |
|---|---|
| `shap` | Step 16: no SHAP, directions or interaction screen; ALE and PDP/ICE remain. Step 16b is unaffected (XGB SHAP uses XGBoost's own `pred_contribs`). |
| `xgboost` | Step 16b: no `xgb` or `xgb_tuned`, no all-rows reference, no XGB SHAP; the leakage check covers the forest only; the tuning checkbox is disabled. Validation 29 drops the XGB coverage rows (INFO). |
| `scikit-learn` | Step 16 refuses to run. Step 16b's forest needs it too (always present in Colab; not guarded separately in the benchmark). |

---

## 6. Known shortcuts, edge cases and open questions

### 6.1 Weights and heterogeneity
1. **Shared-control covariances** are ignored by the trees, the scores and
   the CV+ interval (diagonal *v* only). They are used only in `mv`. With
   strongly correlated effect sizes, the tree models count dependent rows as
   if independent within a study.
2. **τ² comes from all data.** τ²_tot (Step 7) is estimated on all rows,
   including held-out studies. This is a mild information leak into the
   weights only. A fold-specific τ² would be cleaner and costs one REML fit
   per fold.
3. **Rows may differ from Step 7.** Step 7 may have been fitted on different
   rows than the benchmark (complete cases). The DerSimonian–Laird fallback
   ignores the three-level structure.
4. **Extreme weights.** Weights are only clipped below (1e-8), never capped.
   A few very precise effect sizes can dominate splits and R². XGBoost's
   mean-1 rescaling keeps `min_child_weight` interpretable but does not
   limit the dominance. Since 1.2.0 the largest single-study weight share is
   reported, with a caution above 25% (2.1); no cap is applied.

### 6.2 Meta-forest
5. **One-hot coding** (since 1.2.0). A level is split from the rest one
   column at a time; XGBoost splits on sets of levels directly. Wright &
   König (2019) compared dummy coding, ignoring the nominal nature of the
   levels, the full search over 2-partitions, and ordering the levels once
   before growing the forest ("order a priori"); they found the a priori
   ordering at least as good as the full search and recommend it as the
   default in random forests. CoMeta uses one-hot coding for two reasons: the
   forest does not depend on the level names (2.1), and the coding uses no
   information from the outcome, so it cannot leak across folds. "Order a
   priori" orders the levels by their mean outcome and would need to be
   refitted inside each fold. The comparison is an open question (6.6,
   B2). Many-level moderators add many coded columns; what that does with
   half of the columns tried per split is item 6. Exact invariance to level
   names needs distinct level counts (2.1).
6. **Random-forest settings.** Half of the coded columns per split (since
   1.2.0; √p in earlier builds of 1.2.0; before 1.2.0, all, i.e. bagged
   trees). `min_samples_leaf = 3` counts rows, so a leaf can
   hold one study. MetaForest (Van Lissa 2020) uses R's p/3; with the 6
   coded columns of Validation 29, p/3 also tries 2 columns, like √p. The
   number of columns per split has been studied in an offline pilot
   (Appendix A.1), in Validation 29 and in Validation 29f (4.1); `min_samples_leaf` and the number of trees have not been varied.
   Validation 29f, with its decision rule written first, met all four rules
   for 0.5: null false-lead rate 0.055 and 0.025 at 20 and 40 studies, the
   threshold found in every dataset, weak-interaction power 0.47 and 0.87
   against 0.27 and 0.69 with √p. 0.5 is the default since 1.2.0.

   **Limits of that choice.** 0.5 was validated only with 6 coded columns
   (3 tried per split). With many moderators, or many-level categoricals,
   it tries many more columns than √p would (14 columns: 7 against 3), so
   the trees are more alike and a strong moderator can mask the others more
   often. The calibrated lead gate controls false leads whatever this
   setting is: its null datasets are analysed with the same forest. So the
   open question for many columns is power and importance ranking, not
   false leads. A check with about 8 moderators is planned for 1.3.0 (6.6, A4).

7. **Imputation.** Missing moderators are median- or 'Missing'-imputed
   inside the pipeline, with no missingness indicator for numeric moderators.
   SHAP then attributes the imputed value. Step 16 uses all rows; Step 16b
   uses complete cases, so the two can disagree.
8. **Permutation importance** shuffles rows, not studies. For study-level
   moderators, the shuffle creates combinations that never occur within a
   study. A study-level permutation would match the estimand better. More
   generally, permute-and-predict importance (and PDP/ICE) forces the model
   to extrapolate to sparse regions when moderators are correlated, and can
   over-emphasise correlated moderators (Hooker et al. 2021). Drop-one
   (refit without the moderator) importance avoids this. It is shown beside
   permutation importance since 1.2.0 (2.1), with its own limitation: it
   can miss moderators that stand in for each other. Validation 29g (4.1)
   compares the two: drop-one credited an irrelevant correlated moderator
   (ρ ≈ 0.7) about half as often, and neither measure lost a strong step
   to substitution; stronger correlations were not tested. *A positive drop
   alone is not evidence of a real moderator.* With no effect, moderators
   had mean drops of up to +0.033 even with a good fit (Validation 29g:
   site, 20 studies, mean gate R² 0.49; noise, ph and site ranged from
   −0.007 to +0.033). With a poor fit (R² < 0) a random moderator can have
   the largest drop of all (Curtis: +0.117; 2.1). A noise reference is
   planned (6.6, A7).
9. **Interaction screen.**
   - `approximate_interactions` sees frequency-ordered level positions for
     categoricals (2.4).
   - The size measure fits a *linear* modulation by numeric k within bins of
     j, so non-monotone modulation is under-measured.
   - Validation 29 shows a per-dataset false-lead rate of 3 to 20 in 100 on
     additive truths with study-level moderators over the pilots and runs;
     with the release forest, 3 of 20 additive datasets (0.15) and 0.025
     per pair (4.1). Power for a weak interaction is low with few studies:
     0.47 at 20 studies and 0.87 at 40 (Validation 29f).
   - No multiplicity control is attempted; the screen is labelled a lead
     generator.
   - It needs at least 2 moderators and `shap`.
10. **ALE for categorical moderators** is not implemented (PDP is shown
    instead). PDP extrapolates when moderators are correlated.

### 6.3 Benchmark
11. **No uncertainty for R².** Repeats are resamplings of the same split
    process, so "better in ≥ 80% of repeats" is a stability rule, not a
    test. With few studies, R² differences of ±0.1 can be noise.
    Possibilities: a study-level bootstrap of the out-of-fold losses, or
    corrected repeated-CV variance estimators (for example Nadeau–Bengio).
12. **Complete cases only.** The head-to-head uses complete cases. The
    all-rows XGB row is a reference, not a fair comparison: its rows, folds
    and baseline differ.
13. **`mv` is linear only.** No splines or interactions are offered as a
    middle ground between linear and trees.
14. **Unseen levels in `mv`** are predicted at the weight-averaged level. The
    trees handle them differently: the forest codes them as all-zero dummy
    columns (no level), and XGBoost
    treats them as NaN through the fixed level list (only when a level is
    absent from all rows, which cannot happen in the benchmark).
15. **Nested tuning.**
    - The inner folds use the same seed in every outer fold.
    - The grid is small, and on the test data the choices sit at its
      regularised edge (depth 2, minimum child weight 10).
    - The "final" all-rows tuning used in the What-if tab is optimistic, and
      its selection uncertainty is not propagated (stated in the card).

### 6.4 What-if
16. **CV+ uses one K = 5 split, not jackknife+.** The worst-case guarantee
    of K-fold CV+ is the bound in 3.6, about 0.75 at m = 40, K = 5 (not the
    1 − 2α of jackknife+); empirically coverage is about 0.97 for nominal
    0.95 (Validation 29). Residuals are absolute and not scaled by v_i, so the
    interval has the same width for a new study with large or small sampling
    variance. A normalised-residual (heteroscedastic) variant would adapt to
    *v*.
17. **Small numbers of studies.** Below 19 studies (α = 0.05) the PI is
    capped at the extreme values, and nominal coverage is not reached (a
    warning is shown). In Validation 29c the capped interval still covered
    about 0.98 of new studies at 15 studies, because the extreme residuals
    are large; it is wide, not short.
18. **Bootstrap CI** (labelled approximate since 1.2.0). Measured coverage
    of μ(x) at 40 studies (Validation 29b, 3.6): meta-forest 0.875–0.925,
    boosted trees 0.885–0.95, meta-regression 0.905–0.94 when its linear
    form is right and as low as 0.03 when it is not. Under the rule written
    before the run, all three under-cover (below 0.90 at one or more
    scenarios). Candidate fixes, planned for 1.3.0 (6.6, A2), each to be
    checked by the same cell before adoption: a bias-corrected (BCa) or studentised bootstrap,
    more trees per refit, or a calibration factor; and, for the
    meta-regression, the model-based interval from the REML fit (the
    prediction's standard error from the covariance of the fixed effects,
    optionally with a t or Knapp–Hartung-type adjustment) in place of the
    bootstrap. The card, the Detailed
    Statistics and the Methods text state the measured coverage (3.6).
    With fewer studies coverage is lower for every model (Validation 29c,
    3.6): 0.755–0.89 for the forest and 0.825–0.86 for the meta-regression
    on its own linear truth at 15 studies, which points to the small number
    of clusters in the percentile bootstrap as well as to the smoothing
    bias.
    - Percentile intervals with B = 100–500.
    - It reflects refitting variability, not the smoothing bias of trees.
    - Forest refits use 100 trees, which adds Monte Carlo noise and widens
      the CI slightly.
    - Failed resamples are dropped, which could bias the CI if failures are
      systematic (they are counted and shown).
19. **Gower threshold.** The 0.10 threshold and the minimum of 3 studies are
    conventions. With many moderators an average distance of 0.10 is strict;
    with one moderator it is loose. All moderators weigh the same, and a
    categorical mismatch counts as a full unit.
20. **Back-transformation** maps the analysis-scale prediction. For lnRR and
    similar effect sizes, this is a median-type ratio, not a mean ratio.
21. **Unseen scenario level.** If the API is called with a level not in the
    data (the interface offers only observed levels), the three models
    behave differently (see 14).

### 6.5 Effect-size types and data shapes not specifically tested
22. Every simulation uses continuous Gaussian effect sizes on an lnRR-like
    scale. Not tested:
    - binary outcomes (log OR or RR with small cells, where *v* is
      correlated with *y*);
    - correlations (Fisher's z, where *v* depends only on n);
    - proportions near 0 or 1;
    - heavy-tailed or skewed true effects, except for the lead gate:
      Validation 29e tested t (3 df) and log-normal study effects, with
      false-lead rates of 0.025–0.070 (4.1). The importance measures, the
      interaction screen, the benchmark and the What-if intervals were run
      only with normal effects.
23. **Data shapes:**
    - All-categorical moderators run, with PDP only and no ALE; the
      interaction size uses level means. This is covered by unit tests, not
      by simulation.
    - A single moderator: no interaction screen.
    - Ungrouped data: each row is a study, and the leakage check is skipped.
    - Very unbalanced clusters (one study with most rows): the greedy fold
      balance cannot help, and in-tree dominance (item 6) applies.
    - Tiny clusters: many single-row studies make τ² and σ² weakly
      separated in `mv`.
24. **What the simulations still do not cover.** Validation 29 uses one
    design (40 studies, a 0.4 step against τ = 0.1, complete data, normal
    effects). The long runs extend it: 15–30 studies and missing moderators
    (29c); stricter gates (29d); heavy-tailed and skewed study effects,
    heteroscedastic noise, shared controls and missing values for the lead
    gate, and a weaker 0.2 step (29e); the columns per split (29f); a
    correlated moderator for the importance measures (29g); the What-if CI
    coverage and the benchmark verdict with the release forest (29h; the
    rates quoted in the app now come from it). Still untested:
    - the release forest (0.5) below 20 studies, and with many coded columns
      (6.6, A4);
    - non-normal effects, shared controls and weak effects for anything but
      the lead gate (item 22);
    - near-duplicate moderators and a weak effect for drop-one (6.6, A5), and
      a noise reference for drop-one (6.6, A7);
    - a strongly misspecified sampling variance, or dependence between
      studies, for the lead gate (2.5).

### 6.6 Planned work and open questions

**A. Planned for 1.3.0.** Each item gets its own validation cell, with its
design, decision rule and seeds committed before the first run, as for
Validations 29b–29g.
1. **Calibrated benchmark verdict.** With no true moderator effect, Step
   16b's verdict says that the primary tree model predicts better in
   6.5–18% of datasets below 40 studies (Validation 29h, 3.5; 7.5–21% with
   √p in 29c). The idea of
   the calibrated lead gate (2.5) could apply: simulate null datasets from
   the intercept-only three-level model and compare the observed ΔR² (tree
   model minus meta-regression) with theirs. The cost is high: each null
   dataset needs the full benchmark (every model, every repeat, and the
   nested tuning when it is on), so 19 null datasets multiply Step 16b's
   run time by up to 20. The verdict caution (3.5) stays until then.
2. **What-if confidence interval (B4).** The bootstrap CI under-covers
   (6.4, item 18; Validation 29b). Candidates: a BCa or studentised
   bootstrap, more trees per refit (e.g. 300), a calibration factor, and for
   the meta-regression the model-based interval from the REML fit.
   Validation 29b's design is the check.
3. **Uncertainty for R² and ΔR² (B5).** A study-level bootstrap of the
   out-of-fold losses is cheap, but it keeps the fitted models fixed, so it
   ignores the variability of refitting and may understate the
   uncertainty. Bates, Hastie & Tibshirani (2021) showed that naive
   cross-validation intervals for prediction error can under-cover badly,
   because the folds share training data, and proposed a nested CV
   estimate of the variance. Coverage to be checked at 20–40 studies before
   adoption.
4. **0.5 against √p with many coded columns.** About 8 moderators, one a
   5-level categorical (about 14 coded columns), at 20 and 40 studies:
   power for a threshold and a weak interaction, the importance ranking, and
   the false-lead rate with the calibrated gate (6.2, item 6).
5. **Drop-one where it is weakest.** Validation 29g used a partial stand-in
   (ρ ≈ 0.7) and a strong effect, and saw no substitution. Repeat it with
   a near-duplicate moderator (ρ ≈ 0.9) and with a weak effect (a 0.2 step),
   at 20 and 40 studies: how often dose and its stand-in both fall to near 0
   or below a noise moderator, and how often the stand-in note (2.1) names
   the right partner.
6. **Drop-one in the lead rule: a pre-registered study.** Leads now come
   from the calibrated gate and permutation importance (positive in at least
   4 of 5 folds); drop-one is displayed but not used. A study would compare
   that rule with rules that use drop-one (e.g. drop > 0 in at least 4 of 5
   repeats, alone or together with the current rule) on false leads (null
   data, every Validation 29e setting), power (threshold and weak effects),
   and leads given to irrelevant correlated moderators. Its decision rule
   would be committed before the run, and the lead rule changes only with
   the maintainer's agreement.
7. **A noise reference for drop-one.** For each moderator, the drop of a
   shuffled copy of it, added to the forest beside the moderators (shuffled
   across studies for a study-level moderator), on the same folds and seed.
   It would show what a moderator with that distribution and no effect
   loses, given the forest's fit, and would be drawn as a dashed line in
   the importance figure. It costs one more refit per moderator. It needs
   its own pre-registered check: how often a no-effect moderator stays
   below its reference, and how often a real one exceeds it, at 20 and 40
   studies, with good and poor fits.

**B. Open questions** (not scheduled).
1. Study-level permutation (shuffle a study-level moderator across studies,
   not rows): cheaper than drop-one; it fixes the estimand but not the
   extrapolation that Hooker et al. (2021) describe (6.2, item 8).
2. Wright & König's (2019) a priori ordering of levels against one-hot
   coding (6.2, item 5), and a fold-fitted target encoding for many-level
   moderators.
3. A fold-specific τ² for the weights.
4. A variance-adaptive (normalised) CV+ interval, or one that adds the new
   study's *v* explicitly.
5. The gate R² with its range over the repeats next to the leads (the
   dashboard and the Results text give the value, not the range).
6. The per-study weighting of the grouped CV+ interval against the
   hierarchical construction of Lee, Barber & Willett (2026), which would
   turn the assumption in 3.6 into a statement.
7. A periodic long run of Validation 29 with 200 replicates per graded
   check. With 20 replicates, a rate of 1.00 only shows that the true rate
   is above about 0.83 (one-sided 97.5% exact bound).
8. A calibrated Gower threshold, or the distance itself as a continuous
   measure.
9. Validation 29 extended to binary effect sizes and shared controls; an
   interaction design whose moderator is not filled with a value on its own
   threshold; median filling against complete-case analysis in Step 16.

**C. Done in 1.2.0** (formerly listed here): one-hot coding (6.2, item 5);
drop-one importance, the primary display after Validation 29g (2.1); half
of the columns per split after Validation 29f (6.2, item 6); Validation 29b
(What-if CI coverage, the lead rule on fresh seeds; 3.6, 4.1); fewer studies
and missing moderators (Validation 29c, 4.1); the calibrated lead gate,
chosen in Validation 29d and tested for robustness in 29e (2.5, 4.1); the
What-if CI and the benchmark verdict with the release forest (Validation
29h, 3.5, 3.6); the cautions below 40 studies, the power note (2.5) and the
weak-fit caution on the importance displays (2.1); drop-one bars hidden on
dashboard card 1 when the lead gate fails (2.1). Validations 29b–29h are
described in 4.1.

---

## Appendix A. Development history and superseded results

Sections 1–6 describe the release. This appendix keeps what earlier builds
of 1.2.0 did and the results that led to the release choices, so that the
decisions can be checked.

### A.1 Columns per split: all, then √p, then 0.5

Before 1.2.0 the forest tried every coded column at each split (bagged
trees). Early builds of 1.2.0 used ⌊√p⌋, as in Breiman's random forest; the
release uses half of the columns (`ML_FOREST_MAX_FEATURES = 0.5`) after
Validation 29f (4.1). Validations 29b–29e ran with √p.

Values of Validation 29 with √p (the earlier runs of the cell) and with all
columns, where they differ from the release run (4.1); every graded check
passed with √p:

| Row | Release (0.5) | √p | All columns (before 1.2.0) |
|---|---|---|---|
| Check 6: false pairs / all pairs | 0.025 (3 of 120) | 0.017 (2 of 120) | – |
| Check 17: datasets with any lead (calibrated gate) | 0.05 (1 of 20) | 0.00 (0 of 20; the gate R² was > 0 in 1 dataset, where the gate stopped at the 3rd null dataset) | – |
| ALE / PDP step size (truth 0.4) | 0.442 / 0.437 | 0.387 / 0.388 | 0.51 / 0.50 |
| Weak interaction (0.25) found | 0.85 | 0.45 | 0.90 |
| Additive datasets with any pair | 0.15 | 0.10 | 0.20 |
| Part E, simple gate | 0.10 | 0.05 | – |
| Part E, single-split gate | 0.15 | 0.15 | – |
| Part E, rule before 1.2.0 | 0.85 | 0.95 | – |

The 4 moderators give 6 coded columns; 0.5 tries 3 per split and √p 2, so
with √p the trees find the weaker modulation less often. Validation 29f
measured it on 100 datasets per number of studies: 0.27 and 0.69 with √p,
0.47 and 0.87 with 0.5, at 20 and 40 studies.

**Offline pilot of `max_features`** (not part of Validation 29; same data
and Step 16 forest as part B and part A of Validation 29, 20 replicates
each; 4 moderators, 6 coded columns, so √p tries 2 columns per split,
0.5 tries 3 and 0.7 tries 4):

| Measure | 'sqrt' (2 of 6) | 0.5 (3 of 6) | 0.7 (4 of 6) |
|---|---|---|---|
| Strong interaction (0.4) found | 1.00 | 1.00 | 0.95 |
| Weak interaction (0.25) found | 0.45 | 0.85 | 0.95 |
| Additive truth: false pairs / all pairs | 0.017 (2 of 120) | 0.025 (3 of 120) | 0.017 (2 of 120) |
| Additive truth: datasets with any false pair | 0.10 | 0.15 | 0.10 |
| Threshold: dose top by SHAP; ALE location within 5 ± 1 | 1.00; 1.00 | 1.00; 1.00 | 1.00; 1.00 |
| Threshold: ALE / PDP step size (truth 0.4) | 0.387 / 0.388 | 0.442 / 0.437 | 0.477 / 0.467 |
| Run time of the pilot | 2.9 min | 3.0 min | 3.1 min |

More columns per split buy power for weak interactions; the false-pair
counts are too small (2–3 of 120) to separate the settings. The step size
is a max − min range, so it grows with noise wiggles as well as with a
sharper step. The null lead rule (part E) was not piloted with 0.5 or 0.7.
'sqrt' was kept at that point. Validation 29f (4.1) replaced the pilot with a
pre-registered paired run.

### A.2 The lead rule and its gates

*Before 1.2.0* any moderator with a positive mean permutation importance was
a lead, whatever the R². On data with no moderator effect that rule flagged
a lead in 0.85–0.95 of datasets (Validation 29, part E).

*Single-split gate (the first version of the 1.2.0 rule).* Leads needed the
R² of one 5-fold study split > 0 and importance positive in ≥ 4 of 5 folds.
Part E was planned as a graded check at ≤ 0.10. The first run gave 0.15 (9
of 60 in a longer run), and the row was made INFO rather than moving the
bar. The gate was then changed on a principle fixed before re-running:
average the R² over 5 repeated 5-fold splits, since the noise of a single
split was the problem. The check was graded again at the original ≤ 0.10,
with no other change.

*Simple gate (earlier builds of 1.2.0): the repeated-split R² > 0.* In the
cell it passed at 0.05 (1 of 20). In a separate run of 60 further
replicates (seeds 20–79), not part of the cell: 0.10 (6 of 60), at the bar;
0.15 (9 of 60) with the single-split gate; 0.90 with the rule before 1.2.0.
Over all 80 replicates it flagged 7 (8.8%). The repeated-split R² was > 0
in 6 of the 60, each of these gave a lead, and 5 of the 6 had R² below
0.04; one dataset gained a lead under the new gate (R² 0.002 repeated,
−0.044 single). A threshold above 0 on the R² (for example 0.05) would have
cut most of these; it was not adopted, because it would have been tuned on
this cell.

Because the gate had been revised after a first failure, and 20 replicates
separate rules poorly (4.1, criteria), the confirmation was Validation
29b's run on 200 fresh seeds, with its rule written before the run: 15 of
200 (0.075; exact 95% interval 0.043–0.121), confirmed. In those datasets
the repeated-split R² was > 0 in 15, every one of them gave a lead, and
none of the other 185 could: on pure noise the fold condition removed no
false lead once the gate was passed.

With fewer studies the simple gate let through more false leads
(Validation 29c, 4.1; the decision rule, written before the run, is that of
Validation 29b: it holds if the share of null datasets with any lead is
≤ 0.10 and the upper end of its exact 95% interval ≤ 0.15). It held only at
40 studies:

| Studies | Null datasets with a lead | Exact 95% interval | Gate R² > 0 | Rule |
|---|---|---|---|---|
| 15 | 37 of 200 = 0.185 | 0.134–0.246 | 43 | does not hold |
| 20 | 28 of 200 = 0.140 | 0.095–0.196 | 28 | does not hold |
| 30 | 24 of 200 = 0.120 | 0.078–0.173 | 24 | does not hold |
| 20, missing values | 36 of 200 = 0.180 | 0.129–0.240 | 38 | does not hold |
| 40, missing values | 18 of 200 = 0.090 | 0.054–0.139 | 18 | holds |
| 40 (Validation 29b) | 15 of 200 = 0.075 | 0.043–0.121 | 15 | holds |

Again every false lead came from a dataset whose gate R² was > 0, and the
fold condition removed false leads only at 15 studies (6 of the 43). With
fewer studies the cross-validated R² is noisier, so on pure noise it lands
above 0 more often. The rule was not changed after this result alone; the
cautions below 40 studies were added (3.5), and stricter gates were
compared in Validation 29d.

*A display fix in an earlier build.* The dashboard's summary sentence and
R² card read the out-of-bag R², so with an out-of-bag R² > 0 and a
repeated-split R² ≤ 0 the dashboard reported a signal beside the caution.
They now show the gate R², with the out-of-bag R² beside it (2.5).

*Choice of the calibrated gate* (Validation 29d, 4.1). Two stricter gates
were compared with the simple gate: (b) the R² is > 0 in at least 4 of the
5 repeats, instead of a mean > 0; (e) the calibrated gate. Decision rule,
written before the run (commit `819df63`): a gate is eligible if its null
rate is ≤ 0.10 with an exact upper bound ≤ 0.15 at every m ∈ {15, 20, 30,
40}; among eligible gates the one with the highest power for dose as a
lead at m = 20 is proposed (ties: (b), the cheaper one). Result: (b) is not
eligible (false-lead rate 0.145 at 15 studies, upper bound 0.202); (e) is
eligible at every m (0.040–0.065) with power 0.995 at 20 studies. The
maintainer adopted (e).

*Power given up.* On the 0.2-step datasets of Validation 29e (√p) the
simple gate would have found dose in 0.895 and 0.980 of datasets at 20 and
40 studies, against 0.620 and 0.905 with the calibrated gate.

*Effect on the example data.* The example data sets (Curtis & Wang,
Konstantopoulos) give R² ≤ 0 and no leads under either gate, so their
results did not change.

### A.3 Interaction screen: pilots of the size cutoff

Check 6 (per pair, graded) and the per-dataset INFO row of part B were
defined after a pilot showed that the per-dataset rate of false pairs is
not near zero. The 5% size cutoff was not changed, because raising it costs
a lot of power. The per-dataset rate depends on the design and the seed: 3
to 20 in 100 over the pilots (30 to 40 datasets each) and the runs of the
cell (0.20 with all columns, 0.10 with √p, 0.15 with 0.5). Pilots of 30
replicates (before 1.2.0, all columns tried per split):

| Cutoff | Additive datasets with a false lead | Weak interaction (0.25) found |
|---|---|---|
| 0.05 | 3–17% | 83–97% |
| 0.09 | 0–3% | 37–40% |

### A.4 Validation 29 run times of earlier builds

- Before part E's repeated-split gate: 5.9 min.
- With the repeated-split gate (25 fits of 200 trees per replicate): 9.5
  and 11.7 min in two runs; part E then took more than half the time.
- With the calibrated gate: 10.4 min, part E 5.9 min (5.4 before). The gate
  simulates only when the gate R² is > 0 (3 null datasets in that run), so
  it adds little on data with no moderator effect.
- With `max_features = 0.5`: 9.6 and 11.0 min (A 0.6, B 1.9, C 1.0, D 0.5,
  E 6.9 in the second run, with other processes on the machine).
- The release code (drop-one primary, commit `e8e4056`), on another, quiet
  machine: 12.6 min (A 0.8, B 2.3, C 1.2, D 0.6, E 7.8), with every result
  unchanged. Each part was about 20% slower, so the machine, not the code,
  accounts for the difference.

### A.5 Other behaviour of earlier builds

- What-if card: after Validation 29b the text said that coverage with fewer
  studies was not yet known; Validation 29c replaced that sentence (3.6).
- Project restore: the saved Step 16b seed was recorded but the benchmark
  always ran with 42; it is now honoured (5).

---

### References (as cited in the notebook)

Apley & Zhu (2020) JRSS-B 82:1059 · Barber, Candès, Ramdas & Tibshirani
(2021) Ann. Stat. 49:486 · Chen & Guestrin (2016) KDD 785 · Dunn, Wasserman
& Ramdas (2023) JASA 118:2491 · Field & Welsh (2007) JRSS-B 69:369 · Friedman
(2001) Ann. Stat. 29:1189 · Goldstein et al. (2015) JCGS 24:44 · Lundberg &
Lee (2017) NeurIPS 30 · Lundberg et al. (2020) Nat. Mach. Intell. 2:56 ·
Pedregosa et al. (2011) JMLR 12:2825 · Roberts et al. (2017) Ecography
40:913 · Van den Noortgate et al. (2013) Behav. Res. Methods 45:576 · Van
Lissa (2020) in *Small sample size solutions*, 186–202. Full entries are in
README §5.

### Further references (cited in this audit only)

- Bates, S., Hastie, T., & Tibshirani, R. (2021). Cross-validation: what
  does it estimate and how well does it do it? arXiv.
  https://doi.org/10.48550/arxiv.2104.00673. Published as: Bates, S.,
  Hastie, T., & Tibshirani, R. (2024). Cross-validation: what does it
  estimate and how well does it do it? *Journal of the American Statistical
  Association*, 119(546), 1434–1445.
  https://doi.org/10.1080/01621459.2023.2197686 (online 15 May 2023;
  details checked against the publisher's Crossref record and PubMed
  Central, PMC11412612).

- Besag, J., & Clifford, P. (1991). Sequential Monte Carlo p-values.
  *Biometrika*, 78(2), 301–304. https://doi.org/10.2307/2337256
- Cramér, H. (1946). *Mathematical methods of statistics*. Princeton
  University Press.
- Hooker, G., Mentch, L., & Zhou, S. (2021). Unrestricted permutation forces
  extrapolation: variable importance requires at least one more model, or
  there is no free variable importance. *Statistics and Computing*, 31(6),
  82. https://doi.org/10.1007/s11222-021-10057-z
- Hope, A. C. A. (1968). A simplified Monte Carlo significance test
  procedure. *Journal of the Royal Statistical Society: Series B
  (Methodological)*, 30(3), 582–598.
  https://doi.org/10.1111/j.2517-6161.1968.tb00759.x
- Lee, Y., Barber, R. F., & Willett, R. (2026). Distribution-free inference
  with hierarchical data. *ACM Journal of Data Science*.
  https://doi.org/10.1145/3786352
- Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., & Wasserman, L.
  (2018). Distribution-free predictive inference for regression. *Journal
  of the American Statistical Association*, 113(523), 1094–1111.
  https://doi.org/10.1080/01621459.2017.1307116
- Spearman, C. (1904). The proof and measurement of association between two
  things. *The American Journal of Psychology*, 15(1), 72–101.
  https://doi.org/10.2307/1412159
- Wright, M. N., & König, I. R. (2019). Splitting on categorical predictors
  in random forests. *PeerJ*, 7, e6339. https://doi.org/10.7717/peerj.6339
