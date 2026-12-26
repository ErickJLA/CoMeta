# Changelog

All notable changes to CoMeta will be documented in this file.

## [1.2.0] - unreleased

The machine-learning release: Steps 16 and 16b and their validations, plus
two additions to Steps 9 and 12 (subgroup prediction intervals in the
Variance Check, and intervals for functions of the estimates). Versions
1.0.1 and 1.1.0 were planned but never released on their own, so every
change since 1.0.0 is listed here. The notebook's `COMETA_VERSION` and
`CITATION.cff` still say 1.0.1 and change to 1.2.0 when the release is
tagged.

Highlights:
- **Steps 9 and 12**: a prediction interval for each subgroup of the model
  with its own variances (Variance Check), and delta-method and Monte Carlo
  intervals for functions of the estimates. These change no earlier result.
- **Step 16, Exploratory Meta-Forest**: one-hot coded categorical moderators;
  half of the columns per split; leads only when a calibrated lead gate
  passes (the forest beats 19 datasets simulated with no moderator effect)
  and permutation importance is positive in at least 4 of 5 held-out folds;
  drop-one importance as the primary importance display; SHAP, ALE and
  partial dependence explanations with an interaction screen; cautions and a
  power note below 40 studies.
- **Step 16b, Predictive Benchmark** (new): meta-regression, meta-forest and
  boosted trees compared on studies they did not see, with a verdict against
  a tree model named before the run, optional nested tuning, and a What-if
  tab with confidence and prediction intervals.
- **Validations 29 and 29b–29g**: simulations with known truths that check
  the explanations, the lead rule, the prediction intervals and each design
  choice above, with every decision rule written before its run
  (docs/ML_AUDIT.md 4.1); run scripts in `validation/scripts/`.

### Added
- Steps 16 and 16b: the largest share of the total weight held by a single
  study, in the Detailed Statistics, with a dashboard caution above 25%.
- Cell 1b: `ml_forest_design`, `ml_level_order`, `ml_study_weight_share`,
  `ml_forest_leads`, `ml_forest_cv_r2` and `ml_cv_plus_floor`.
- **Validation 29b (long, opt-in)**, a new cell after Validation 29, off by
  default (it takes hours). It measures the coverage of the What-if
  confidence interval of the true mean effect at fixed scenarios (meta-
  regression, meta-forest, boosted trees; 200 datasets per truth), and
  confirms Step 16's lead rule on 200 null datasets with seeds no other run
  used. The reporting and decision rules are written in the cell and were
  fixed before the first run. Results (docs/ML_AUDIT.md 3.6, 4.1): the
  lead rule is confirmed (15 of 200 = 7.5%, exact 95% interval 4.3–12.1%);
  the 95% What-if confidence interval under-covers (meta-forest 87.5–92.5%,
  boosted trees 88.5–95%, meta-regression far below nominal when its linear
  form is wrong). The interval method is unchanged.
- **Validation 29c (long, opt-in)**, a new cell after Validation 29b, off by
  default (about 37 CPU-hours). It repeats the key checks with 15, 20 and 30
  studies, and with missing moderator values (MCAR) at 20 and 40 studies;
  rules and seeds were fixed in the cell before the first run. Results
  (docs/ML_AUDIT.md 3.5, 3.6, 4.1, Appendix A.2): the lead rule of that time
  (the simple gate) gives more false
  leads with fewer studies (18.5% at 15, 14% at 20, 12% at 30; 9% at 40 with
  missing values), failing its 10% bar below 40 studies; the CV+ prediction
  interval keeps 97–99% coverage everywhere; the What-if confidence
  interval covers less with fewer studies for every model (meta-forest
  75.5–89% at 15 studies); the verdict "the primary tree model predicts
  better" was wrong on 7.5–9.5% of null datasets at 20–40 studies and 16.5%
  at 15, with √p columns per split (with the release forest: Validation
  29h). No method, threshold or default was changed.
