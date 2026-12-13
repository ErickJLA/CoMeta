# Changelog

All notable changes to CoMeta will be documented in this file.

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
