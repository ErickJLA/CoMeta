# CoMeta 1.2.0: hand checks in Colab before the release

Every item below was tested headless (unit tests, `validation/scripts/`
and HTML or PNG snapshots of the displays). None has been seen in Colab
itself, where widgets, layout and downloads can behave differently. Tick
each box in a fresh Colab session, running the notebook from the top.

## Data for the checks

| Dataset | Studies | What it triggers |
|---|---|---|
| Built-in *Curtis et al.* (Step 2, example data) | 29 | below 30 (warning) and below 40 (cautions, power note); Step 16's gate does not pass, so there are no leads |
| Built-in *Konstantopoulos* | 11 | below 20: tuning in Step 16b is greyed out |
| Built-in *Raudenbush* | 19 (19 rows) | fewer than 30 rows: Step 16 refuses to run, with a message |
| `check_25_studies.csv` | 25 | below 30 and 40, with a real 0.4 step in `dose` |
| `check_45_studies.csv` | 45 | 40 or more: no small-study cautions and no power note; a real step, so leads appear |

Make the two CSV files with `python validation/scripts/make_check_data.py`
(seed 2024, `dose_copy` = dose + N(0, 0.5²); it prints the Spearman ρ between them). In Step
2, load each one as **Pre-calculated (Effect/SE)**, with `yi` as the effect,
`vi` as the variance and `id` as the study. Then run Steps 3–7. In Step 16,
tick `dose`, `dose_copy`, `noise`, `ph` and `site`.

## Step 16: Exploratory Meta-Forest

Run each dataset that is listed. "<40" means check with `check_25_studies.csv`
(and Curtis where it says so). "≥40" means check with `check_45_studies.csv`.

**Card 1, "Which moderators help predict the effect sizes?"**
- [ ] Drop-one importance comes first: bars ordered by drop, a black line
      from the smallest to the largest drop, and the value with "· lead"
      beside each lead (≥40).
- [ ] "Permutation importance (used for the leads)" follows below, with the
      consistent / unstable / none legend.
- [ ] Curtis (gate not passed): no drop-one bars; instead "The forest does
      not predict held-out studies better than their mean, so its importance
      values aren't meaningful here; see the Explain tab for details." The
      permutation bars follow, under the ⚠️ weak-fit caution.
- [ ] ℹ️ The strongly-associated note names `dose` and `dose_copy` with
      Spearman ρ ≥ 0.7, and is absent on Curtis (its largest association is
      0.43).
- [ ] The tooltips on the bars show the range and "drop > 0 in k of 5
      repeats".

**Card 2, "How do the moderators act?"**
- [ ] Directions and shapes; any highlighted interactions (with ≥40, a
      `dose × dose_copy` pair may appear).

**Card 3, "How well does the forest predict?"**
- [ ] Cross-validated R² (mean over repeated study splits) with the
      out-of-bag R² beside it.
- [ ] On Curtis, "R² is below 0".

**Card 4, "What to do next"**
- [ ] The sentence "Leads come from the calibrated lead gate and
      permutation importance, not from drop-one importance" (all datasets).
- [ ] Leads listed with the step to test them in and "helps in k of 5
      folds" (≥40, <40).
- [ ] Curtis: "No lead: …" with the gate's reason.
- [ ] ⚠️ The small-study caution ("about 1 time in 20 … Validation 29d")
      appears only when there are leads and fewer than 40 studies (<40),
      never at ≥40.
- [ ] ℹ️ The power note "No lead does not mean no effect: with about 20
      studies, weak moderator effects and interactions are often missed."
      appears below 40 (Curtis and <40), with or without leads, and not at
      ≥40.