- Cautions below 40 studies: next to Step 16's leads (dashboard, Detailed
  Statistics, Results text and the post hoc note of Steps 9, 12 and 14) and
  next to the Step 16b verdict "the primary tree model predicts better"
  (dashboard, Detailed Statistics, Results text), each quoting the
  false-positive rate measured in Validations 29b–29d and 29h at the simulated
  number of studies nearest to the user's. Cell 1b: `ML_SMALL_STUDY_RATES`,
  `ml_lead_caution` and `ml_verdict_caution`.
- **Validation 29d (long, opt-in)**: compares two stricter gates for the
  lead rule (R² > 0 in at least 4 of 5 repeats; a gate calibrated against
  19 simulations of the intercept-only three-level model) at 15–40 studies,
  with its decision rule fixed before the run. The app's rule is unchanged.
  Result (1,600 datasets): the 4-of-5 gate is not eligible (false-lead rate
  0.145 at 15 studies); the calibrated gate is (0.040–0.065 at every number
  of studies, power 0.995 at 20) and was adopted (below).
- **Validation 29e (long, opt-in)**: tests the calibrated lead gate where
  its assumptions could break, on data with no moderator effect: heavy-tailed
  (t, 3 df) and skewed (log-normal) study effects, within-study variation
  that grows with the sampling variance, shared control groups (covariances
  from Step 6's functions), and missing moderator values; 15, 20 and 40
  studies; plus the gate's power at 20 and 40 studies. 3,600 datasets; its
  reporting rule was fixed before the run. Result: every setting holds
  (false-lead rate 0.025–0.070, largest exact upper bound 0.115); power
  1.00 for a 0.4 step at 20 and 40 studies, 0.62 and 0.905 for a 0.2 step.
- **Drop-one importance** (Step 16): for each moderator, the loss in the
  lead gate's cross-validated R² when the forest is refitted without it
  (same 5 × 5 study folds and seed, so paired; Lei et al. 2018). Shown
  beside permutation importance in the Detailed Statistics, a new Explain
  figure ("Importance: drop-one and permutation"), the Excel report and the
  Methods and Results text (first, since it became the primary display;
  below), with the caveat that it measures a moderator's
  unique contribution (two moderators that stand in for each other can both
  look unimportant). It is not used by the lead rule. It adds 4 × 25 fits of
  200 trees for 4 moderators: 13 s on the Curtis example, 17 s with 40
  studies and 5 moderators.
- **Drop-one importance is Step 16's primary importance display** (after
  Validation 29g): first on the dashboard (card 1, with permutation importance
  below it), in the Detailed Statistics and in the Explain figure
  ("Importance: drop-one and permutation", ordered by drop-one). The lead rule
  is unchanged; the leads card, the Detailed Statistics and the Results text
  say that leads come from the calibrated gate and permutation importance.
  When the lead gate fails, card 1 shows no drop-one bars, only a sentence
  that the importance values aren't meaningful here (see the Explain tab);
  the importance figure and the Detailed Statistics keep them, with the
  weak-fit caution ("may describe noise"): with R² ≤ 0
  an irrelevant moderator can show a positive drop, because removing it
  lets the forest overfit more (docs/ML_AUDIT.md 2.1; on the Curtis example
  a random `year` has the largest drop, +0.117).
- **Notes on associated moderators** (Step 16): a lead with drop-one
  importance ≤ 0 gets a note that it may be standing in for a correlated
  moderator, naming the selected moderator it is most associated with
  (Spearman ρ for two numeric moderators, Cramér's V for two categorical, the
  correlation ratio of ranks for one of each); when two selected moderators
  have |value| ≥ 0.7, the importance displays note that drop-one can
  understate both.
- **Validation 29g (long, opt-in)**: drop-one against permutation
  importance at 20 and 40 studies, 200 datasets per design: a threshold in
  dose, and the same with an irrelevant `dose2` correlated with dose
  (ρ ≈ 0.7). Its reporting rule was fixed before the run. Result: both
  measures put dose first in every dataset; the irrelevant dose2 ranked
  above the noise moderators in 0.35 / 0.31 of datasets with drop-one
  against 0.665 / 0.58 with permutation (20 / 40 studies); no substitution
  with either. All three rules hold, so drop-one is recommended as the
  primary display, and the maintainer agreed (below).
