"""The Curtis et al. example data through Steps 1–7, as Validation 29 expects (a
loaded dataset); two missing SDs and invented years exercise the data checks."""
import numpy as np, pandas as pd
_raw = pd.DataFrame({k: v for k, v in CURTIS_DATA.items()})
_raw = _raw[['id', 'xe', 'sde', 'ne', 'xc', 'sdc', 'nc', 'method', 'fungrp', 'time']].copy()
_raw['id'] = _raw['id'].astype(str)
_rng = np.random.default_rng(2024)
_years = {s: int(_rng.integers(1985, 1998)) for s in pd.unique(_raw['id'])}
_raw['year'] = _raw['id'].map(_years)
_raw.loc[[3, 17], 'sde'] = np.nan
ANALYSIS_CONFIG.clear()
ANALYSIS_CONFIG.update({
    'data_type': 'raw', 'effect_size_type': 'lnRR',
    'es_config': {'effect_col': 'lnRR', 'var_col': 'var_lnRR', 'se_col': 'SE_lnRR',
                  'ci_lower_col': 'CI_lower_lnRR', 'ci_upper_col': 'CI_upper_lnRR',
                  'effect_label': 'log Response Ratio', 'effect_label_short': 'lnRR',
                  'type': 'lnRR', 'has_fold_change': True, 'null_value': 0, 'scale': 'log',
                  'allows_negative': False},
    'sd_missing_strategy': 'nakagawa_missing_cases', 'sd_zero_strategy': 'drop',
    'bias_correction': True,
})
ANALYSIS_CONFIG['clean_dataframe'] = _raw.copy()
globals()['raw_data_standardized'] = _raw.copy()
_ok, _res = run_processing(_raw)
globals()['data_filtered'] = _res['data_filtered']
run_calculation()
_oc = OverallController(ANALYSIS_CONFIG)
_oc.run_analysis()
assert ANALYSIS_CONFIG.get('overall_results'), "Step 7 did not store results"
_ad = ANALYSIS_CONFIG['analysis_data']; _v = ANALYSIS_CONFIG['vcv_matrices']
print(f"[fixture] {len(_ad)} effect sizes, {_ad['id'].nunique()} studies, "
      f"{sum(1 for m in _v.values() if np.count_nonzero(m - np.diag(np.diag(m))))} VCV blocks with covariances, "
      f"mu = {ANALYSIS_CONFIG['overall_results']['reported']['mu']:.4f}")