- [ ] ℹ️ The stand-in note ("… is a lead, but its drop-one importance is …
      (≤ 0) … most associated with …") appears for any lead whose drop is
      ≤ 0. Whether one occurs depends on the data; see the note at the end.

**Plain-words summary (top)**
- [ ] "Removing <b>dose</b> costs the forest the most predictive accuracy
      (drop-one importance …)" when the top drop is > 0.
- [ ] The study warning below 30 studies (Curtis, <40 file).
- [ ] The weight-share caution only when one study holds more than 25% of
      the weight (none of these datasets should show it).

**Detailed Statistics**
- [ ] Curtis: the drop-one section keeps its table and has a "Caution: weak
      fit" row ("… may describe noise …").
- [ ] The "Drop-one importance" section comes before "Permutation
      importance": a method row ("the primary importance display"), one row
      per moderator, then "Strongly associated moderators" (≥40),
      "Lead …: drop ≤ 0" rows when they occur, and "Association measures".
- [ ] "Leads for post hoc tests" starts "leads come from the calibrated lead
      gate and permutation importance, not from drop-one importance".
- [ ] "Lead gate (calibrated)", "Null datasets beaten", "Null model" (≥40).
- [ ] "Leads: caution with few studies" (<40 with leads) and "Leads: power
      with few studies" (Curtis, <40); neither at ≥40.
- [ ] "Moderators tried per split: half of the columns".
- [ ] The interaction screen's "Power with few studies" row (<40).

**📈 Explain tab**
- [ ] Plot list: beeswarm, dependence, ALE, PDP + ICE and "Importance:
      drop-one and permutation, every moderator".
- [ ] Importance figure: drop-one panel on the left (with the range lines),
      permutation on the right, ordered by drop-one.
- [ ] Its caption begins "Left (primary): drop-one importance" and, at ≥40,
      includes the strongly-associated sentence.
- [ ] On Curtis, every figure carries the weak-fit caution above it and in
      its caption.
- [ ] The SHAP dependence caption adds the interaction power note (<40).
- [ ] Size presets, figure options, recipe save / load, PNG and PDF download.

**Results text (Publication tab)**
- [ ] Methods: the paragraph "Drop-one importance. As the main importance
      measure (the leads use permutation importance, as above) …", with the
      association measures named.
- [ ] Results: "Leads were taken from the calibrated lead gate and
      permutation importance, not from drop-one importance." before the
      leads; the drop-one sentence; any stand-in and strongly-associated
      notes; the power note (<40).
- [ ] References include Lei et al. (2018) and Hooker et al. (2021).

**Excel report and project file**
- [ ] Excel: the sheets Detailed Statistics, Permutation Importance,
      Drop-one Importance, Moderator Effects and SHAP Values.
- [ ] Save a project file at ≥40, restart the runtime, restore it: the same
      dashboard (drop-one first, the same notes) without re-running.

**Steps 9, 12 and 14**
- [ ] After Step 16 flags a lead (≥40), testing `dose` in Step 12 or 14
      shows the "post hoc test" note; testing `noise` does not.

**Guards**
- [ ] Raudenbush: Step 16 refuses to run ("Insufficient data (N=19)").

## Steps 9 and 12 (the entries formerly under 1.0.1)

Use Curtis with `method` as the subgroup in Steps 8–9 and `time` in Step 12.
- [ ] Step 9, Variance Check: each subgroup of the separate-variance model
      has a prediction interval. It appears in the tab, in the Detailed
      Statistics, in the publication text and in the Excel *Variance Check*
      sheet. Step 11's orchard plot ("Own variances per subgroup") uses it.
- [ ] Steps 9 and 12, Detailed Statistics: the functions-of-estimates panel
      (for example a ratio of two subgroup means) gives a delta-method and
      a Monte Carlo interval. They appear in the publication text, the Excel
      sheet *Functions of Estimates* and the project file's key results.

## Step 16b: Predictive Benchmark

- [ ] Options: Repeats (5/10), **Seed** (42), **Primary tree model**
      (meta-forest by default) and the tuning checkbox with its estimated
      run time.
- [ ] Konstantopoulos (11 studies): the tuning checkbox is greyed out, with
      the reason.
- [ ] Dashboard verdict against the primary tree model. The verdict caution
      ("verdict is less reliable …") appears below 40 studies only when the
      verdict favours the trees (<40), and never at ≥40.
- [ ] Leakage check row, scores per repeat (figure, recipe and download),
      Detailed Statistics and the Excel report.
- [ ] Tuning ticked (≥40): the Tuning sheet, the settings chosen per fold,
      and the verdict on the tuning gain.
- [ ] Seed 7 saved in a project file: restoring it runs with seed 7.

**🔮 What-if tab**
- [ ] The form is pre-filled with medians and the most frequent levels;
      "↺ Typical values" restores them.
- [ ] The model dropdown defaults to the primary tree model and marks the
      primary and the highest-R² model; choosing another model shows the
      note that the choice is not reflected in the intervals.
- [ ] The card shows the prediction, the approximate bootstrap CI with the
      measured-coverage sentence (Validation 29b/29c, at the nearest
      simulated number of studies), and the CV+ prediction interval with the
      worst-case floor sentence.
- [ ] A value outside the observed range, and a sparse combination, are
      flagged.
- [ ] "Linear form in doubt" appears when the meta-regression is chosen
      although the verdict favours the trees.
- [ ] The scenarios table and "Clear scenarios"; the scenarios appear in the
      Detailed Statistics, the Results text and the Excel report.

## Validation cells

- [ ] Validation 11 (unit tests), after running only Steps 1–7 and 16:
      green banner "All software unit tests passed that ran", with the line
      "⏭️ Some tests were skipped because these steps have not been run in
      this session: Step 12 …; Step 14 …; Step 19 …; Step 9 …". The log ends
      with the SKIPPED lines and their reasons.
- [ ] Validation 11 after running every step: all tests pass and there is no
      skip line.
- [ ] Validation 29: 17 PASS and 7 INFO. **Time it in Colab** (the cell's
      summary line gives the run time and the minutes per part; 12.6 min
      headless on the last run). If it exceeds 15 minutes, or any part is
      INCOMPLETE, report the time per part to the maintainer before the
      release.
- [ ] Validations 29b–29g: each is off by default and prints that it was
      skipped; none enters the validation summary.
- [ ] Validation summary and export list Validation 11 and 29.

## Release steps (after the checks)

- [ ] `COMETA_VERSION` (Cell 1) and `CITATION.cff` (`version`,
      `date-released`) changed to 1.2.0 and the release date; the
      CHANGELOG heading changed from "unreleased" to that date.
- [ ] Merge `ML-Cometa` into `main`, then tag `v1.2.0`. The Zenodo DOI
      follows the GitHub release.
- [ ] The Colab badge in the README opens `main`; check it after the merge.

## A note on the stand-in check

The stand-in note needs a lead whose drop-one importance is ≤ 0. That
happens when two leads carry the same information and the forest uses
either one. In a headless run of Step 16 on `check_45_studies.csv` (seed
2024, `dose_copy` = dose + N(0, 0.5²)), the leads were `dose`, `dose_copy`
and `ph`, and the drops were dose +0.041, noise +0.021, ph +0.014, site
+0.005 and dose_copy −0.007. So `dose_copy` gets the note, naming `dose`.
`ph` has no effect in the simulation: it is a false lead, which the
calibrated gate allows about 1 time in 20. Expect the same numbers in Colab
up to library versions. If they differ there, the unit test
`test_ml_drop_one_stand_in_note_for_a_lead_with_drop_le_0` still checks the
note on the dashboard, in the Detailed Statistics and in the Results text.