- **Validation 29h (long, opt-in)**: the What-if confidence interval and
  the benchmark verdict again, with the release forest (0.5), on the data
  seeds of Validations 29b and 29c, so each result is paired with a √p one
  (4,800 datasets, 26.9 CPU-hours). Its reporting rule was fixed before the
  run. Results (docs/ML_AUDIT.md 3.5, 3.6, 4.1): all 2,400 forest intervals
  were identical to the √p ones (the What-if forest has 2–4 coded columns,
  where √p and 0.5 try the same number), so `ML_WHATIF_CI_COVERAGE` is
  unchanged; the verdict "the primary tree model predicts better" on null
  data fell to 13% at 15 studies, 6.5% at 20, 7.5% at 30 and 8.5% at 40
  with missing values (√p: 16.5%, 7.5%, 9%, 9.5%), and on a threshold rose
  to 88–98% (√p: 78.5–95%). `ML_SMALL_STUDY_RATES['verdict_trees_null']`
  and the verdict caution now quote 29h. No method, threshold or default
  changed.
- **Run scripts** for Validations 29c to 29h in `validation/scripts/`
  (`run_validation.py`: run, split across processes, pool), with the seeds,
  run times and the commit each result was made at.
- **Validation 29f (long, opt-in)**: Step 16's forest with 3 of 6 coded
  columns per split (`max_features = 0.5`) against √p, paired on the same
  data at 20 and 40 studies, with the calibrated gate: false leads, power
  for a threshold and for the weak interaction. Its decision rule was fixed
  before the run; the default stays √p unless the maintainer agrees.
  Result (1,000 paired datasets, plus Validation 29 with 0.5: 17 PASS): all
  four rules hold. Null false leads 0.055 and 0.025 (√p 0.040 and 0.035) at
  20 and 40 studies; threshold found in every dataset with both; weak
  interaction found in 0.47 and 0.87 (√p 0.27 and 0.69). 0.5 was adopted
  with the maintainer's agreement (Changed).
- **Calibrated lead gate** (Step 16): a moderator can be a lead only when the
  forest's repeated-split cross-validated R² is > 0 and above the same R² on
  each of 19 datasets simulated from the intercept-only three-level model,
  fitted by REML on the analysed rows with Step 6's covariance blocks (two-
  level model if that fails; no leads, with a note, if both fail). Early
  stopping: none is simulated when R² ≤ 0, and the simulation stops at the
  first null R² that reaches the observed one. Seeds `random_state + 5000 +
  b`. The Detailed Statistics show the verdict, "k of 19", the largest null
  R² and the null model; the results and the project file store them. The
  same gate decides the leads and every "may describe noise" caution, and
  the cautions say why the gate failed. Cell 1b: `ML_LEAD_GATE`
  (`'calibrated'`; `'simple'` kept for comparison and the validation cells),
  `ml_forest_lead_gate`, `ml_forest_null_model`, `ml_forest_vcv_blocks`,
  `ml_forest_null_y`, `ml_forest_gate_calibrated`, `ml_forest_gate_summary`,
  `ml_forest_gate_reason`, `ml_forest_result_leads`. The example data sets
  give R² ≤ 0 and no leads under either gate. Step 16 takes longer when the
  gate is close to passing or passes (about 1 extra minute with 40 studies on
  one core).
- Validation 29: a graded check with fewer than 5 replicates (time budget)
  is **INCOMPLETE** instead of INFO, and never counts as a pass; the
  validation summary lists Validation 29 as INCOMPLETE. The summary line
  gives the run time and the replicates completed per part.
- Step 16b What-if: next to the confidence interval, the card, the Detailed
  Statistics and the Methods text give the coverage measured in Validation
  29b with 40 studies for the chosen model (meta-forest 87.5–92.5%, boosted
  trees 88.5–95%, meta-regression 90.5–94% when its linear form is right and
  as little as 3% next to a step; not measured for the tuned boosted trees).
  After Validation 29c, the coverage quoted is the one at the simulated
  number of studies (15, 20, 30 or 40) nearest to the number of complete
  studies (`ml_whatif_ci_coverage_studies`).
