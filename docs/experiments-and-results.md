# Experiments and Results

All real-data and synthetic experiments are stored in separate artifacts and never merged.

## 1. Real Public OSS Benchmark (`real_data/real_eval_report.json`)

- **Dataset:** `44` real historical transitions across `5` repositories (`cloudevents-spec`: 2, `mcp-spec`: 21, `box-openapi`: 7, `frictionless-specs`: 4, `asyncapi-schemas`: 10).
- **Verified Executable Subset (`n = 10`, `3` failures / `7` compatible across `cloudevents-spec` and `asyncapi-schemas`):**

| Method | Precision | Recall | F1 | False Negatives | Confusion (`[[TN, FP], [FN, TP]]`) |
| --- | ---: | ---: | ---: | ---: | --- |
| Schema-Only Deterministic Check | 0.6000 | 1.0000 | 0.7500 | 0 | `[[5, 2], [0, 3]]` |
| Compatibility-Rule Baseline | 0.7500 | 1.0000 | 0.8571 | 0 | `[[6, 1], [0, 3]]` |
| Compatibility + Verified Lineage | 0.7500 | 1.0000 | 0.8571 | 0 | `[[6, 1], [0, 3]]` |
| Supervised ML Risk Ranking | — | — | — | — | **GATED (`n=10 < 50`)** |

- **Lineage Coverage Across All 44 Real Records:** `23` transitions had confirmed Python SDK or TypeScript `schema.ts` bindings (`cloudevents-spec`, `mcp-spec`), while `21` transitions (`box-openapi`, `frictionless-specs`, `asyncapi-schemas`) had `UNKNOWN` external runtime consumers, including `10` deterministic `potential_breaking_change` records without runtime telemetry.
- **Error Analysis:** Compatibility rules eliminated false positives caused by conditional/additive changes flagged by naive schema diffs (`FP` dropped `2 → 1` on verified outcomes).

## 2. Quarantined Synthetic Stress-Test (`ml/artifacts/metrics.json`)

Evaluated via 4-fold `GroupKFold` (`n = 1,200` synthetic samples across `12` contract families; **synthetic priors only**):

| Model / Baseline | Precision | Recall | F1 | PR-AUC | Brier Score | Confusion (`[[TN, FP], [FN, TP]]`) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Deterministic-Rule Baseline | 0.7619 | 0.6055 | 0.6748 | 0.7201 | 0.2278 | `[[383, 130], [271, 416]]` |
| Schema-Only Logistic Regression | 0.7205 | 0.7918 | 0.7545 | 0.7620 | 0.1976 | `[[302, 211], [143, 544]]` |
| Schema-Only Random Forest | 0.7297 | 0.7467 | 0.7381 | 0.7660 | 0.2001 | `[[323, 190], [174, 513]]` |
| **Compatibility + Lineage Logistic Regression (Selected)** | **0.7696** | **0.8268** | **0.7972** | **0.8484** | **0.1653** | `[[343, 170], [119, 568]]` |
| Compatibility + Lineage Random Forest | 0.7687 | 0.8370 | 0.8014 | 0.8442 | 0.1663 | `[[340, 173], [112, 575]]` |
| Compatibility + Lineage HistGradientBoosting | 0.7642 | 0.8253 | 0.7936 | 0.8420 | 0.1732 | `[[338, 175], [120, 567]]` |

### Synthetic Feature Ablations (Random Forest)

| Variant | Precision | Recall | F1 | PR-AUC | Brier Score |
| --- | ---: | ---: | ---: | ---: | ---: |
| `full_rf` | 0.7687 | 0.8370 | 0.8014 | 0.8442 | 0.1663 |
| `without_lineage_rf` (Schema-Only) | 0.7297 | 0.7467 | 0.7381 | 0.7660 | 0.2001 |
| `without_historical_priors_rf` | 0.7733 | 0.8341 | 0.8025 | 0.8420 | 0.1676 |
| `without_deterministic_signals_rf` | 0.7455 | 0.8486 | 0.7937 | 0.8357 | 0.1754 |
| `lineage_and_history_only_rf` | 0.6719 | 0.8049 | 0.7325 | 0.7646 | 0.2052 |

*Finding:* On synthetic stress-test data, HistGradientBoosting did not beat Logistic Regression (`0.8420` vs `0.8484` PR-AUC), so Logistic Regression is retained as the simpler, better-calibrated simulator model.
