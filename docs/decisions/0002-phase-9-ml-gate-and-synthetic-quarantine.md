# ADR-0002: Phase 9 ML Decision Gate and Synthetic Data Quarantine

- **Status:** Accepted
- **Date:** 2026-12-14

## Context
An initial synthetic ML benchmark (`ml/dataset.py`) generated positive failure labels from simulated priors incorporating deterministic severity signals. When audited against real public OSS repositories (`real_data/real_benchmark.json`), only `10` out of `44` real transitions had independently executable pass/fail outcomes across `2` repositories (`cloudevents-spec` and `asyncapi-schemas`).

## Decision
1. Separate `real_data/` evaluation (`ml/real_eval.py`) from synthetic simulation (`ml/train_and_eval.py`).
2. Enforce a Phase 9 Decision Gate requiring `>= 50` independently verified real outcomes across `>= 4` repositories before enabling ML risk ranking for gating.
3. Mark real-contract ML prediction as `EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS` and quarantine synthetic ML metrics under `SYNTHETIC_STRESS_TEST_ONLY`.

## Consequences
- Eliminates circular evaluation and inflated performance claims.
- Documents exact missing CI/Schema-Registry telemetry required to lift the ML gate.