- Step 16b What-if: a caution ("Linear form in doubt") on the card, in the
  Detailed Statistics and in the Methods text when a scenario uses the
  meta-regression although the benchmark verdict is that the primary tree
  model predicts better.
- Cell 1b: `ML_WHATIF_CI_COVERAGE`, `ml_whatif_ci_coverage_text` and
  `ml_whatif_mv_caution`.
- Cell 1b: `ml_forest_gate_r2` and `ml_forest_r2_positive`: the one R² that
  decides Step 16's leads and its "may describe noise" cautions.
- Step 16b: a **Seed** field (default 42) for the folds and models. The seed
  is saved in the project file and used again on restore (before, it was
  saved, but the benchmark always ran with 42).
- Cell 1b: shared helpers for predictive models (`ml_prepare`, `ml_weights`,
  `ml_study_folds`, `ml_cross_validate`, `ml_oof_metrics`, `ml_study_check`,
  `ml_study_level_moderators`): canonical rows, random-effects weights,
  repeated cross-validation that holds out whole studies, and weighted
  out-of-fold R², RMSE and MAE against the training-fold weighted mean.
- Step 16: cross-validated R², RMSE and MAE (studies held out) in the
  Detailed Statistics; the moderators that never vary within a study; a
  warning below 30 studies, and no forest below 10 studies.
- Step 16, explanations of the fitted forest (new **📈 Explain** tab and a
  dashboard card "How do the moderators act?"): SHAP values computed on the
  meta-forest itself (exact for trees; Lundberg & Lee 2017; Lundberg et al.
  2020), the direction and shape of each moderator, accumulated local effects
  (Apley & Zhu 2020), partial dependence (Friedman 2001) and ICE curves
  (Goldstein et al. 2015). Figures: SHAP summary (beeswarm), SHAP dependence,
  ALE, partial dependence + ICE, with size presets, shared figure options,
  captions and plot recipes. Missing moderator values are shown apart.
- Step 16, interaction screen: each moderator's strongest partner in the full
  forest and in 5 lighter forests refitted without one fifth of the studies;
  a pair is reported only when it is mutual, first in at least 4 of 5
  subsamples from both sides, and moves the predictions by at least 5% of
  their spread. In simulations (Validation 29) it found a true two-way
  interaction every time and a weaker one in about half of the datasets; on
  an additive truth it highlighted about 2% of all possible pairs (3 to 20
  datasets in
  100 showed at least one false lead, depending on the design and the seed),
  so highlighted pairs are leads to test.
- Step 16: Results text (cross-validated R², leads, directions,
  interactions), with a caution when the forest predicts no better than the
  mean; an Excel report (Detailed Statistics, *Permutation Importance*,
  *Moderator Effects*, *SHAP Values*); the project file's key results add the
  cross-validated R², the mean |SHAP| values and the highlighted interactions.
- Steps 9, 12 and 14: a "post hoc test" note when a moderator tested there
  was flagged by the meta-forest in the same session.
- **Step 16b – Predictive Benchmark** (new cell after Step 16). Compares the
  weighted mean, the multilevel meta-regression with linear terms, the
  meta-forest and boosted trees (XGBoost; native unordered categorical
  splits, fixed settings) on the same complete-case rows and the same
  repeated 5-fold folds that hold out whole studies (5 or 10 repeats).
  Reports weighted R² (against the training-fold mean), RMSE and MAE with
  their range over repeats and how often each model beats the
  meta-regression; a plain-words verdict; a leakage check (the tree models
  with random row splits); when rows were dropped for missing moderators, a
  reference row with boosted trees on all rows (missing values kept); and
  XGBoost's exact tree SHAP values. The meta-regression never stops the
  benchmark: a level missing from a training fold is predicted at the average
  level, and a fold where it cannot be fitted falls back to the mean; both are
  logged. Dashboard, figure (scores per repeat) with recipe, Detailed
  Statistics, Methods/Results text, Excel report (scores per repeat,
  held-out predictions, fold log) and project-file support.
