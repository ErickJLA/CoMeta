# Changelog

All notable changes to CoMeta will be documented in this file.

## [1.1.0] - unreleased

### Added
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
  their spread (in simulations, this rejected the spurious pairs a forest
  fits to an additive truth and kept a real interaction).
- Step 16: Results text (cross-validated R², leads, directions,
  interactions), with a caution when the forest predicts no better than the
  mean; an Excel report (Detailed Statistics, *Permutation Importance*,
  *Moderator Effects*, *SHAP Values*); the project file's key results add the
  cross-validated R², the mean |SHAP| values and the highlighted interactions.
- Steps 9, 12 and 14: a "post hoc test" note when a moderator tested there
  was flagged by the meta-forest in the same session.
- `shap` (optional) and `xgboost` (optional, for Step 16b) in
  `REQUIRED_PACKAGES`.
- Unit tests for the predictive-model helpers.

### Changed
- Step 16 gives the same numbers for the same data in every session. Before,
  the importance scores and the out-of-bag R² moved in the 2nd–3rd digit
  after a project file was restored, or when the rows or the ticked
  moderators came in a different order: the trees reacted to rounding noise
  in τ² and in the effect sizes. The inputs are now rounded (8 significant
  digits; τ² to 4) and put in a fixed order. The folds of the permutation
  importance are now drawn by CoMeta (balanced, seeded) instead of
  scikit-learn's GroupKFold. Both changes alter Step 16's numbers once
  compared with 1.0.1 (the ranking on the test data is unchanged).

### Fixed
- Validation 12 attached R's `metaforest` package, whose own `coef_test()`
  hid clubSandwich's: every later validation that calls `coef_test()`
  (Validations 16–19, 21, 23, 26) then stopped with "unused arguments (vcov =
  "CR2", ...)". It now calls `metaforest::MetaForest()` without attaching the
  package.

## [1.0.1] - unreleased

### Added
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
- No existing result changes: earlier analyses give the same numbers.

## [1.0.0] - 2026-12-02
- Initial public release of CoMeta.
