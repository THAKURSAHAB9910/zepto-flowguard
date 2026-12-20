# Data and ML Methodology

## 1. Prediction Target & Pre-Validation Leakage Guard

- **Target (`causes_consumer_failure`):** Binary outcome indicating whether a proposed schema change causes at least one downstream consumer compatibility failure.
- **Leakage Guard:** Every feature in [ml/features.py](file:///d:/educate.ai2/ml/features.py) is computed strictly from pre-validation artifacts (v1/v2 schema diff, static lineage graph, and pre-change contract priors). Validation outputs (`ValidationResult`, exit codes, pytest logs) are **never** used as input features.

### Feature Groups (`FULL_FEATURES`, 18 total)

| Group | Features |
| --- | --- |
| **Schema-Only (`SCHEMA_ONLY_FEATURES`, 10)** | `changed_field_count`, `added_field_count`, `removed_field_count`, `type_change_severity`, `required_nullability_delta`, `enum_narrowing_count`, `constraint_tightening_count`, `explicit_rename_count`, `deterministic_breaking_signal`, `deterministic_conditional_or_unknown` |
| **Lineage & Pre-Change History (`LINEAGE_AND_HISTORY_FEATURES`, 8)** | `affected_consumer_count`, `max_consumer_criticality`, `mean_consumer_criticality`, `lineage_depth`, `transformation_complexity`, `unknown_lineage_ratio`, `historical_failure_rate`, `contract_change_frequency` |

## 2. Label Provenance Policy & Phase 9 Decision Gate

In [ml/real_eval.py](file:///d:/educate.ai2/ml/real_eval.py), real OSS schema transitions are classified into five non-overlapping label-quality categories:
1. `confirmed_compatibility_failure` — independently verified by an executable consumer test or public fixture failing under v2.
2. `confirmed_compatible_verified` — independently verified by executable consumer tests/fixtures passing under v2.
3. `potential_breaking_change` — deterministic breaking schema diff without runtime consumer telemetry.
4. `missing_consumer_evidence` — specification-only transition lacking consumer code or runtime telemetry.
5. `unrelated_validation_failure` — fixture already failed baseline v1 validation.

**Phase 9 Decision Gate (`MIN_VERIFIED_REAL_SAMPLES_FOR_ML = 50`, `MIN_VERIFIED_REPOS_FOR_ML = 4`):**
Because the real OSS benchmark currently yields only **10** independently verified binary outcomes across **2** repositories (`3` positive failures, `7` compatible), the gate triggers **`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`**. FLOWGUARD refuses to train a production ML classifier on `n = 10` or manufacture positive labels from deterministic rules.

## 3. Quarantined Synthetic Simulation (`ml/dataset.py`, `ml/train_and_eval.py`)

For controlled architectural and ablation testing, `generate_synthetic_dataset(n_samples=1200, seed=42)` generates `1,200` synthetic proposals across `12` quick-commerce contract families using hand-designed logit priors combining schema severity, consumer criticality, unknown lineage ratio, and `5%` symmetric label noise.
- **Splitting:** 4-fold `GroupKFold` grouped by `contract_family` so held-out contract families are unseen during training.
- **Quarantine:** Marked `SYNTHETIC_STRESS_TEST_ONLY` (`not_real_production_evidence: true`). Never presented as real-world predictive accuracy.
