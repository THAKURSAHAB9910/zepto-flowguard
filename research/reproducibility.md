# Reproducibility Guide

## Environment Determinism

- Python `3.14.10`, pinned ranges in [requirements.txt](../requirements.txt).
- Deterministic random seed `seed = 42` in `ml/dataset.py` (`np.random.default_rng(42)`) and `random_state = 42` across scikit-learn estimators (`ml/train_and_eval.py`).

## Exact Commands to Reproduce All Artifacts

### 1. Rebuild Real OSS Benchmark (`real_data/real_benchmark.json`)
```powershell
.\.venv\Scripts\python.exe real_data\build_real_benchmark.py
```
Expected summary: `Total real records: 44` across `cloudevents-spec` (2), `mcp-spec` (21), `box-openapi` (7), `frictionless-specs` (4), `asyncapi-schemas` (10).

### 2. Reproduce Real-Data Evaluation & Phase 9 Gate (`real_data/real_eval_report.json`)
```powershell
.\.venv\Scripts\python.exe ml\real_eval.py
```
Expected gate output: `EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS` (`n = 10` verified outcomes, `Compatibility-Rule Baseline` F1 `0.8571`).

### 3. Reproduce Quarantined Synthetic Stress-Test (`ml/artifacts/metrics.json`, `risk_model.joblib`)
```powershell
.\.venv\Scripts\python.exe -m ml.train_and_eval
```
Expected selected simulator: `logistic_regression_full` (PR-AUC `0.8484`, Brier `0.1653`).

### 4. Run Full Automated Verification Suite
```powershell
.\.venv\Scripts\python.exe -m pytest tests synthetic_repo/tests -v
```
Expected result: `29 passed`.