- **Step 16b, 🔮 What-if tab**: predicts the effect size for chosen moderator
  values (form pre-filled with medians and most frequent levels) with the best
  benchmark model or another one (meta-forest, boosted trees,
  meta-regression), with a caution when that model's cross-validated R² ≤ 0.
  Reports the prediction, a cluster-bootstrap CI (Field & Welsh 2007) and a
  grouped CV+ prediction interval for a new study (Barber et al. 2021; each
  study weighted once, Dunn et al. 2023), on the analysis scale and, for log
  ratios, logit proportions and Fisher's z, on the original scale. Flags values
  outside a moderator's observed range and sparse combinations (fewer than 3
  studies within Gower distance 0.10). Scenarios are listed in a table, the
  Detailed Statistics, the Results text and the Excel report. In simulations
  the 95% prediction interval covered 96–97% of new studies for all three
  models.
- **Step 16b, optional tuning** (checkbox, off by default; greyed out below
  20 studies, with an estimated run time). Adds boosted trees tuned by nested
  cross-validation: in each outer training set, an inner 3-fold
  cross-validation holding out whole studies, scored by the weighted MSE with
  the random-effects weights, picks one of 12 settings (depth 2/3/4, learning
  rate 0.03/0.1, minimum child weight 3/10). The meta-forest is not tuned.
  The Detailed Statistics report the settings chosen per outer fold, the most
  frequent value of each and the most frequent combination, and the R² gain
  over the fixed settings with a verdict (improved: ≥ 0.02 in ≥ 80% of the
  repeats). Also in the dashboard notes, the Methods/Results text, the Excel
  report (*Tuning* sheet), the What-if tab and the project file. In the
  What-if tab the tuned trees keep the settings tuned on all rows: the
  bootstrap and CV+ refits do not repeat the tuning, and the card, the
  Detailed Statistics and the Methods text say so.
- **Validation 29: Machine learning, simulation** (new cell before the
  summary; no R needed; about 10 min, time budget `V29_MAX_MINUTES`).
  Simulated three-level data with known truths, 20 datasets each. It checks
  that SHAP, ALE and partial dependence locate a threshold; that the
  interaction screen finds true two-way interactions and rarely highlights
  pairs on an additive truth (the share of datasets with a false lead is
  reported); that the 95% grouped CV+ prediction interval covers new
  studies (96.5–97.8% for the meta-regression, meta-forest and boosted
  trees); and that study folds never split a study, while row-wise folds
  overstate R² when a moderator identifies the study (R² −0.13 holding out
  studies against +0.24 row-wise, with no true effect); and that, with no
  moderator effect, Step 16's lead rule flags a moderator in at most 10% of
  datasets (5%, 1 of 20; 6 of 60 in a longer run; graded). 17 graded checks.
  Also reported, not graded: the same rule with a single split's R² as the
  gate (15%) and the earlier rule (90–95%). The lead check was first run
  with a single-split gate, gave 15% and was made INFO rather than moving
  the bar; it is graded again, at the planned ≤ 10%, after the gate was
  changed to the repeated-split R².
- README: a short machine-learning workflow (Steps 16 → 16b → What-if), a
  *Machine learning* paragraph in the Statistical methods with the
  simulation results, and the machine-learning references.
