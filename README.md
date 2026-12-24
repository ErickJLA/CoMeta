# CoMeta: Three-Level Meta-Analysis in Google Colab

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/ErickJLA/CoMeta/blob/main/CoMeta.ipynb)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24766307.svg)](https://doi.org/10.5281/zenodo.24766307)

CoMeta is a point-and-click meta-analysis notebook for Google Colab. It fits
**three-level random-effects models** (effect sizes nested within studies) with
cluster-robust (CR2) inference. It covers the whole workflow: data import,
effect-size calculation, subgroups, meta-regression, splines, publication bias,
sensitivity analyses and publication-ready figures. You need no coding: every
step is a form with buttons and drop-downs.

CoMeta is a **glass-box** tool. The statistics are written out in the notebook
cells rather than hidden in a compiled package, so you can read how every
number is computed. Every step reports the settings it used and generates
Methods/Results text you can adapt for a manuscript. During development the
results were checked against the R packages `metafor`, `clubSandwich` and
`MetaUtility`.

**Highlights**
- From raw data to the three-level model: effect sizes, missing-SD imputation
  with a sensitivity check, and automatic detection of shared control groups
  with their sampling covariances.
- **Proportion of meaningful effects** (Step 9b): the share of true effects
  that are meaningful increases, decreases or negligible for a threshold you
  choose, overall and per subgroup, extended to the three-level model.
- Publication bias for dependent effect sizes: multilevel Egger's test,
  a time-lag (decline effect) test, with PET-PEESE and trim-and-fill as
  sensitivity analyses.
- **Derived columns** (Step 2b): transformed moderators, the within- and
  between-study parts of a moderator, combined labels, flags, harmonised
  labels and formulas, built from rules that are saved with the data.
- Reproducibility: one **project file** holds the data and every analysis you
  save, each with a name, a note, its settings and its key results, so any of
  them can be restored and run again (see
  [Section 4](#4-saving-and-reproducing-an-analysis)); a **plot recipe** (one
  file per figure) redraws any figure exactly, without re-running the analysis.
- Publication-ready figures with page-size presets (full page, half page or
  one column, slide) that balance font and marker sizes, and generated
  Methods/Results text with references.

---

## Contents

1. [Getting started](#1-getting-started)
2. [Preparing your data](#2-preparing-your-data)
3. [Step-by-step manual](#3-step-by-step-manual)
4. [Saving and reproducing an analysis](#4-saving-and-reproducing-an-analysis)
5. [Statistical methods](#5-statistical-methods)
6. [Outputs](#6-outputs)
7. [Troubleshooting](#7-troubleshooting)
8. [Validation suite (for developers)](#8-validation-suite-for-developers)
9. [Citation, license and contact](#9-citation-license-and-contact)

---

## 1. Getting started

1. Click **Open in Colab** above. You need a Google account. Use
   *File → Save a copy in Drive* if you want to keep your own copy.
2. Run **Cell 1 (Environment Setup & Core Functions)** and then **Cell 1b
   (Statistical Engine)**. These two cells define everything the other cells
   use, and they must run first in every session. Each ends with a status line:
   - Cell 1: **Environment ready**, or amber **Environment incomplete** if a
     package is missing (outside Colab), with how many package versions
     differ from the tested set.
   - Cell 1b: **Statistical engine ready** after a self-test that refits the
     BCG vaccine trials and reproduces the published estimates
     (τ² = 0.3132, μ = −0.7145, SE = 0.1798). If the self-test fails, the line
     turns red: check the package versions before trusting any result.
   - Cell 1 installs missing packages at the tested versions.
   - If a package that is already installed has a different version, Cell 1
     keeps it, so you do not need to restart. The differences are listed in the
     log of Step 27 and recorded in the project file and the validation export.
3. Run the remaining cells **in order** (Step 2, Step 3, ...). Each cell shows
   a form; make your choices and click its button before moving on. Cells that
   depend on an earlier step tell you which step is missing.

If the Colab runtime restarts (or you reconnect after a timeout), all results
are lost: run Cells 1 and 1b again, then continue. Save your analyses to a
project file (see [Section 4](#4-saving-and-reproducing-an-analysis)) to restore
them instead of redoing the steps by hand.

**Try it first with a built-in example.** Step 2 has a *Built-in Examples* tab
with five classic datasets:

| Example | Data type | Good for |
|---|---|---|
| Binary (BCG Vaccine, Tuberculosis; Colditz et al. 1994) | Events / non-events | log OR, log RR, RD |
| Continuous (Normand 1999, Stroke Rehab) | Means / SDs / N | Hedges' g, MD |
| 3-Level Pre-Calculated (Konstantopoulos 2011) | Effect + variance | Three-level model |
| Meta-Regression / Splines (Raudenbush 1984; Raudenbush & Bryk 1985) | Effect + variance | Moderators, splines |
| Ecology Continuous (Curtis & Wang 1998, Plant CO₂) | Means / SDs / N | lnRR, subgroups, shared controls |

The examples are the `dat.bcg`, `dat.normand1999`, `dat.konstantopoulos2011`,
`dat.raudenbush1985` and `dat.curtis1998` datasets of the R package
[metadat](https://CRAN.R-project.org/package=metadat); the original studies
are listed under [References](#references).

---

## 2. Preparing your data

Use **one row per effect size** (one comparison or observation). Rows from the
same paper share the same study ID; this is what defines the three-level
structure. Any other columns (species, habitat, method, year, dose, ...) can be
used as moderators and filters.

You choose the data type in Step 2 and map your columns to the fields below.
CoMeta guesses the mapping from common column names (listed in brackets), and
you can change any of them.

**Raw continuous data (means, SDs, sample sizes)**

| Field | Meaning | Recognised names |
|---|---|---|
| Study ID | Paper / study label | `id`, `study`, `study_id`, `paper`, `author` |
| Treatment mean, SD, n | Experimental group | `xe`, `sde`, `ne` (also `mean_e`, `sd_e`, `n_e`, ...) |
| Control mean, SD, n | Control group | `xc`, `sdc`, `nc` (also `mean_c`, `sd_c`, `n_c`, ...) |

**Raw binary data (2×2 tables)**

| Field | Recognised names |
|---|---|
| Study ID | as above |
| Treatment events / non-events | `events_e`, `nonevents_e` (also `a`, `b`) |
| Control events / non-events | `events_c`, `nonevents_c` (also `c`, `d`) |

**Correlations (r and n)**

| Field | Recognised names |
|---|---|
| Study ID | as above |
| Correlation coefficient (r) | `ri`, `r`, `cor`, `corr`, `correlation`, `pearson_r`, `rho` |
| Sample size of the correlation (n) | `ni`, `n`, `n_total`, `sample_size` |

One row per correlation. CoMeta converts each r to Fisher's z in Step 6
(z = ½ ln((1 + r)/(1 − r)), sampling variance 1/(n − 3)); you do not compute z
yourself. r must be between −1 and 1 (not a percentage, not r²) and n above 3.

**Pre-calculated effect sizes**

| Field | Recognised names |
|---|---|
| Study ID | as above |
| Effect size | `yi`, `effect_size`, `es`, `hedges_g`, `lnrr`, `smd`, `g`, `d` |
| Variance **or** standard error | `vi`, `variance`, `var` / `se`, `standard_error` |
| Total sample size (optional) | `n_total`, `n`, `sample_size` |

**Optional columns**

- `year`: publication year, needed for the time-lag test (Step 19b) and the
  cumulative meta-analysis (Steps 24 and 26).
- `latitude` / `longitude` (decimal degrees) and/or `country`: needed for the
  map (Step 25). You map these in Step 2.

Numeric fields are checked when you confirm the mapping: text in a numeric
column is reported, and rows with unusable required values are removed and
listed.

---

## 3. Step-by-step manual

Steps 2–7 are the core workflow. Steps 8 onward are optional and can be run in
any order once Step 7 is done, except that each visualization step needs its
execution step first (e.g. Step 10 needs Step 9). Step 9b uses the overall model
of Step 7 and, if Step 9 was run, the subgroups.

### Data preparation

**Step 2 – Data Ingestion.** Four tabs:
- *Google Sheets*: connect your Google account, type the spreadsheet name, pick
  the worksheet and load it.
- *Upload Excel/CSV*: upload a file and pick the sheet.
- *Project*: open a project file, see its saved analyses and restore one (see
  Section 4).
- *Built-in Examples*: load one of the example datasets.

After loading, choose the data type (raw continuous, raw binary, correlations
or pre-calculated), check the column mapping, map the optional geographic columns
and click **Confirm Mapping & Finalize Data**.

**Step 2b – Derived Columns (optional).** Build new columns from rules instead
of editing the spreadsheet. Choose what to do, fill in the form and click
**➕ Add column**; each rule adds a column and never changes an existing one.
- *Transform a column*: log10, natural logarithm, square root, square, multiply
  or divide by a number, centre on the overall mean, centre within a group,
  standardise, or cut into categories at the cut points you give. Values with
  no logarithm (0 or below) become missing, and the step says how many.
- *Split into between- and within-group parts*: for a moderator that varies
  inside studies, the **between** column is its mean in each group (usually
  the study) and the **within** column is each row's difference from that
  mean. With both in a meta-regression (Step 12), the within slope compares
  effect sizes of the same study and the between slope compares studies,
  which can differ in many other ways. The step reports in how many groups
  the moderator varies.
- *Combine columns into one label*: e.g. `Replete_Growth` from nutrient status
  and hormone group, so one subgroup run gives all the cells. Choose two to
  four columns, each in its own dropdown: they need not be next to each other
  in the data, and the label follows the order you choose. The form shows how
  many labels result, with examples.
- *Flag rows by a condition*: a yes/no column (equal to, one of, contains,
  larger or smaller than, missing). A sensitivity analysis is then a filter on
  that column in Step 3.
- *Harmonise labels*: replace variants by one label (`old label = new label`,
  one per line); labels not listed stay as they are.
- *Formula from several columns*: arithmetic with column names, numbers,
  `+ - * / **`, parentheses and the functions `log`, `ln`, `log10`, `log2`,
  `sqrt`, `exp`, `abs`, `min`, `max`, e.g. `sqrt(1/ne + 1/nc)` or
  `content_pct / 100`. You can build it with buttons (*Insert column*, the
  signs, the functions, *Undo*, *Clear*) or type it. While you write, the line
  under the formula shows the result for the first rows and how many rows get
  a value, or says what is still wrong (a parenthesis not closed, a column
  name that does not exist with the closest names, a decimal comma). The signs
  × ÷ − ^ ² are understood. A column name with spaces goes between backticks
  (the *Insert column* button adds them). A formula that gives no value in any
  row is not added. Formulas are read by a small parser, not run as code.

Rules are applied in order, so a rule can use a column made by an earlier one
(`log10_dose`, then `log10_dose_c`, then `log10_dose_c_sq`). The list shows
each rule in words with the number of rows that got a value, and a preview
shows the new columns next to the ones they come from. Removing a rule also
removes the rules that need its column. After any change, run Step 3 and the
following steps again.

The rules are saved with the data in the project file and listed at the end of
every Detailed Statistics table.

**When the data change.** Under the list, **💾 Save rules file** downloads the
rules of the current data as one small file (`DerivedColumns_rules.json`; it
also lists each rule in words). Load the new data in Step 2, come back to this
step and click **📂 Load rules**: choose that rules file, or a project file
(the rules of its newest data version with derived columns are used). The
columns are built again on the data loaded now; a rule whose column is not in
the new data is left out, and the step says which. In the same session this
step also offers to apply the rules of the data loaded before, and the rules
of a data version in the open project. After a
restore, the step recomputes the columns from the rules and says whether they
are identical to the saved ones.

Because a rule cannot change an existing column, effect sizes and their
variances cannot be altered here. A correction that changes an effect size
also changes its sampling variance, so it does not belong in a formula column.

**Step 3 – Global Filtering.** The same for raw and pre-calculated data. Two tabs:
- *Subset filters*: restrict the analysis to part of the data. Add one or more
  filter variables and tick the levels to keep; the counts per level are shown.
  Every later step uses the filtered data. (With pre-calculated data the effect
  size and variance columns are not offered as filters.)
- *Common row set* (optional): choose moderators that must be complete. Rows
  missing any of them are removed **for all analyses**, so that the overall
  model, subgroups and meta-regressions are all fitted on exactly the same
  rows and can be compared directly. Leave it empty to let each analysis use
  all rows available for its own variables.

Click **Save Configuration**.

**Step 4 – Data Cleaning & Pre-processing.** Runs automatically. It applies the
Step 3 filters, tidies text categories, checks the data for the effect-size
calculation and reports what was kept (*Data Summary*) and what was removed and
why (*Removed Data*). With pre-calculated data it only takes the Step 3 rows
and removes rows without a study ID. If you saved filters in Step 3 and then
loaded other data in Step 2, it stops and asks you to run Step 3 again.

**Step 5 – Effect Size Selection & Diagnostics.** CoMeta looks at your data
(signs, zeros, sample sizes, spread) and recommends an effect size, explaining
why (*Recommendation*, *Data Patterns* and *Decision Logic* tabs). You can
accept it or pick another:

| Data type | Effect sizes available |
|---|---|
| Raw continuous | log Response Ratio (lnRR), Hedges' g, Cohen's d, Mean Difference (MD), log Coefficient of Variation Ratio (lnCVR) |
| Raw binary | log Odds Ratio, log Risk Ratio, Risk Difference, logit Proportion |
| Correlations (r and n) | Fisher's z |
| Pre-calculated | used as supplied |

The **small-sample bias correction** checkbox (lnRR and lnCVR only) is on by
default and applies the second-order corrections of Lajeunesse (2015). For log-scale effect sizes
(lnRR, lnCVR, log OR, log RR) results are also shown back-transformed as ratios
(fold-change).

**Step 6 – Effect Size Calculation.** Computes the effect sizes and their
sampling variances.
- *Missing SDs*: impute with the median CV; impute with the pooled CV of
  Nakagawa et al. (2023) (missing cases only), or replace all SDs with it
  (all cases); or drop the rows. The pooled CV is the sample-size-weighted mean
  CV within each study, averaged across studies with weights equal to each
  study's mean sample size, then squared (separately for treatment and control
  groups). The method of pre-release versions (the root of the (n − 1)-weighted
  mean of squared, small-sample-corrected CVs over all rows) remains available
  as *Pooled CV² across effect sizes* to reproduce results of those versions.
- *Zero SDs*: treat them as missing (then impute) or drop the rows.
- *Geary's test* (lnRR): each effect size is checked with the modified Geary
  test of Lajeunesse (2015), (|mean| / SD) × 4n^{3/2} / (1 + 4n) ≥ 3 in both
  groups, which flags means too close to zero for the log response ratio to be
  approximately normal (rows with an imputed SD are tested with it). Failing
  effect sizes stay in the analysis and are counted in the log and in every
  Detailed Statistics tab (columns `geary_t`, `geary_c`, `geary_pass` of the
  processed data); Step 7 refits the overall model without them.
- Binary data: 0.5 is added to every cell of a table that has a zero cell
  (only those tables, plus any table that shares a control group with one of
  them, so the shared control counts stay identical). For log OR and log RR, studies with zero events in both
  groups are dropped and listed (they are kept for the risk difference). For
  a logit proportion, 0.5 is added to both counts when either is zero.
- Correlations: each r becomes Fisher's z = ½ ln((1 + r)/(1 − r)) with sampling
  variance 1/(n − 3), which depends only on the sample size. The processed
  data also keep r and its 95% CI (`Pearson_r`, `r_CI_lower`, `r_CI_upper`).
  All models run on z; the dashboards and the Detailed Statistics also show
  the average, its CI and prediction interval back as correlations (figures
  stay on the z scale). Rows with a missing r or n, r outside −1 to 1, r of
  exactly −1 or 1, or n of 3 or less are removed in Step 4 and listed with the
  reason. Limits: the formulas are those of Pearson's r (for Spearman's rho or
  Kendall's tau, 1/(n − 3) is only an approximation; partial correlations
  need another variance and should not be entered); several correlations from
  the same sample are treated as independent within their study (the study
  level of the model and the cluster-robust inference account for the
  clustering, but no covariance between them is used).
- **Shared controls**: rows that share the same control group are detected,
  and the covariance between their effect sizes is built into the sampling
  variance matrix used by all models. Detection is automatic: rows of one
  study with identical control n, mean and SD (or control counts) share a
  control. To set the groups yourself, add a column that gives each row's
  control group (rows of a study with the same label share a control; leave it
  blank for rows with their own control) and select it as **Control-group
  column** in the Step 2 column mapping. It is used only when selected there
  (a column named `control_id` is pointed out but not used on its own);
  otherwise the automatic detection applies.

Click **Calculate & run sensitivity check**. The tabs show a summary, diagnostic
plots, detailed statistics, an interpretation, a sensitivity check (results
with imputed SDs against complete cases only) and the removed rows.

### Overall model

**Step 7 – Overall Meta-Analysis.** The main result. It needs at least 2
independent studies; with a single study it stops and says why.
- *Model*: three-level (recommended) or two-level (as a sensitivity analysis).
  For the two-level model you can choose the τ² estimator: REML, DL, ML, PM or SJ.
  With shared controls, the two-level mean is estimated by generalized least
  squares with weights (V + τ²I)⁻¹, using the full sampling covariance matrix.
  Its CR2 standard error uses the same weights.
- *CR2 / Knapp-Hartung*: cluster-robust small-sample inference (on by default).
- *Inference*: t-distribution (default) or normal (z).
- *Confidence level*: 90, 95 or 99 %.

Results are shown in tabs:
- *Primary Result*: a summary dashboard that explains the result in plain
  language: the pooled effect with its CI, p-value and prediction interval;
  the effect on its original scale (ratio, proportion or correlation); how
  clustering and the CR2 correction change the uncertainty (effect sizes,
  studies, degrees of freedom, model-based vs reported SE); where the
  variation comes from (multilevel I²); whether there is more variation than
  chance (Q test) and how large it is (τ², σ² with CIs). A warning appears
  when there are fewer than 10 studies. For lnRR, a note gives the pooled
  effect without the effect sizes that fail Geary's test and whether the
  conclusion changes (also in Detailed Statistics and the publication text).
- *Detailed Statistics*: every number of the analysis at full precision, with
  the method behind it: data (effect sizes, studies, effect sizes per study,
  exclusions, sampling covariances), model and estimation, inference settings,
  pooled effect (SE, test statistic, df, p, CI, PI, back-transformed values),
  heterogeneity (Q, I², multilevel I², τ² and σ² with profile-likelihood CIs),
  variance-structure tests, reference models and software versions. A
  plain-text (Markdown) copy with a Copy button is included, for reports or
  for pasting into an AI assistant. Numbers have 6 significant digits; to
  compare with R at full precision, run `DETAILED_STATS_DIGITS = 12` in a cell
  and re-run the step (this applies to every Detailed Statistics tab; `None`
  restores the default).
  Every Detailed Statistics tab ends with a **Data selection (Steps 2–6)**
  section: the records loaded, each Step 3 filter with the values kept and
  excluded, the records excluded in Steps 4 and 6 with their reasons, imputed
  SDs, continuity corrections, shared control groups and the analysis data
  every step starts from. The same information opens the Step 7 Methods text.
- *Model Selection*: likelihood-ratio test and AIC comparing the nested
  variance structures. This is for information; the model you chose is the one
  reported.
- *Settings*, *Publication Text* and *Export & Save*: **💾 Save analysis** adds
  this analysis to the project file (Section 4); the Excel audit report.

### Moderator analyses

**Step 8 – Subgroup Analysis: Configuration.** Choose single-factor or
two-factor (interaction) analysis and the moderator(s). The thresholds *Min
Papers* (default 3) and *Min Observations* (default 5) exclude groups too small
to estimate. A preview shows how many studies and observations each level has.

**Step 9 – Subgroup Analysis: Execution.** Fits one three-level model with a
mean for each group (and common variance components) and tests whether the
groups differ (cluster-robust omnibus test, approximate Hotelling's T², AHZ).
- *Results Summary*: a dashboard that explains the result in plain language:
  the effect in each subgroup (with CI, prediction interval and the
  back-transformed value), whether the subgroups differ, every pairwise
  difference (with Holm-adjusted p-values), how much heterogeneity the
  moderator explains (τ² and σ² with and without it), and whether the
  comparison is fair (studies per subgroup; between- or within-study
  moderator). Warnings appear for subgroups with fewer than 5 studies, a test
  with fewer than 4 degrees of freedom, excluded subgroups and the fallback
  fit.
- *Detailed Statistics*: every number at full precision with its method
  (subgroup estimates, pairwise differences, omnibus and two-way tests,
  residual τ² and σ² with profile-likelihood CIs, pseudo-R²), with a
  plain-text copy for reports or AI assistants.
  The tab ends with an optional **wild cluster bootstrap check**: it lists
  the borderline tests (AHZ df < 4 or 0.01 ≤ p ≤ 0.10), estimates the time,
  and runs cluster wild bootstrap tests (Joshi et al. 2022) for them or for
  all tests (shared and separate-variance models); the results join the Detailed Statistics, the publication text
  and the Excel report (see *Statistical methods*).
  Below it, an optional panel gives **confidence intervals for functions of
  the subgroup means**, such as a ratio of two means (`ratio = g2 / g1`), a
  share or a back-transformed difference. The subgroups are numbered g1, g2, …
  (a legend shows which is which); type one formula per line with numbers,
  `+ - * / ^` and `exp`, `log`, `sqrt`, `abs`. Each function gets a
  delta-method CI and a Monte Carlo CI (see *Statistical methods*), for the
  shared model and, when it was fitted, the model with each subgroup's own τ²
  and σ². The results join the Detailed Statistics, the publication text and
  the Excel report.
- *Variance Check*: the common τ² and σ² can distort the subgroup estimates
  and the test of subgroup differences when the subgroups differ in
  heterogeneity, above all when they are unbalanced (Rubio-Aparicio et al.
  2017; Rodriguez et al. 2023). The model is therefore refitted with a τ² and
  a σ² for each subgroup (same estimation and CR2 inference) and shown next to
  the shared model: the subgroup means, the test of subgroup differences, every
  pairwise difference (Holm) and, for two moderators, the main effects and the
  interaction. Each subgroup also gets a prediction interval from its own τ²
  and σ² (same formula as the shared model), shown here, in the Detailed
  Statistics, the publication text and the Excel report. Flags mark a conclusion that changes, a subgroup mean outside
  the shared CI, and a τ² + σ² that differs from the shared value by more than
  a factor of 4 (subgroups with at least 5 studies). For a moderator that does
  not vary within studies, a likelihood-ratio test checks whether the variance
  components are equal. Report the model you choose and the other as a
  sensitivity analysis; the check is in the dashboard, Detailed Statistics,
  the publication text and the Excel report.
- *Processing Log*, *Configuration*, *Publication Text* and *Export & Save*:
  **💾 Save analysis** adds this analysis to the project file (Section 4); the
  Excel report.

**Step 9b – Proportion of Meaningful Effects.** The pooled mean says how large
the effect is on average; with heterogeneity, the true effects of individual
studies and effect sizes vary around it. This step answers a question the mean
cannot: *what share of true effects is large enough to matter?*

1. *Thresholds*: set what counts as meaningful. For log-ratio effect sizes
   (lnRR, log OR, log RR, lnCVR) enter a percent change, e.g. 10% (an increase
   of 10% is a ratio ≥ 1.10, a decrease of 10% a ratio ≤ 0.90); for Hedges' g
   or Cohen's d use SD units; otherwise the analysis scale. Untick *Same
   threshold in both directions* to set increases and decreases separately.
2. *True effects of*: individual effect sizes (τ² + σ², default) or study
   means (τ² only; three-level model).
3. *Bootstrap resamples*: see below. Click **Compute Proportions**.

CoMeta then estimates, for the overall model and for each subgroup of Step 9,
the share of true effects that are **meaningful increases**, **meaningful
decreases** and **negligible** (Mathur & VanderWeele 2019, 2020):
- *Parametric* estimates assume normally distributed true effects with the
  fitted mean and heterogeneity (τ² + σ² for individual effect sizes, or τ²
  for study means).
- *Calibrated* estimates make no normality assumption: each effect size is
  shrunk toward its model mean and the shares are counted directly. When the
  two disagree, the true effects are probably not normal; prefer the calibrated
  estimate.
- Confidence intervals come from a cluster bootstrap (whole studies resampled,
  the model refitted each time); a quick delta-method CI is also given for the
  parametric estimate. Choose the number of resamples: **50** or **200** to
  explore thresholds quickly (bias-corrected percentile intervals, clearly
  marked as exploratory), **1000** or more for the results you report (BCa
  intervals). A progress bar shows the time left.
- Subgroups with fewer than 10 studies are flagged: their shares are imprecise,
  and a calibrated share counted over a few effect sizes easily reaches 0% or
  100% by chance.

The results come as a dashboard, a **🔢 Detailed Statistics** tab, publication
text (Materials and Methods with references, then Results, as in the other
steps; calibrated shares are reported when they can be computed), a CSV export and a figure; the *💾 Export & Save* tab also has the
**💾 Save analysis** bar (Section 4). The figure's colours start from a
colour-blind-safe scheme (orange / grey / blue, Okabe-Ito); red / grey / green
and grayscale are also offered, and each colour can be picked. The dashboard explains the shares in plain
words. It shows stacked bars for every group (calibrated and parametric), the
distribution of true effects with the thresholds marked, and the overall shares
with their confidence intervals. It also gives warnings for exploratory runs,
missing bootstrap intervals, T² = 0 and few studies. The Detailed Statistics tab
lists every number at full precision: the thresholds on the analysis scale, the
model, τ², σ², T² and SE(T²), and each share with its bootstrap and
delta-method CIs. It also has a plain-text copy to paste into a report or an AI
assistant. The figure shows stacked bars for all groups with their CIs, or the
distribution of true effects for one group, and has its own plot recipe. Every
text of the figure can be edited (title, axis labels, group names and the three
legend entries), for example to write it in another language; an empty box
keeps the automatic text. Choose the thresholds before
looking at the results, from what is biologically or practically relevant for
your outcome.

**Step 10 – Forest Plot** and **Step 11 – Orchard Plot** visualize the
subgroups. Both have tabs for style, text, annotations (k, number of papers,
fold-change, CI text), axes, labels (rename each group), export and an
auto-generated figure caption. The orchard plot shows the individual effect
sizes (scaled by precision), the CI (thick line) and the prediction interval
(thin line) for each group. In a two-factor analysis both plots group the rows
by the first moderator. The orchard plot can draw the subgroups from Step 9's
separate-variance model instead (Orchard Elements tab, "Own variances per
subgroup": each subgroup's estimate, CI and prediction interval with its own
τ² and σ²; when no study spans two subgroups these equal fitting each
subgroup on its own), and can hide the Overall row. In its Labels tab each
group also has a colour picker that overrides the colour scheme for that
group (↺ goes back to the scheme). For lnRR, the orchard
plot's effect axis can be labelled in percent change (Axes & Grid tab), as in
Step 13; the estimate and CI annotations are then in percent change too. The
forest plot offers the same percent-change axis (Axes tab), next to its
fold-change axis.

**Step 12 – Meta-Regression.** Choose one or more moderators. For each, choose
whether it is continuous or categorical and, for categorical ones, the
reference level. Click **Run Meta-Regression**.
- *Results*: a dashboard that explains the model in plain language: what each
  moderator does (per unit, or each level vs the reference, with the change
  over the observed range and the ratio scale for log ratios), predicted
  effects (a bubble plot with CI and prediction bands for one continuous
  moderator; otherwise predictions at typical values, kept inside the
  observed range; their CI and prediction intervals follow the t or z choice
  of Step 7), the tests of the moderators, how much heterogeneity they
  explain, and whether the analysis is reliable (studies per coefficient,
  moderator coverage, within- or between-study moderators). Warnings appear
  for fewer than 10 studies per coefficient, coefficients with fewer than 4
  degrees of freedom, categories with fewer than 5 studies and excluded rows.
- *Detailed Statistics*: every number at full precision with its method
  (coefficients, CR2 / Knapp–Hartung tests, residual τ² and σ² with
  profile-likelihood CIs, pseudo-R², predictions, the coefficient covariance
  matrix, diagnostics), with a plain-text copy for reports or AI assistants.
  The tab ends with an optional **wild cluster bootstrap check**: it lists
  the borderline tests (AHZ df < 4 or 0.01 ≤ p ≤ 0.10), estimates the time,
  and runs cluster wild bootstrap tests (Joshi et al. 2022) for them or for
  all tests; the results join the Detailed Statistics, the publication text
  and the Excel report (see *Statistical methods*).
  Below it, an optional panel gives **confidence intervals for functions of
  the coefficients** b0 (intercept), b1, … (a legend shows the terms), for
  example the percent change of a lnRR slope (`100 * (exp(b1) - 1)`) or a
  ratio of two coefficients; it works as in Step 9.
- *Publication Text* and *Export & Save* (**💾 Save analysis**, Excel report).

**Step 13 – Meta-Regression: Visualization.** Bubble plot of the effect against
a continuous moderator of the model (choose which one for the x-axis), with the
regression line, confidence band, equation, p and R², bubbles sized by their
model weight and optional colouring by another moderator. With several
moderators, the line holds the others at their mean (continuous) or reference
level (categorical). For lnRR, the y-axis can be labelled in percent change,
100 × (e^lnRR − 1), with round values (−25%, 0%, +50%, +100%…) placed on the
lnRR scale, so the points and the straight regression line are unchanged; the
equation box adds the slope as % change per unit of the moderator. Points
coloured by a moderator can use a colour-blind-safe palette (Okabe-Ito, Paul
Tol bright, Viridis), Grayscale, Set2 or Dark2 (default Tab10), and each
category can take a custom colour (colour pickers in the Labels tab). The
stats box can show the equation (default) or the slope with its CI, p (and the
bootstrap p when Step 12's bootstrap was run) and the numbers of effect sizes
and studies; significance stars can be turned off, and custom text can replace
the box (a button copies the automatic text to edit). The bubble-size legend
entry can be relabelled (e.g. "Model weight") or hidden.

**Step 14 – Non-Linear Spline Meta-Regression.** Fits a natural cubic spline of
a continuous moderator (choose the spline df, default 3). A likelihood-ratio
test against the linear model shows whether the relationship is non-linear,
and the cluster-robust omnibus test (AHZ) shows whether the moderator matters at all.
- *Adjust for* (optional): other moderators to hold constant, so the curve
  shows the change with the spline moderator after accounting for them.
  - Numeric moderators enter as straight-line terms, centred at their mean.
  - Text moderators enter as categories, against a reference level you choose
    (the default is the level with the most effect sizes).
  - The curve is the partial effect, drawn at the mean or reference level of
    each adjustment moderator.
  - The plotted points are the effect sizes minus the estimated contribution
    of the adjustment moderators, so they are comparable with the curve.
  - Both tests keep the adjustment terms in every model they compare.
  - The pseudo-R² of the adjustment moderators alone is also reported, so you
    can see what the curve adds.
  - Each adjustment adds parameters: aim for at least 10 studies per
    coefficient. A warning appears below that, and the run stops when there
    are fewer studies than coefficients plus two.
- *Results*: a dashboard that reads the two tests in order (does the effect
  change with the moderator? is the change curved?), draws the fitted curve
  over the effect sizes with its CI and prediction bands, the best straight
  line and the knots, shows how much heterogeneity the spline explains, and
  how reliable the curve is (studies along the moderator range, studies per
  coefficient, sparse ends). Warnings appear for sparse ends, few studies per
  coefficient, a test with fewer than 4 degrees of freedom and fallbacks.
- *Detailed Statistics*: every number with its method (knots, basis
  coefficients, both tests with the ML fits, residual τ² and σ² with
  profile-likelihood CIs, pseudo-R², the predicted curve at the knots,
  diagnostics), with a plain-text copy for reports or AI assistants.

**Step 15** plots the fitted curve
with its confidence band and the non-linearity test. With adjustment
moderators, it plots the adjusted points and the caption says where the curve
is drawn. Points are sized by their weight in the model, 1/(vᵢ + τ² + σ²), as in
the bubble plot (can be switched off); for lnRR the y-axis can be labelled in
percent change.

**Step 16 – Exploratory Meta-Forest.** A random forest that ranks many
moderators by their importance, with cross-validation by study. Each split
tries half of the p columns, and categorical moderators are one-hot coded (one
column per level), so the forest does not treat levels as ordered and does
not depend on what the levels are called. Use it to
explore which moderators may matter, then test them with Steps 9 or 12. It is
not a confirmatory test. The **Results** dashboard shows first each
moderator's *drop-one importance*: how much the cross-validated R² falls
when the forest is refitted without it (Lei et al. 2018). That is a
moderator's unique contribution, so two moderators that can stand in for
each other can both look unimportant; a note names such pairs (|Spearman ρ|,
Cramér's V or the correlation ratio of ranks ≥ 0.7), and a lead whose
drop-one importance is ≤ 0 gets a note naming the moderator it is most
associated with. Below it, the dashboard shows each moderator's permutation
importance on held-out studies, which the **leads** use. Each moderator is marked
*consistent*, *unstable* or *none* by how it varies across folds. The dashboard
also gives the cross-validated R² (the one the leads use; the out-of-bag R²
is shown beside it) with a reading guide, and the step where each lead
should be tested. A moderator is a **lead** only when both hold: the
forest passes the **lead gate**, and the moderator helps predictions in at
least 4 of the 5 held-out folds (members of a highlighted interaction also
count, when the gate passes). The lead gate is calibrated: the forest's
cross-validated R² (averaged over 5 repeated 5-fold splits so that one
lucky split does not decide) must be above 0 and above the same R² on each
of 19 datasets simulated from the three-level model with no moderator
effect, fitted to your data (a Monte Carlo test at the 5% level; the
simulations stop at the first one that reaches your R², and are skipped
when R² ≤ 0). With no moderator effect, this gate flagged a lead in
4–6.5% of simulated datasets with 15–40 studies (Validation 29d); the
earlier gate (R² > 0) flagged 7.5–22.5%, more with fewer studies. When the
gate passes, Step 16 takes longer (up to 19 extra rounds of the 5 × 5-fold
check). **🔢 Detailed Statistics** lists the data,
the forest settings, the weights (τ² and its source), the out-of-bag R², the
cross-validated R², RMSE and MAE (each effect size predicted by a forest
fitted without its study), the repeated-split R² used for the leads, the lead gate (null datasets beaten, as "k of 19", the largest null R² and the null model's variance components), each importance score with its SD across folds
and the number of folds where it is positive, the leads, and the largest
share of the total weight held by a single study (the dashboard adds a
caution above 25%). It also names the moderators that never vary within a study (their
sample size is the number of studies) and warns below 30 studies; below 10
studies the forest is not fitted. The same data give the same numbers in
every session, also after restoring a project file.

The **📈 Explain** tab shows *how* the moderators act in the fitted forest
(direction, shape, interactions); the **Results** dashboard summarises it in
card 2. Figures, each with size presets, the shared figure options, a caption
and a plot recipe:
- **SHAP summary (beeswarm)**: one row per moderator, one point per effect
  size; the position is the moderator's SHAP value, i.e. how far it moves that
  prediction from the average (SHAP values of a row add up to its
  prediction); colour is the moderator's value (numeric: low to high;
  categorical: its level). Moderators are sorted by their mean absolute SHAP
  value, so the order can differ from the permutation-importance ranking (one
  says how much a moderator moves the predictions, the other how much it
  helps predict new studies).
- **SHAP dependence**: one moderator's SHAP values against its values,
  coloured by its interaction partner when the interaction holds up.
- **ALE** (accumulated local effects): the shape of one moderator's effect;
  prefer it when moderators are correlated.
- **Partial dependence + ICE**: the average prediction when the moderator is
  set to each value, and one thin line per effect size (50 shown).

Missing moderator values are shown apart (hollow grey markers, or a
"missing" slot): the forest used a filled-in value for them. **Interactions**
are screened, not tested: for each moderator, the other moderator that most
changes its SHAP values is found in the full forest and in 5 lighter forests,
each refitted without one fifth of the studies. A pair is reported only when
each is the other's strongest partner, in at least 4 of the 5 subsamples
from both sides, and the interaction moves predictions by at least 5% of
their spread. When the forest predicts held-out studies no better than their
mean (cross-validated R² ≤ 0), the dashboard card, a note above every
figure of the Explain tab (SHAP, ALE, partial dependence), each caption and
the text say that these patterns may be noise. In simulations (Validation
29) the screen found a true two-way interaction in every dataset. A weaker
one was found in 17 of 20 datasets with 40 studies; on 100 datasets each
(Validation 29f), in 47% with 20 studies and 87% with 40. So with few
studies, no highlighted interaction does not mean no interaction. With
additive effects it highlighted about 2% of all possible pairs; the share
of datasets with at least one false lead was 3 to 20 in 100, depending on
the design and the seed. Test a highlighted pair before reporting it.
The SHAP figures need the `shap` package; without it, ALE and partial
dependence are still shown. The **Detailed Statistics** list every SHAP
summary and the interaction screen, and an Excel report (*Permutation
Importance*, *Moderator Effects*, *SHAP Values* with one row per effect size)
can be downloaded there.

When you then test a moderator flagged here in Step 9, 12 or 14, that step
shows a **post hoc** note: the test uses the same data that suggested it, so
its p-values are optimistic. Columns derived from the effect
size, such as `fold_change`, `Response_Ratio`, `Odds_Ratio` and CI bounds, are
never offered as moderators here or in Steps 8, 12 and 14. Neither is any
numeric column whose ranks match the effect size exactly.

**Machine learning workflow (Steps 16 and 16b).** Three questions, in
order:
1. *Which moderators might matter, and how?* Step 16 ranks them, and its
   Explain tab shows the direction and shape of each (straight, curved, a
   threshold) and possible interactions. These are leads to test in Steps 9,
   12 or 14, not findings.
2. *Do the moderators predict new studies?* Step 16b scores the
   meta-regression, the meta-forest and boosted trees (optionally tuned) on
   studies they did not see. If no model beats the mean, the patterns of
   Step 16 may be noise.
3. *What would a study with these moderator values show?* The What-if tab of
   Step 16b predicts it, with a confidence and a prediction interval and
   flags for extrapolation.

Validation 29 checks these methods on simulated data where the answer is
known (see [Statistical methods](#5-statistical-methods)).

**Step 16b – Predictive Benchmark.** Which model predicts the effect size of a
*new study* best? Tick the moderators (those of Step 16 are ticked for you)
choose 5 or 10 repeats and a random seed (42 by default), and name the
**primary tree model** (the meta-forest by default, or boosted trees) before
running. Four models (five with tuning)
are fitted without some studies and scored on them:
- the **weighted mean** of the training studies (the reference, R² = 0);
- the **multilevel meta-regression** with linear terms (REML, τ² and σ²,
  sampling covariances of Step 6 kept);
- the **meta-forest** of Step 16;
- **boosted trees** (XGBoost, fixed cautious settings).
  Categorical moderators are split as unordered levels, not given an order.

**Tuning (optional).** The box *Also tune the boosted trees (nested
cross-validation)* is off by default, and the fast benchmark with fixed
settings stays the main comparison. Ticked, it adds a fifth model: boosted
trees whose settings are chosen inside each training set from 12
combinations of tree depth (2, 3, 4), learning rate (0.03, 0.1) and minimum
child weight (3, 10). The choice uses an inner 3-fold cross-validation that
also holds out whole studies and scores with the same random-effects
weights, so the held-out studies never help to pick the settings. The
meta-forest is not tuned: forests are little sensitive to their settings and
slow in nested loops. The box is greyed out below 20 studies, and a note
gives a range for the extra run time before you run it (37 extra
boosted-tree fits per outer fold: about 20 s for 100 effect sizes, about 2
min for 900). The Detailed Statistics
show the settings chosen in each outer fold, how often each value was
chosen, the most frequent combination, and whether tuning improved R² over
the fixed settings (by at least 0.02 in at least 4 of 5 repeats). The
settings chosen on all rows are used by the tuned model in the What-if tab;
the Excel report adds a *Tuning* sheet.

Every model uses the **same rows** and the **same splits**: repeated 5-fold
cross-validation that holds out whole studies, with the random-effects
weights 1/(v + τ²) in the fits and in the scores. Rows with a missing
moderator are left out of the comparison (the meta-regression needs every
value), and the dashboard says how many. When rows were left out, a
reference row shows boosted trees trained on **all** rows, with the missing
values handled by the trees, so you can see whether keeping the incomplete
studies helps.

The **Results** dashboard gives:
- the scores of each model: R² (mean and range over repeats), RMSE, MAE, and
  how often it beats the meta-regression;
- a plain-words verdict that compares the meta-regression with the primary
  tree model only: neither beats the mean, the linear model is enough, or the
  primary tree model is consistently better (by at least 0.02 in R², in at
  least 4 of 5 repeats), which points to non-linear effects or interactions
  to look at in Step 16's Explain tab. The other tree models are reported as
  secondary comparisons. Naming one tree model in advance avoids favouring
  the trees by picking the best of three after seeing the scores;
- a **leakage check**: the tree models scored again with random splits of
  effect sizes, which put effect sizes of one study on both sides and
  overstate the prediction of new studies;
- notes: the study-count warnings, a caution when one study holds more than
  25% of the total weight, the moderators that never vary within a study,
  and the folds where the meta-regression needed help;
- the moderators the boosted trees use (mean |SHAP|, from XGBoost's own
  exact tree SHAP values).

When a training fold lacks a level of a categorical moderator, the
meta-regression predicts those rows at the weighted average of the levels it
knows. When it cannot be fitted at all on a fold (e.g. too few studies for
its terms), the rows of that fold get the weighted mean. Both are logged
fold by fold in the **Detailed Statistics**; the benchmark never stops for
them. The **📈 Figure** tab plots R², RMSE or MAE per repeat for each model
(with the random-split scores as hollow points), with the shared figure
options, a caption and a plot recipe. The Excel report adds the scores per
repeat, every held-out prediction and the fold log. Without `xgboost`, the
other three models are still compared. A run takes about a minute for 1,000
effect sizes with 5 repeats; a progress bar shows each fit.

The **🔮 What-if** tab predicts the effect size of a study with moderator
values you choose. Every moderator starts at a typical value (the median, or
the most frequent level), so you only change the ones you care about. The
model defaults to the primary tree model you named before the run (so the
default involves no choice by score); the list also marks the model with the
highest R². You can switch to the meta-forest, boosted trees (fixed or
tuned) or the meta-regression to compare. If you pick another model after
seeing the scores, that choice is not reflected in the intervals (the card
says so). If the chosen
model's cross-validated R² is ≤ 0, a caution says its scenario predictions
are no better than the overall mean. Each prediction comes with:
- an approximate **confidence interval** from a cluster bootstrap (the model
  refitted on 100, 200 or 500 resamples of whole studies; meta-forests with
  100 trees each): how much the model's average for such a study changes
  when it is refitted. It does not correct for the smoothing bias of trees,
  which pull predictions at extreme values toward the middle. The card gives
  its coverage measured in simulation for the chosen model, at the simulated
  number of studies (15, 20, 30 or 40) nearest to yours: for the meta-forest
  at a nominal 95%, about 88–93% with 40 studies and 76–89% with 15. If you
  choose the meta-regression although the
  benchmark found that the primary tree model predicts better, a caution
  says that its intervals assume a linear form that the benchmark puts in
  doubt;
- a **prediction interval** from grouped CV+ (Barber et al. 2021): where the
  effect size of one new study like this should fall, with its own deviation
  and sampling error. Whole studies are held out and each study counts once
  (Dunn et al. 2023). Its guaranteed worst-case coverage is lower than the
  nominal level: for K-fold CV+, 1 − 2α − min{2(1 − 1/K)/(m/K + 1),
  (1 − K/m)/(K + 1)} with m studies, about 75% for a 95% interval with 40
  studies and 5 folds (Barber et al. 2021). In simulations its 95% interval
  covered about 97% of new studies. The Detailed Statistics give the floor
  for your number of studies;
- two **extrapolation checks**: (a) a value outside a moderator's observed
  range, and (b) a sparse combination: fewer than 3 studies within a Gower
  distance of 0.10 over all moderators, even when each value is in range.

For lnRR, log odds ratios, log risk ratios, lnCVR, logit proportions and
Fisher's z, the prediction and both intervals are also shown on the original
scale (ratio and % change, or r), as in Steps 7 and 9. Each scenario is kept
in a table for comparison, in the Detailed Statistics, the Results text and
the Excel report (*What-if Scenarios*). Scenarios are not stored in the
project file. A prediction takes a few seconds to a minute, depending on the
model, the number of resamples and the size of the data. The tuned boosted
trees use the settings tuned once on all compared rows, held fixed: the
bootstrap and CV+ refits do not repeat the tuning, so their intervals leave
out the uncertainty of the tuning itself (the card says so).

### Publication bias

**Step 17 – Egger's Test & Trim-and-Fill.**
- *Egger's test*: multilevel regression of the effect on its standard error
  with CR2 inference.
- *Trim-and-fill*: estimators L0 and R0 to estimate the number of missing
  effect sizes and the adjusted effect. It treats effect sizes as independent,
  so it is reported as a sensitivity analysis.
- *Combined Assessment* summarizes both.
- *Detailed Statistics*: every number of both methods with its method, with a
  plain-text copy.
- Also has publication text and an Excel report.

**Step 18 – Trim-and-Fill Plot.** Funnel plot with observed and imputed effect
sizes, pseudo-confidence guides and the original and adjusted means. The
legend says what the pseudo-confidence funnel is centred on (the mirror axis of
the imputation by default, or the adjusted or original estimate).

**Step 19 – PET-PEESE.** Precision-effect test and precision-effect estimate
with standard error (Stanley & Doucouliagos 2014), fitted as multilevel
meta-regressions with the random structure and sampling covariances of the
overall model (Nakagawa et al. 2022) and CR2 inference. If the PET intercept is
significant in the expected direction (P-threshold, default 0.10 two-sided),
the PEESE estimate is used; otherwise the PET estimate. *Precision term*: the
predictor of PET, and squared, of PEESE. The default is √(1/ñ), the effective
sample size, for Hedges' g, Cohen's d, lnRR and lnCVR when the group sample
sizes are in the data (as in Step 19b), because their SE depends on the effect
itself; otherwise the standard error. PET-PEESE is reported as a sensitivity
analysis: how well it performs with nested, highly heterogeneous data has not
been established. Tabs: summary, visuals, interpretation, *Detailed Statistics*
(both models, the decision rule and the recommended estimate) and publication
text. Under the plot in *Visuals*, **✏️ Edit the plot** changes every text of
the figure (title, axis labels, legend entries; for example to translate it;
an empty box keeps the automatic English text), its size and fonts, and
**📊 Redraw plot and save files** writes it as PDF / PNG / SVG to the Files
panel. The PET and PEESE lines keep their equations after your text.

**Step 19b – Time-Lag Test (Decline Effect).** Tests whether effect sizes
change with publication year, as expected when large or significant results are
published sooner (time-lag bias). It fits a multilevel meta-regression of the
effect on publication year (centred), with effect sizes nested in studies, the
shared-control covariances and CR2 inference, as in the other steps. A
precision term separates a decline over time from a small-study effect
(Nakagawa et al. 2022). Choose it in *Precision term*: √(1/ñ) (effective sample
size; the default for Hedges' g, Cohen's d, lnRR and lnCVR when the group
sample sizes are in the data, because their SE depends on the effect itself),
the standard error, or none. The year-only model is shown
as a sensitivity analysis. A year slope opposite in sign to the overall mean
means effect sizes move toward zero over time. Needs a `year` column; effect
sizes without one (or without the chosen precision term) are excluded and
counted, and the year-only model uses the same effect sizes. Tabs: results, plot (bubble plot
of effect against year with the fitted line and confidence band, page-size
presets, PDF/PNG/SVG, caption and plot recipe), publication text, *Detailed
Statistics* (both models, settings and exclusions) and an Excel report. The
plot's slope label (*🔤 Text* tab) can be placed in a corner, below the title or
hidden, given per year or per decade, and its words changed (e.g. *pendiente*,
*/ año*); with the y-axis in % change it gives the percent change per year or
decade. Unlike the cumulative meta-analysis (Step 24), which shows how
the pooled mean changed as studies accumulated, this is a formal test.

**Step 19c – Publication Bias: Overview.** Brings together the
publication-bias steps run in the session (17, 19, 19b); nothing is refitted.
The dashboard shows how the average effect of Step 7 changes under each
correction (PET, PEESE with the recommended one marked, trim-and-fill), which
signals of small-study effects were found (Egger's slope, trim-and-fill, the
PET slope, a decline over time), whether the conclusion changes (direction,
significance, size), and how to read the results (a signal is not proof of
publication bias; no signal is not proof of none). The verdict is based on the
PET-PEESE estimate the rule recommends. *Detailed Statistics* lists every number
of the three steps, with a plain-text copy. Re-run it after re-running any of
them.

**Step 20 – Funnel Plot.** Contour-enhanced funnel plot: shaded significance
regions (p ≤ 0.10, 0.05, 0.01) around the no-effect value, an optional
pseudo-confidence region around the pooled effect, optional colouring by a
moderator and the result of Egger's test from Step 17 (in a box beside the
plot by default, so that it never hides effect sizes). With the significance
regions shown, the pseudo-confidence region is drawn as dashed lines only
(filling it on top of the shaded regions would make extra stripes); without
them it is filled. Every text of the figure can be changed, for example to
translate it: the title and axis labels in the *Style* tab, and the legend
entries, the significance bands and the Egger box in the *📝 Texts* tab (leave
a box empty for the automatic English text). Numbers keep a decimal point.

### Sensitivity analyses

**Step 21 – Leave-One-Out.** Refits the overall model leaving out one study at
a time and reports how much the estimate changes and which studies change its
significance. The **Results** dashboard explains the outcome in plain words. It
shows the pooled effect without each study as a forest, the studies that move
the estimate most (against the 20% threshold), whether removing one study
changes the conclusion (the CI crossing no effect), and whether one study
drives the heterogeneity. Each refit uses the three-level model with the
inference settings of Step 7 (CR2 on or off, t or z). **🔢 Detailed Statistics** lists the model with all
studies and every refit (estimate, SE, df, CI, p, shift, τ², σ²). **Step 22** plots the results (sorted by effect, by influence or
by study ID, with significance changers highlighted). The no-effect line is
drawn when it lies near the estimates (or inside a manual x-axis range); far
away, it would squeeze the estimates into a corner. For lnRR the x-axis can be
labelled in percent change.

**Step 23 – Baujat Plot.** Each study's contribution to heterogeneity (Q)
against its influence on the pooled effect, (μ − μ₋ᵢ)²/SE²₋ᵢ (Baujat et al.,
2002), with labels for the most outlying studies.

### Complementary analyses

**Step 24 – Cumulative Meta-Analysis.** Adds studies in order of publication
year (oldest first or newest first) and refits the model at each step. The
default (*By Study, multilevel model*) refits the model of Step 7 on all effect
sizes of the studies included so far (effect sizes nested in studies, shared
controls, CR2 when on; at the first steps, while the CR2 degrees of freedom are
below 4, model-based standard errors are used). Two simpler options remain: study means pooled with a
two-level model (approximate: it ignores within-study heterogeneity, so its
intervals can be too narrow) and each effect size as independent. Needs a
`year` column. The **Results** dashboard explains the outcome in plain words. It
plots the cumulative estimate with its CI band and marks from when the CI
excludes no effect. It also shows how precision grew and how I² and τ² evolved,
and says whether the estimate has stabilized (less than 10% change over the
last five steps). **🔢 Detailed Statistics** lists the settings, a summary and
every step (estimate, SE, df, CI, τ², σ², I², inference). **Step 26 –
Cumulative Trends** plots the cumulative effect with its confidence band and,
optionally, the I² trajectory on a second axis. The legend sits below the
plot by default (or inside, at a corner you choose); for lnRR the effect axis
can be labelled in percent change.

**Step 25 – Geographic Distribution.** Interactive world map of the studies.
Bubble map from coordinates, choropleth by country, or both side by side. You
can choose the projection, base map, colour scale (centred at the no-effect
value for diverging scales) and what the colour and size represent (effect
size, weight, study count, ...). Country names are matched to ISO codes; names
that could only be guessed are flagged.

**Step 27 – Project File.** The open project: rename, annotate or delete saved
analyses and download the project again (see Section 4); also the warnings log.

---

## 4. Saving and reproducing an analysis

### The project file

A **project file** (`.json`) keeps your work across days in one file:
- the **data** as loaded in Step 2, before the Step 3 filters. Each version of
  the data is stored once (*v1*, *v2*, …) and identified by a fingerprint, so
  analyses on different subsets share it, and an analysis keeps pointing to the
  data it used after you add studies;
- every **analysis you saved**, with its name, a note, the data version, all
  the settings that produced it (column mapping, filters and common row set,
  effect size, bias correction and SD handling, the overall-model settings, and
  for subgroups and meaningful effects their configuration) and its key results
  (e.g. the pooled effect with its CI, or each subgroup's estimate). For Steps
  12–24 the step's own options are kept too (moderators, types and reference
  levels; spline moderator, df and adjustments; meta-forest moderators;
  benchmark moderators, repeats, seed and primary tree model;
  PET-PEESE threshold and precision term; time-lag precision term; cumulative
  aggregation and order);
- a **log** of what changed in each revision.

**Saving.** Every analysis step has a **💾 Save analysis** bar: Steps 7, 9, 9b,
12 (meta-regression), 14 (spline), 17 (Egger and trim-and-fill), 19b (time-lag)
and 24 (cumulative) in their *💾 Export & Save* tab; Steps 16 (meta-forest),
16b (predictive benchmark), 19 (PET-PEESE) and 21 (leave-one-out) in a *💾 Save* tab.
Type a name (and, if you like, a note), then click *Save analysis & download
project*. The analysis is added to the open project and the whole project is
downloaded as a new revision, `<project>_project_r012.json`: the newest file is
your project. With no project open, the first save starts one (type its name
in the bar). Saving under a name that is already used asks whether to replace
that analysis. Results that are out of date (an earlier step changed after the
analysis ran) are not saved: run the step again first.

**Continuing another day.**

1. Run Cells 1 and 1b.
2. In Step 2, tab *Project*, open the newest project file. The list shows every
   saved analysis with its result and settings.
3. Click **↺ Restore** on the analysis you want. Its data and settings become the
   current session.
4. Run the cells in order from Step 3 up to the analysis' step (the restore
   message says which). Derived columns (Step 2b) come back with the data, so
   that step can be skipped. For an analysis of Step 12 onward, run Steps 3–7, then
   that step, skipping the steps in between. Each step restores its settings
   and runs with no clicking needed (in Step 9b, click *Compute Proportions*).
   If a saved setting is not available (for example, a filter column or a
   moderator that is not in the data), the step stops and says so instead of
   running a different analysis.
5. Compare the results with the ones stored in the list.

You only run the cells: after a restore, no button needs to be clicked, except
*Compute Proportions* in Step 9b (its bootstrap can take minutes, so it waits
for you). The saved options of Steps 12–24 are applied once: if you then choose
other options and run, re-running the cell keeps your choices. Click
**↺ Restore** again to replay the saved analysis.

**Reproducibility Mode and how to leave it.** A restore switches
*Reproducibility Mode* on. While it is on, every step cell shows a blue bar at
its top ("Reproducibility Mode is on: replaying …"), sets its saved settings
and runs by itself. When you want to work freely with the restored data (change
a setting, run other analyses), click **Leave Reproducibility Mode** in the blue
bar of any cell or under the restore message. The data and settings stay
loaded; the cells stop setting and running things by themselves, and the bars
change to "Reproducibility Mode is off". Loading other data in Step 2 also ends
the mode, and **↺ Restore** switches it on again. The same instructions are
shown in Step 2, tab *Project*.

You can then change settings and save new analyses to the same project, or load
new data in Step 2 and save analyses on it (a new data version is added).

**Managing the project.** In Step 2 (tab *Project*) and Step 27 you can rename
an analysis, edit its note, delete it (click twice to confirm) and rename the
project. Click **💾 Save changes** to download the next revision, or
*Download again* for the last revision. Data that no analysis uses any more is
dropped from the next revision.

**For a paper.** The last revision is the supplementary file that reproduces the
reported analyses: one file instead of one per analysis. Reviewers and
co-authors open it in Step 2 with the notebook link. Session files saved by
pre-release versions of CoMeta open as a project with one analysis.

**Not saved.** Bootstrap runs are not repeated by a restore: the wild cluster
bootstrap p-values of Step 12 are stored with the analysis (with their seed and
number of replications), so run the bootstrap panel again with the same seed to
check them. The same holds for the functions of estimates of Steps 9 and 12:
their intervals are stored with the analysis (with the formula, the number of
Monte Carlo draws and the seed); type the formulas again to recompute them.
Plots are saved with plot recipes (below), and the summaries of
Steps 19c, 23, 25 and 26 are redrawn from the analyses they show.

### Plot recipes (one file per figure)

Every plot cell has **💾 Save Plot Recipe** and **📂 Load Plot Recipe**
buttons. A plot recipe is a small `.json` file with:
- the numbers the figure draws (already computed, so nothing is refitted);
- every setting of the plot cell, including renamed labels;
- a note of the analysis it came from (for example "Subgroups by habitat",
  the model, the CI level and when it was run).

Loading a recipe in the same plot cell redraws the figure exactly, even in a
new session where only Cells 1 and 1b were run. This is useful when an analysis
needs several subgroup analyses or meta-regressions: save one recipe per
figure, and you can restyle or re-export any of them later without running
Steps 8–9 (or 12, 14, ...) again. Tick **Apply style only** before loading to
take just the settings (sizes, fonts, colours, labels) and keep the data
currently in the session, for example to give all figures the same style.

A plot cell shows which analysis it is plotting at the top. If that analysis is
run again after the plot cell, the plot cell warns that it still shows the
earlier results; re-run the plot cell to plot the new ones.

---

## 5. Statistical methods

**Model.** The three-level model is

  y<sub>ij</sub> = μ + u<sub>j</sub> + w<sub>ij</sub> + e<sub>ij</sub>

for effect size *i* in study *j*:
- *u<sub>j</sub>* ~ N(0, σ²<sub>between</sub>) is the between-study variation;
- *w<sub>ij</sub>* ~ N(0, σ²<sub>within</sub>) is the within-study variation;
- *e<sub>ij</sub>* is the sampling error, with a known (co)variance that
  includes shared-control covariances.

The variance components are estimated by REML (ML for likelihood-ratio tests
between models with different fixed effects). The two-level model is the
standard random-effects model (with shared controls, its weights use the full
sampling covariance matrix).

**Inference.**
- By default, tests and CIs use the CR2 cluster-robust variance estimator with
  Satterthwaite degrees of freedom (clustered by study). This keeps inference
  valid when the variance structure is misspecified or effect sizes are
  correlated within studies.
- Tests of several coefficients (subgroup differences, meta-regression
  omnibus) use the approximate Hotelling's T² F test of Tipton & Pustejovsky
  (2015), AHZ (called HTZ in the R package clubSandwich).
- Turning CR2 off gives model-based standard errors with t or z inference.
- **Functions of estimates** (optional, Steps 9 and 12): for a function f of
  the subgroup means or coefficients (a ratio, a share, a percent change), the
  delta method (Oehlert, 1992) gives SE = √(∇f′ V ∇f), with V the CR2
  covariance and ∇f a numerical gradient, and a t interval with the
  Satterthwaite df of the linearised contrast ∇f (AHZ, q = 1; z with the
  normal setting). The Monte Carlo method (Krinsky & Robb, 1986) draws the
  estimates from a multivariate t (that df) or normal distribution with mean
  the estimates and covariance V, and takes the percentiles of f (default
  10,000 draws, seed 2024). For a linear function both match the usual
  contrast CI; for a ratio or another skewed function the Monte Carlo interval
  is preferable, and CoMeta notes when the two differ by more than 10% in
  width.
- **Cluster wild bootstrap** (optional, Steps 9 and 12; Joshi, Pustejovsky &
  Beretvas, 2022): the null model is the full design
  projected onto the hypothesis; its residuals (optionally multiplied by its
  CR2 adjustment matrices) are multiplied by one auxiliary weight per study
  (Rademacher or Webb six), added to its fitted values, and the full model is
  refitted, re-estimating τ² and σ² (or, in *fast* mode, keeping the fitted
  covariance); the statistic is the Wald F with a CR0 covariance (Q/q), and
  the p-value is the share of bootstrap statistics above the observed one,
  reported with its Monte Carlo SE, the number of replications and the seed.
  Validation 28 compares every bootstrap statistic of every test the panels
  offer (both subgroup models, the meta-regression tests; raw and CR2
  residuals, both weight distributions, re-estimating and fast mode) with an
  R implementation of wildmeta's algorithm (metafor + clubSandwich) given the
  same weights, and with `wildmeta::Wald_test_cwb` when it is installed
  (Validations 3 and 4 include the main test of each step). It checks the
  main test of each model first and has a time budget (`V28_MAX_MINUTES`,
  default 30); R's fits use sparse matrices on large data and start from
  CoMeta's estimates, so large datasets (about 1000 effect sizes) take
  minutes per model rather than hours.

**Heterogeneity.**
- Cochran's Q and I² (Higgins & Thompson, 2002).
- Multilevel I² split into between- and within-study parts, with the typical
  sampling variance (Nakagawa & Santos, 2012).
- Profile-likelihood CIs for the variance components.
- Prediction intervals (Higgins et al., 2009).

**Subgroups.** One model with a mean per subgroup and common τ² and σ²
(reference-coded moderator). The Variance Check fits the same fixed effects
with one τ² and one σ² per subgroup: Σ<sub>j</sub> = V<sub>j</sub> +
diag(σ²<sub>g</sub>) + τ²<sub>g</sub> between effect sizes of the same study and
subgroup (a separate between- and within-study variance for each subgroup,
with no covariance between subgroups), by REML (L-BFGS-B with the analytic gradient), with CR2
standard errors by study and AHZ tests. Studies that contribute to several
subgroups keep their rows and sampling covariances together; their study
effects are independent between subgroups in this working model, and the
cluster-robust inference protects the tests if they are not (Pustejovsky &
Tipton, 2022). σ²<sub>g</sub> is fixed at 0 when no study has two effect sizes
in subgroup g. For a moderator that does not vary within studies, this model
equals the subgroups fitted separately, so the likelihood-ratio test of equal
variance components is 2 × (Σ log L<sub>separate</sub> − log
L<sub>shared</sub>), compared with a χ² distribution (approximate,
conservative when a component is near 0); both models have the same fixed
effects, so REML is used. Validation 3 checks the model, its CR2 inference,
the tests and the likelihood-ratio test against metafor + clubSandwich.

**Shared control groups.** Effect sizes that share a control group get the
covariance of their sampling errors (Gleser & Olkin, 2009; for lnRR,
Lajeunesse, 2011) in the sampling variance–covariance matrix.

**Effect sizes** use the standard formulas (Borenstein et al., 2009; Hedges
et al., 1999 for lnRR; Nakagawa et al., 2015 for lnCVR; Barendregt et al., 2013
for the logit proportion; Fisher's z = atanh(r) with variance 1/(n − 3) for
correlations), with the small-sample corrections for lnRR and lnCVR
(Lajeunesse, 2015) and the bias-corrected Hedges' g (Hedges, 1981). They are
checked against R in Validation 20. For lnRR, Geary's test (Lajeunesse, 2015)
flags effect sizes whose normal approximation is doubtful; the overall model is
refitted without them as a sensitivity analysis (Validation 20 recomputes the
test in R).

**Publication bias.**
- Egger's test and trim-and-fill use the full sampling covariance matrix
  (including shared controls).
- Trim-and-fill chooses the side to fill from the funnel asymmetry: the sign
  of the slope of the effect sizes regressed on their standard errors
  (negative: studies missing on the right).
- PET-PEESE uses the conditional rule described in Step 19. With √(1/ñ) as
  precision term, rows without group sizes are left out (the count is shown).
  Validation 19 checks both precision terms against metafor + clubSandwich.

**Proportion of meaningful effects.** Under the multilevel model the true
effect of an effect size is N(μ, τ² + σ²), and the true mean of a study
N(μ, τ²); with one effect per study both reduce to N(μ, τ²), the setting of
Mathur & VanderWeele (2019). The parametric share is 1 − Φ((q − μ)/T), with a
delta-method SE from SE(μ) and SE(T²), where the covariance of the variance
components comes from the observed information of the REML likelihood.
Calibrated estimates shrink each effect size toward its
model mean by √(T²/(T² + vᵢ)) (Wang & Lee, 2019). Bootstrap CIs resample
studies, refit the model and use BCa intervals with a leave-one-study-out
jackknife for the acceleration (Efron, 1987) (quick
exploratory runs skip the jackknife: bias-corrected percentile intervals). The
resamples start from the full-data estimates, which makes them fast without
changing the result. The shares and calibrated estimates are checked against
R in Validation 25 (one-effect-per-study case). Validation 27 checks the
three-level case by simulation: the bias of both shares and the coverage of
both CIs, on normal and skewed true effects, 15 or 30 studies, shared controls
and study-level shares. In those simulations the calibrated share stayed close
to the truth when the true effects were skewed, while the parametric share
(which assumes normal true effects) was biased by about 0.05. The delta-method
CI covered poorly when the true share was below 0.15; use the bootstrap CI
there. With 15 studies, coverage was slightly below nominal.

**Machine learning (Steps 16 and 16b).** All models use random-effects
weights 1/(vᵢ + τ²), with τ² the total heterogeneity of the overall model
(τ² + σ² for a three-level model).
- *Meta-forest*: a random forest whose trees are grown on bootstrap samples
  of whole studies (Van Lissa, 2020; scikit-learn, Pedregosa et al., 2011),
  with half of the columns tried per split (chosen over √p by Validation
  29f) and one-hot coded categorical moderators
  (SHAP values of a moderator's level columns are summed).
- *Leads*: a moderator is flagged for post hoc testing only when the
  cross-validated R² (mean over 5 repeated 5-fold study splits) is > 0 and
  above the same R² on each of 19 datasets simulated from the intercept-only
  three-level model fitted by REML (a Monte Carlo test, Hope, 1968, stopped
  at the first null R² that reaches the observed one, Besag & Clifford,
  1991), and its permutation importance is positive in at least 4 of 5
  held-out folds.
- *Importance*: permutation importance on held-out studies.
- *Explanations*: exact tree SHAP values (Lundberg & Lee, 2017; Lundberg et
  al., 2020), accumulated local effects (Apley & Zhu, 2020), and partial
  dependence with ICE curves (Friedman, 2001; Goldstein et al., 2015).
- *Cross-validation*: always holds out whole studies (Roberts et al., 2017).
  Row-wise splits appear only in the leakage check.
- *Benchmark*: the multilevel meta-regression (Van den Noortgate et al.,
  2013) and gradient-boosted trees (XGBoost; Chen & Guestrin, 2016). The
  boosted trees can be tuned by nested cross-validation whose inner folds
  also hold out whole studies.
- *What-if intervals*: a cluster bootstrap of studies for an approximate CI
  (Field & Welsh, 2007; it reflects refitting variability, not the smoothing
  bias of trees; in simulation with 40 studies the 95% CI covered the true
  mean effect 88–95% of the time for the tree models, so read it as roughly
  a 90% interval), and the CV+ prediction interval (Barber et al., 2021) with
  whole studies held out and each study weighted once (Dunn et al., 2023).
  The worst-case coverage of K-fold CV+ is 1 − 2α − min{2(1 − 1/K)/(m/K + 1),
  (1 − K/m)/(K + 1)} (about 75% at m = 40, K = 5, α = 0.05), not 1 − 2α;
  observed coverage is usually near nominal.

Validation 29 checks the methods on simulated three-level data. Over 20
datasets each:
- *Threshold*: SHAP, ALE and partial dependence all placed a threshold at
  dose 5 within ±1 every time (mean location 5.0). The curves rose by
  about 0.44 (max − min) for a true step of 0.4.
- *Interactions*: a true interaction was found in 20 of 20 datasets and a
  weaker one in 17 of 20; with additive effects 2.5% of all pairs were
  highlighted (3 datasets in 20 had one false lead).
- *Prediction interval*: the 95% CV+ interval covered 96.5–97.8% of new
  studies for all three models (slightly conservative).
- *Leakage*: with no moderator effect and a moderator that only identifies
  the study, holding out whole studies gave R² −0.13, while row-wise folds
  gave +0.24, the optimism that the leakage check shows.
- *Lead rule*: with no moderator effect at all, the rule with the
  calibrated gate flagged a lead in 4–6.5% of datasets with 15 to 40
  studies (Validation 29d, 200 datasets each), as designed (about 1 in 20),
  while still finding a true step in dose 98.5–100% of the time. The
  earlier gate (R² > 0) flagged 7.5% with 40 studies and up to 18.5–22.5%
  with 15 (Validations 29b–29d), the single-split gate 15%, and the rule
  before that (any positive mean importance) 90–95%. Fewer false leads, but
  not none: a lead is still only a lead. Below 40 studies a caution next to
  the leads says so, and a matching caution accompanies the Step 16b
  verdict "the primary tree model predicts better" (wrong in 7.5–16.5% of
  simulated datasets with no moderator effect, at 15–30 studies).
- *Power*: the calibrated gate costs power on weak effects. A weak step
  (0.2) in dose was a lead in 62% of datasets with 20 studies and 90.5%
  with 40 (Validation 29e). Below 40 studies Step 16 says that no lead does
  not mean no effect.

### References

Methods (the generated Methods text of each step cites the full set):

- Apley, D. W., & Zhu, J. (2020). Visualizing the effects of predictor variables in black box supervised learning models. *Journal of the Royal Statistical Society: Series B (Statistical Methodology)*, 82(4), 1059–1086. https://doi.org/10.1111/rssb.12377
- Besag, J., & Clifford, P. (1991). Sequential Monte Carlo p-values. *Biometrika*, 78(2), 301–304. https://doi.org/10.2307/2337256
- Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2021). Predictive inference with the jackknife+. *The Annals of Statistics*, 49(1), 486–507. https://doi.org/10.1214/20-AOS1965
- Barendregt, J. J., Doi, S. A., Lee, Y. Y., Norman, R. E., & Vos, T. (2013). Meta-analysis of prevalence. *Journal of Epidemiology and Community Health*, 67(11), 974–978. https://doi.org/10.1136/jech-2013-203104
- Baujat, B., Mahé, C., Pignon, J.-P., & Hill, C. (2002). A graphical method for exploring heterogeneity in meta-analyses: Application to a meta-analysis of 65 trials. *Statistics in Medicine*, 21(18), 2641–2652. https://doi.org/10.1002/sim.1221
- Borenstein, M., Hedges, L. V., Higgins, J. P. T., & Rothstein, H. R. (2009). *Introduction to meta-analysis*. John Wiley & Sons.
- Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. In *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 785–794). https://doi.org/10.1145/2939672.2939785
- Cramér, H. (1946). *Mathematical methods of statistics*. Princeton University Press.
- Dunn, R., Wasserman, L., & Ramdas, A. (2023). Distribution-free prediction sets for two-layer hierarchical models. *Journal of the American Statistical Association*, 118(544), 2491–2502. https://doi.org/10.1080/01621459.2022.2060112
- Efron, B. (1987). Better bootstrap confidence intervals. *Journal of the American Statistical Association*, 82(397), 171–185. https://doi.org/10.1080/01621459.1987.10478410
- Field, C. A., & Welsh, A. H. (2007). Bootstrapping clustered data. *Journal of the Royal Statistical Society: Series B (Statistical Methodology)*, 69(3), 369–390. https://doi.org/10.1111/j.1467-9868.2007.00593.x
- Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. *The Annals of Statistics*, 29(5), 1189–1232. https://doi.org/10.1214/aos/1013203451
- Gleser, L. J., & Olkin, I. (2009). Stochastically dependent effect sizes. In H. Cooper, L. V. Hedges, & J. C. Valentine (Eds.), *The handbook of research synthesis and meta-analysis* (2nd ed., pp. 357–376). Russell Sage Foundation.
- Goldstein, A., Kapelner, A., Bleich, J., & Pitkin, E. (2015). Peeking inside the black box: Visualizing statistical learning with plots of individual conditional expectation. *Journal of Computational and Graphical Statistics*, 24(1), 44–65. https://doi.org/10.1080/10618600.2014.907095
- Hooker, G., Mentch, L., & Zhou, S. (2021). Unrestricted permutation forces extrapolation: variable importance requires at least one more model, or there is no free variable importance. *Statistics and Computing*, 31(6), 82. https://doi.org/10.1007/s11222-021-10057-z
- Hope, A. C. A. (1968). A simplified Monte Carlo significance test procedure. *Journal of the Royal Statistical Society: Series B (Methodological)*, 30(3), 582–598. https://doi.org/10.1111/j.2517-6161.1968.tb00759.x
- Hedges, L. V. (1981). Distribution theory for Glass's estimator of effect size and related estimators. *Journal of Educational Statistics*, 6(2), 107–128. https://doi.org/10.3102/10769986006002107
- Hedges, L. V., Gurevitch, J., & Curtis, P. S. (1999). The meta-analysis of response ratios in experimental ecology. *Ecology*, 80(4), 1150–1156. https://doi.org/10.1890/0012-9658(1999)080[1150:TMAORR]2.0.CO;2
- Higgins, J. P. T., & Thompson, S. G. (2002). Quantifying heterogeneity in a meta-analysis. *Statistics in Medicine*, 21(11), 1539–1558. https://doi.org/10.1002/sim.1186
- Higgins, J. P. T., Thompson, S. G., & Spiegelhalter, D. J. (2009). A re-evaluation of random-effects meta-analysis. *Journal of the Royal Statistical Society: Series A*, 172(1), 137–159. https://doi.org/10.1111/j.1467-985X.2008.00552.x
- Joshi, M., Pustejovsky, J. E., & Beretvas, S. N. (2022). Cluster wild bootstrapping to handle dependent effect sizes in meta-analysis with a small number of studies. *Research Synthesis Methods*, 13(4), 457–477. https://doi.org/10.1002/jrsm.1554
- Krinsky, I., & Robb, A. L. (1986). On approximating the statistical properties of elasticities. *The Review of Economics and Statistics*, 68(4), 715–719. https://doi.org/10.2307/1924536
- Lajeunesse, M. J. (2011). On the meta-analysis of response ratios for studies with correlated and multi-group designs. *Ecology*, 92(11), 2049–2055. https://doi.org/10.1890/11-0423.1
- Lajeunesse, M. J. (2015). Bias and correction for the log response ratio in ecological meta-analysis. *Ecology*, 96(8), 2056–2063. https://doi.org/10.1890/14-2402.1
- Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., & Wasserman, L. (2018). Distribution-free predictive inference for regression. *Journal of the American Statistical Association*, 113(523), 1094–1111. https://doi.org/10.1080/01621459.2017.1307116
- Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. *Advances in Neural Information Processing Systems*, 30, 4765–4774. https://doi.org/10.48550/arXiv.1705.07874
- Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N., & Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2(1), 56–67. https://doi.org/10.1038/s42256-019-0138-9
- Mathur, M. B., & VanderWeele, T. J. (2019). New metrics for meta-analyses of heterogeneous effects. *Statistics in Medicine*, 38(8), 1336–1342. https://doi.org/10.1002/sim.8057
- Mathur, M. B., & VanderWeele, T. J. (2020). Robust metrics and sensitivity analyses for meta-analyses of heterogeneous effects. *Epidemiology*, 31(3), 356–358. https://doi.org/10.1097/EDE.0000000000001180
- Nakagawa, S., & Santos, E. S. A. (2012). Methodological issues and advances in biological meta-analysis. *Evolutionary Ecology*, 26(5), 1253–1274. https://doi.org/10.1007/s10682-012-9555-5
- Nakagawa, S., Lagisz, M., Jennions, M. D., et al. (2022). Methods for testing publication bias in ecological and evolutionary meta-analyses. *Methods in Ecology and Evolution*, 13(1), 4–21. https://doi.org/10.1111/2041-210X.13724
- Nakagawa, S., Noble, D. W. A., Lagisz, M., et al. (2023). A robust and readily implementable method for the meta-analysis of response ratios with and without missing standard deviations. *Ecology Letters*, 26(2), 232–244. https://doi.org/10.1111/ele.14144
- Nakagawa, S., Poulin, R., Mengersen, K., Reinhold, K., Engqvist, L., Lagisz, M., & Senior, A. M. (2015). Meta-analysis of variation: ecological and evolutionary applications and beyond. *Methods in Ecology and Evolution*, 6(2), 143–152. https://doi.org/10.1111/2041-210X.12309
- Oehlert, G. W. (1992). A note on the delta method. *The American Statistician*, 46(1), 27–29. https://doi.org/10.1080/00031305.1992.10475842
- Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.
- Pustejovsky, J. E., & Tipton, E. (2018). Small-sample methods for cluster-robust variance estimation and hypothesis testing in fixed effects models. *Journal of Business & Economic Statistics*, 36(4), 672–683. https://doi.org/10.1080/07350015.2016.1247004
- Pustejovsky, J. E., & Tipton, E. (2022). Meta-analysis with robust variance estimation: Expanding the range of working models. *Prevention Science*, 23(3), 425–438. https://doi.org/10.1007/s11121-021-01246-3
- Roberts, D. R., Bahn, V., Ciuti, S., Boyce, M. S., Elith, J., Guillera-Arroita, G., Hauenstein, S., Lahoz-Monfort, J. J., Schröder, B., Thuiller, W., Warton, D. I., Wintle, B. A., Hartig, F., & Dormann, C. F. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography*, 40(8), 913–929. https://doi.org/10.1111/ecog.02881
- Rodriguez, J. E., Williams, D. R., & Bürkner, P.-C. (2023). Heterogeneous heterogeneity by default: Testing categorical moderators in mixed-effects meta-analysis. *British Journal of Mathematical and Statistical Psychology*, 76(2), 402–433. https://doi.org/10.1111/bmsp.12299
- Rubio-Aparicio, M., López-López, J. A., Viechtbauer, W., et al. (2020). Testing categorical moderators in mixed-effects meta-analysis in the presence of heteroscedasticity. *The Journal of Experimental Education*, 88(2), 288–310. https://doi.org/10.1080/00220973.2018.1561404
- Rubio-Aparicio, M., Sánchez-Meca, J., López-López, J. A., et al. (2017). Analysis of categorical moderators in mixed-effects meta-analysis: Consequences of using pooled versus separate estimates of the residual between-studies variances. *British Journal of Mathematical and Statistical Psychology*, 70(3), 439–456. https://doi.org/10.1111/bmsp.12092
- Spearman, C. (1904). The proof and measurement of association between two things. *The American Journal of Psychology*, 15(1), 72–101. https://doi.org/10.2307/1412159
- Stanley, T. D., & Doucouliagos, H. (2014). Meta-regression approximations to reduce publication selection bias. *Research Synthesis Methods*, 5(1), 60–78. https://doi.org/10.1002/jrsm.1095
- Tipton, E., & Pustejovsky, J. E. (2015). Small-sample adjustments for tests of moderators and model fit using robust variance estimation in meta-regression. *Journal of Educational and Behavioral Statistics*, 40(6), 604–634. https://doi.org/10.3102/1076998615606099
- Van den Noortgate, W., López-López, J. A., Marín-Martínez, F., & Sánchez-Meca, J. (2013). Three-level meta-analysis of dependent effect sizes. *Behavior Research Methods*, 45(2), 576–594. https://doi.org/10.3758/s13428-012-0261-6
- Van Lissa, C. J. (2020). Small sample meta-analyses: Exploring heterogeneity using MetaForest. In R. van de Schoot & M. Miočević (Eds.), *Small sample size solutions* (pp. 186–202). Routledge. https://doi.org/10.4324/9780429273872-16
- Wang, C.-C., & Lee, W.-C. (2019). A simple method to estimate prediction intervals and predictive distributions: Summarizing meta-analyses beyond means and confidence intervals. *Research Synthesis Methods*, 10(2), 255–266. https://doi.org/10.1002/jrsm.1345

Built-in example datasets:

- Colditz, G. A., Brewer, T. F., Berkey, C. S., Wilson, M. E., Burdick, E., Fineberg, H. V., & Mosteller, F. (1994). Efficacy of BCG vaccine in the prevention of tuberculosis: Meta-analysis of the published literature. *JAMA*, 271(9), 698–702. https://doi.org/10.1001/jama.1994.03510330076038
- Curtis, P. S., & Wang, X. (1998). A meta-analysis of elevated CO₂ effects on woody plant mass, form, and physiology. *Oecologia*, 113(3), 299–313. https://doi.org/10.1007/s004420050381
- Konstantopoulos, S. (2011). Fixed effects and variance components estimation in three-level meta-analysis. *Research Synthesis Methods*, 2(1), 61–76. https://doi.org/10.1002/jrsm.35
- Normand, S.-L. T. (1999). Meta-analysis: Formulating, evaluating, combining, and reporting. *Statistics in Medicine*, 18(3), 321–359. https://doi.org/10.1002/(SICI)1097-0258(19990215)18:3<321::AID-SIM28>3.0.CO;2-P
- Raudenbush, S. W. (1984). Magnitude of teacher expectancy effects on pupil IQ as a function of the credibility of expectancy induction: A synthesis of findings from 18 experiments. *Journal of Educational Psychology*, 76(1), 85–97. https://doi.org/10.1037/0022-0663.76.1.85
- Raudenbush, S. W., & Bryk, A. S. (1985). Empirical Bayes meta-analysis. *Journal of Educational Statistics*, 10(2), 75–98. https://doi.org/10.3102/10769986010002075

---

## 6. Outputs

- **Tables and results** in each step's tabs.
- **Publication text**: Methods and Results paragraphs in the *Publication
  Text* tab of each analysis, with the numbers filled in.
- **Excel reports**: audit report (Step 7) and reports for subgroups (with
  a *Variance Check* sheet), meta-regression, splines, publication bias, time-lag test and cumulative analysis; a CSV
  table of the meaningful-effect shares (Step 9b). The first sheet of every
  report, *Detailed Statistics*, is the table of the step's 🔢 Detailed
  Statistics tab as shown on screen (values as text, with the method beside
  each one); the other sheets hold the data used, the sampling covariances,
  the exclusions, the publication text and the settings; the subgroup and
  meta-regression reports add *Wild Cluster Bootstrap* and *Functions of
  Estimates* sheets when those panels were run. Download the report
  after running the step: if an earlier step was run again since, the sheet
  says that the step must be run again.
- **Figures**: forest, orchard, meaningful-effects, bubble, spline,
  trim-and-fill, PET-PEESE, time-lag, funnel, leave-one-out, Baujat,
  cumulative trend and map plots.
  Every plot can be customized (size, fonts, colours, labels, axis limits) and
  saved as PDF, PNG
  (adjustable DPI) and SVG, with an optional transparent background. Each plot
  cell has a **size preset** (📏 Size) and generates a figure caption. The
  presets are shares of a page (the text width of an A4 or Letter page is about
  16.5 cm); a journal's single column is close to half a page and its full
  width close to a full page:

  | Preset | Size | Title / axis labels / ticks |
  |---|---|---|
  | Full page width (the default) | 16.5 × 11.7 cm | 11 / 10 / 9 pt |
  | Two-thirds of the page | 11 × 8.6 cm | 9 / 8 / 7 pt |
  | Half page or one column | 8 × 6.9 cm | 8 / 7 / 6 pt |
  | Full page, tall | 16.5 × 22 cm | 11 / 10 / 9 pt |
  | Presentation slide (16:9) | 33.9 × 19 cm | 22 / 18 / 16 pt |

  Font sizes are the printed sizes, balanced for each size: smaller figures
  get smaller text (6 pt ticks at half a page, the smallest size most journals
  accept), slides larger text. Every font of the plot follows the preset
  (legends, annotations, group labels and footnotes take the tick or label
  size), and so do marker and bubble sizes, in proportion to the width. If you
  change the width by hand, the fonts move to the balanced sizes for that width
  and the markers are rescaled; a font you change after that is kept. Settings
  loaded from a plot recipe are not changed. Check your target journal's
  instructions, which take precedence.
- **Options in every plot cell** (except the map):
  - **Font (all figures)**: DejaVu Sans (matplotlib's default), Arial /
    Helvetica or Times New Roman. The choice applies to every figure drawn
    afterwards. When Arial or Times New Roman is not installed (as in Colab),
    the figure uses Liberation Sans or Liberation Serif, which have the same
    letter widths, and the cell says so. The orchard plot's own font list
    follows the same choice.
  - **Panel label**: a bold letter (A, B, …) at the top-left corner, for
    multi-panel figures.
  - **Axis ranges**: untick *Automatic X-axis range* (or Y) to type the
    limits, e.g. to give several panels the same scale (bubble, spline,
    leave-one-out, cumulative, funnel, PET-PEESE, time-lag and Baujat plots; the forest,
    orchard and trim-and-fill plots have their own range settings). The boxes
    start from the range of the last figure drawn.
  - **Percent-change axis** for lnRR: forest, orchard, bubble, spline,
    leave-one-out, cumulative and time-lag plots. The data stay on the lnRR
    scale; round percentages are placed at their lnRR positions, with evenly
    spaced ones when the range is narrow.
  - PDF files keep the text as editable TrueType text (font type 42),
    which journals ask for.
  These settings are saved in plot recipes; recipes saved before they existed
  load and redraw as before. The map is saved as an interactive HTML file
  (PNG/PDF/SVG too if the `kaleido` package is installed). In Colab, saved files
  appear in the *Files* panel on the left.
- **Project file** and **plot recipes** for reproducibility (Section 4).

**File names.** Every file is named after what it contains, so the files can be
uploaded as supplementary material as they are:

`<Analysis>_<settings>_<k>ES-<studies>st[_F-<filters>].<ext>`

| Part | Meaning | Example |
|---|---|---|
| Analysis | the analysis or plot | `Subgroups`, `MetaRegression`, `ForestPlot` |
| settings | moderators (first 4 letters; more than two: `+Nmore`) and settings that differ from the defaults (`2level`, `noCR2`, `z`, `90CI`) | `meth`, `time+meth`, `time-adj-meth` |
| `ES-st` | effect sizes and studies used by that analysis | `102ES-29st` |
| `F-` | Step 3 filters: column (first 3 letters, more if two columns start alike), then the kept value (3 letters) or how many values were kept | `F-hab-mar`, `F-met2of3` |

Examples: `Overall_102ES-29st.xlsx`, `Subgroups_meth_95ES-27st_F-hab-mar.xlsx`,
`ForestPlot_meth_95ES-27st_F-hab-mar.pdf` and its recipe
`ForestPlot_meth_95ES-27st_F-hab-mar_recipe.json`. The project file is named
after the project and its revision: `Biomass-MA_project_r012.json`.
The full settings and filters are inside each file (protocol sheet, recipe,
Data selection section). A name that was already written in the session gets
`_v2`, `_v3`. A name typed in a plot cell's *Filename* box replaces the
automatic one.

---

## 7. Troubleshooting

| Problem | Solution |
|---|---|
| "CoMeta setup not found in this session" | Run Cells 1 and 1b again (the runtime was restarted or the cells were not run). |
| A dashboard shows an inner scroll bar, or you prefer one | In Colab each step's output grows to its full height. To get Colab's scrolling back, set `COMETA_FULL_HEIGHT_OUTPUT = False` in Cell 1 (just above `es_null_value`) and re-run Cell 1. |
| Package versions differ from the tested set (log of Step 27) | Usually harmless; the analysis runs with the installed versions. |
| A step says an earlier step is missing | Run the steps in order. If you change something in an early step, re-run the following steps. |
| A red *Reproducibility Mode stopped* box after restoring an analysis | A saved setting is not available with the data in this session (e.g. a filter column or a moderator that is not in the data). Check that you restored the right analysis and that the earlier steps ran with its data; nothing was run, so no wrong result was produced. |
| A yellow *Stale Results Detected* box | An earlier step was run again (e.g. Step 7, or Step 9 for Step 9b) after this one: its results are still the old ones. Run this step again. Out-of-date results cannot be saved to the project. |
| "'year' column not found" (time-lag test or cumulative analysis) | Add a `year` column to your data. |
| No map types available | Map latitude/longitude or country in Step 2. |
| A subgroup is missing from the results | It has fewer papers or observations than the Step 8 thresholds; see the processing log in Step 9. |
| Step 9b takes long | Use 50 or 200 bootstrap resamples to explore thresholds, then 1000 for the final run; the progress line shows the time left. |
| Step 9b shows no subgroups | Run Step 9 first. If Step 9 fell back to separate per-group fits, the subgroup shares are not computed (a note says so). |
| "… resamples could not be fitted" (Step 9b) | A small subgroup was missing from some bootstrap resamples; those resamples are skipped. With many skipped, the subgroup CIs are unreliable. |
| "This recipe is for a … plot" | Load a plot recipe in the plot cell that saved it (e.g. a forest-plot recipe in Step 10). |
| The map cannot be saved as PNG/PDF | Install `kaleido` (`pip install kaleido`) or use the interactive HTML file and the camera button on the map. |
| You want to see the warnings | Numerical messages from numpy/scipy while models are fitted (e.g. "invalid value encountered") come from trial values the optimiser rejects; CoMeta checks convergence itself, so they are not printed. CoMeta's own messages appear as a short yellow line. Both are kept in the *Warnings log* in Step 27. |
| Google Sheets does not connect | Allow the Google sign-in pop-up, or download the sheet and use *Upload Excel/CSV*. |

---

## 8. Validation suite (for developers)

CoMeta keeps all its code in the notebook on purpose: you can read how every
number is computed, change it, and try new ideas. The **validation suite**
(the 🧪 cells after Step 27) is the verification system for those changes.
Each validation recomputes a CoMeta result in R (`metafor`, `clubSandwich`,
`MetaUtility`) and checks that the two agree.

**It runs on your analysis.** The validations use the data, the sampling
variance–covariance matrix (including shared controls), the settings and the
results of the steps you ran in this session. Change a cell, re-run your
analysis and the matching validation, and you see right away, on your own
data, whether CoMeta still matches R.

How to use it:
1. Run your analysis (Steps 2–27, or the steps you changed).
2. Run **Validation: Imports & R Setup** (installs/loads the R packages).
3. Run the validations you need, then **Validation Summary & Export**.

Each validation is *PASS*, *FAIL*, *not run* (the analysis step it checks was
not run in this session, e.g. Validation 3 needs Step 9) or *skipped*. A
validation that crashes is recorded as *FAIL*.

**Reference datasets (optional).** Tick *Also run the fixed reference
datasets* in the R setup cell to add fixed benchmarks (`metadat` datasets and
simulated edge cases: shared controls, missing years, singletons, unbalanced
clusters). They reach code paths your data may not use; validations that use
only them (6 and 8) are *skipped* while the box is unticked. The Monte Carlo
validations (2, 5, 9, 27: bias and coverage) and the unit tests (11) use generic
simulated data and do not depend on your analysis. So does Validation 29
(machine learning): it simulates three-level data with a known threshold, a
known interaction or no moderator effect, and checks Steps 16 and 16b. The
checks are SHAP, ALE and partial dependence finding the threshold; the
interaction screen finding true interactions while rarely flagging additive
pairs; the coverage of the CV+ prediction interval on new studies; and folds
that hold out whole studies, against the leakage of row-wise folds; and how
rarely Step 16's lead rule flags a moderator when no moderator has an
effect. It needs the Step 16 cell to have been run (not used) and takes
about 10 min, with a time budget (`V29_MAX_MINUTES`). If the budget stops it
before a graded check has 5 replicates, that check is shown as
**INCOMPLETE** (neither passed nor failed) and the summary lists Validation
29 as INCOMPLETE, not PASS; its summary line gives the run time and the
replicates done per part. **Validation 29b** (long, opt-in, off by default;
hours) measures the coverage of the What-if confidence interval and checks
the lead rule on 200 fresh null datasets; **Validation 29c** (also opt-in;
about 37 CPU-hours) repeats the key checks with 15, 20 and 30 studies and
with missing moderator values; **Validation 29d** (also opt-in; about 31
CPU-hours) compared two stricter lead gates and chose the calibrated one;
**Validation 29e** (also opt-in; about 34 CPU-hours) checks that gate with
heavy-tailed or skewed study effects, uneven within-study noise, shared
control groups and missing moderators (false leads 2.5–7% in every
setting with 15–40 studies); **Validation 29f** (also opt-in; about 21
CPU-hours) compares the forest trying 3 instead of 2 of 6 columns per
split (same false-lead rate and threshold power, weak interaction found
more often). None of them is part of the summary.

The summary cell exports the results, with package versions, to
`cometa_validation_results.json`.

---

## 9. Citation, license and contact

**Version.** This is CoMeta **1.0.1**. The version appears in the notebook
header and is recorded in every project file, Excel report and validation
export. [CHANGELOG.md](CHANGELOG.md) lists the changes between versions.

**Authors.** Erick J. Lopez-Arredondo, Karla Y. Ledesma Medina and Hugo V.
Perales-Vela.

**How to cite.** If you use CoMeta in published work, please cite the software
and the methods papers it relies on (the generated publication text lists
them):

> Lopez-Arredondo, E. J., Ledesma Medina, K. Y., & Perales-Vela, H. V. (2026).
> *CoMeta: A no-code, glass-box platform for multilevel meta-analysis*
> (Version 1.0.1) [Software]. Zenodo. https://doi.org/10.5281/zenodo.24766307

The release is archived on Zenodo; the source code is at
https://github.com/ErickJLA/CoMeta. The same citation is in
[CITATION.cff](CITATION.cff) (GitHub's **Cite this repository** button gives
it in APA and BibTeX) and in the notebook header.

**License.** CoMeta is free software, released under the
[GNU General Public License v3.0 or later](LICENSE). You may use, study,
change and share it. If you distribute a modified version, it must also be
released under the GPL with its source code.

Questions, bug reports and suggestions are welcome through the
[GitHub issues](https://github.com/ErickJLA/CoMeta/issues) page.
To fix something, add a method or keep your own version of CoMeta, see
[CONTRIBUTING.md](CONTRIBUTING.md).
