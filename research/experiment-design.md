# Research Experiment Design

## Research Questions

1. **RQ1 (Compatibility Precision):** Does combining structural schema diffs with deterministic compatibility rules reduce false-positive break alerts compared to naive schema-change checks on real OSS schema transitions?
2. **RQ2 (Lineage Value & Blind Spots):** Across public schema repositories, what fraction of transitions have verifiable downstream code/type/test lineage versus unobserved (`UNKNOWN`) external consumer dependencies?
3. **RQ3 (Leakage-Safe ML Risk Prediction):** Can pre-validation schema + lineage features predict downstream consumer failure risk without post-validation leakage, and do real public OSS repositories provide enough independent labels to train/evaluate a supervised model?

## Experimental Controls

- **Leakage Prevention:** Features (`ml/features.py`) exclude all post-validation runtime results. Synthetic cross-validation (`ml/train_and_eval.py`) uses 4-fold `GroupKFold` grouped by `contract_family`.
- **Real vs. Synthetic Isolation:** `ml/real_eval.py` reads exclusively from `real_data/real_benchmark.json` (`0` synthetic rows).
- **Decision Gate:** Supervised ML evaluation is gated unless `verified_samples >= 50`, `verified_repos >= 4`, and `positive_failures >= 15`.

## Outcomes & Limitations

- **RQ1:** On `n = 10` verified real outcomes, compatibility rules improved Precision from `0.6000` (schema-only) to `0.7500` at `1.0000` Recall (`F1: 0.7500 → 0.8571`).
- **RQ2:** `23 / 44` real transitions had confirmed SDK or TypeScript `schema.ts` bindings; `21 / 44` had `UNKNOWN` external consumer impact.
- **RQ3:** Real-data ML training is gated (`n = 10 < 50`). Synthetic ablation confirms lineage features improve `RandomForest` PR-AUC (`0.7660 → 0.8442`) under simulated priors, but this remains unvalidated on real production telemetry.