- Cell 1b: the benchmark (`ml_benchmark`) and its parts (`ml_mv_design`,
  `ml_mv_fit_predict`, `ml_study_blocks`, `ml_xgb_frame`, `ml_xgb_fit`,
  `ml_xgb_contributions`, `ml_xgb_tune`); the meta-forest (`ClusterBootstrapForest`,
  `ml_forest_pipeline`), its τ² (`ml_null_tau2`) and the candidate moderators
  (`ml_candidate_moderators`) moved here from Step 16 so both steps use the
  same code (Step 16's results are unchanged, bit for bit).
- References: Chen & Guestrin (2016) for XGBoost; Roberts et al. (2017) for
  cross-validation that holds out groups; Barber et al. (2021), Dunn et al.
  (2023) and Field & Welsh (2007) for the what-if intervals.
- `shap` (optional) and `xgboost` (optional, for Step 16b) in
  `REQUIRED_PACKAGES`.
- Unit tests for the one-hot forest (renaming levels changes nothing; SHAP
  summed per moderator), the lead rule, the study weight share and the CV+
  coverage floor.
- Unit tests for drop-one importance (paired folds, repeatability, a clear
  step, noise, duplicated moderators), the association measures (Spearman ρ,
  Cramér's V, correlation ratio of ranks) and the two drop-one notes.
- `run_validation.py unit` (`validation/scripts/`): every unit test headless,
  with the cells they check loaded first.
- `docs/RELEASE_CHECKLIST_1.2.0.md`: the hand checks in Colab for this
  release (every new card, caution and option, below 30 and at 40 or more
  studies), with `validation/scripts/make_check_data.py` for the simulated
  25- and 45-study datasets it uses.
- Unit tests for the predictive-model helpers and the benchmark (unseen levels,
  fold fallback, unordered categories in XGBoost, same complete rows) and the
  what-if predictor (defaults, extrapolation flags, interval coverage,
  reproducibility) and the nested tuning (inner folds hold out whole studies,
  same choice every run, off by default, skipped below 20 studies).

- Step 9, Variance Check: each subgroup of the model with its own τ² and σ²
  now has a prediction interval (mean ± crit(df) · √(SE² + τ²_g + σ²_g), the
  same formula as the shared model). It is shown in the Variance Check tab,
  the Detailed Statistics, the publication text and the Excel *Variance Check*
  sheet; the orchard plot (Step 11, "Own variances per subgroup") uses it.
- Steps 9 and 12: an optional panel in the Detailed Statistics tab gives
  confidence intervals for functions of the estimates (for example a ratio of
  two subgroup means, a share, or the percent change of a lnRR coefficient):
  a delta-method interval (Oehlert 1992; CR2 covariance, Satterthwaite df of
  the linearised contrast) and a Monte Carlo percentile interval (Krinsky &
  Robb 1986; settable draws and seed). In Step 9 it covers the shared model
  and the model with subgroup-specific variances. The results join the
  Detailed Statistics, the publication text, a new Excel sheet *Functions of
  Estimates* and the project file's key results (not recomputed on restore).
- Unit tests for the new prediction intervals and functions of estimates.
### Changed
- **Step 16 forest: half of the columns per split.** Each split now tries
  half of the coded columns (`ML_FOREST_MAX_FEATURES = 0.5`) instead of √p.
  Validation 29f compared the two on 1,000 paired datasets, with its rule
  written before the run: the same false-lead rate and threshold power, and
  the weak interaction found more often (0.47 against 0.27 with 20 studies,
  0.87 against 0.69 with 40). This changes the meta-forest's numbers in
  Steps 16 and 16b. It was validated with 6 coded columns only; with many
  more, the trees are more alike (docs/ML_AUDIT.md 6.2, item 6).
- **Power note below 40 studies.** The "What to do next" card, the Detailed
  Statistics and the Results text of Step 16 say "No lead does not mean no
  effect: with about 20 studies, weak moderator effects and interactions are
  often missed." The interaction screen (Detailed Statistics and the SHAP
  dependence caption) says the same of interactions. Validation 29e: a 0.2
  step was a lead in 62% of datasets with 20 studies.
- **Step 16 and 16b meta-forest: one-hot coded categorical moderators and
  √p columns per split.** Categorical moderators were coded as integers in
  alphabetical order, so the trees split them as if ordered and the result
  could depend on what the levels were called. They are now one-hot coded
  (one column per level, unseen levels as all zeros), and the SHAP values of
  a moderator's level columns are summed back to one value per moderator.
  Renaming the levels leaves the forest unchanged (a unit test checks this).
  Each split then tried √p of the p columns, as in a random forest, instead
  of all of them (which made it bagged trees); √p was later replaced by half
  of the columns (above). Both change the meta-forest's numbers in Steps 16
  and 16b compared with 1.0.0.
  In Validation 29, √p made the threshold curves more faithful (a step of
  0.39 for a true 0.4, against 0.51 before) and halved the false interaction
  pairs (1.7% against 3.3%), at a cost in power for a weak interaction
  (0.45 against 0.90).
- **Step 16 leads.** A moderator is flagged for a post hoc test (the
  dashboard's "What to do next", the Results text and the post hoc note of
  Steps 9, 12 and 14) only when the forest's cross-validated R² > 0 AND its
  permutation importance is positive in at least 4 of the 5 held-out folds
  (or it is part of a highlighted interaction). Before, any positive mean
  importance was enough. The R² for this gate is the mean over 5 repeated
  5-fold study splits, with 200-tree forests in the folds (the main forest
  keeps 500 trees), because the R² of a single split moves with how the
  studies fall into folds; the Detailed Statistics show it beside the
  single-split R², and the project file stores it. Step 16 takes longer
  (25 extra fits of 200 trees). The dashboard's summary sentence and its R²
  card now use this same R² (they used the out-of-bag R², so with an
  out-of-bag R² > 0 and a cross-validated R² ≤ 0 the dashboard reported a
  signal next to the "may describe noise" caution); the out-of-bag R² is
  shown beside it. Results, leads and stored key results are unchanged. The Detailed Statistics list the number of positive
  folds per moderator and the leads. When the cross-validated R² ≤ 0, a
  caution is shown above every figure of the Explain tab (SHAP, ALE, partial
  dependence) and in each caption.
- **Step 16b verdict.** The verdict now compares the meta-regression with one
  tree model named before the run (new *Primary tree model* option: the
  meta-forest by default, or boosted trees; saved in the project file). The
  other tree models are reported as secondary comparisons. Before, the best
  of up to three tree models was compared with the meta-regression, which
  favoured the trees by selection.
- **Step 16b What-if.** The bootstrap confidence interval is labelled
  approximate (it reflects refitting variability, not the smoothing bias of
  the trees). The card, the Detailed Statistics and the Methods text state
  the worst-case coverage of K-fold CV+ for the actual number of studies
  (Barber et al. 2021: about 75% for a 95% interval with 40 studies and 5
  folds; the 1 − 2α bound is for jackknife+), next to the near-nominal
  coverage seen in simulation. The model dropdown now defaults to the
  primary tree model named before the run (before: the highest-R² model),
  so the default involves no choice by score; it marks the primary and the
  highest-R² model, and a note says when another model was chosen that the
  choice is not reflected in the intervals.
- Step 16 gives the same numbers for the same data in every session. Before,
  the importance scores and the out-of-bag R² moved in the 2nd–3rd digit
  after a project file was restored, or when the rows or the ticked
  moderators came in a different order: the trees reacted to rounding noise
  in τ² and in the effect sizes. The inputs are now rounded (8 significant
  digits; τ² to 4) and put in a fixed order. The folds of the permutation
  importance are now drawn by CoMeta (balanced, seeded) instead of
  scikit-learn's GroupKFold. Both changes alter Step 16's numbers once
  compared with 1.0.0 (the ranking on the test data is unchanged).

### Fixed
- Validation 11 (unit tests): 18 tests of code defined in Steps 9, 12, 14 and
  19 failed with a NameError when those steps had not been run in the
  session. They are now skipped, with the step to run as the reason, and the
  banner names the steps; with the steps run (or with `run_validation.py
  unit`), all tests run and pass.
- Validation 12 attached R's `metaforest` package, whose own `coef_test()`
  hid clubSandwich's: every later validation that calls `coef_test()`
  (Validations 16–19, 21, 23, 26) then stopped with "unused arguments (vcov =
  "CR2", ...)". It now calls `metaforest::MetaForest()` without attaching the
  package.

## [1.0.0] - 2026-12-02
- Initial public release of CoMeta.
