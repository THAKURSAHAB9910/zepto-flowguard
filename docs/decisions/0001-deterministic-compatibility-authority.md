# ADR-0001: Deterministic Compatibility Rules as Authoritative Core

- **Status:** Accepted
- **Date:** 2026-12-14

## Context
Data-contract governance requires predictable, auditable compatibility verdicts (`FULLY_COMPATIBLE`, `BACKWARD_COMPATIBLE`, `FORWARD_COMPATIBLE`, `CONDITIONAL`, `BREAKING`, `UNKNOWN`). Allowing an ML model or LLM explanation layer to override compatibility rules introduces non-determinism and silent regressions.

## Decision
`backend/flowguard/compatibility.py` (`evaluate_compatibility`) is the sole authority for contract compatibility classification. `RiskScorer` (`backend/flowguard/scorer.py`) provides an advisory pre-validation risk score, and `generate_grounded_explanation` (`backend/flowguard/explainer.py`) summarizes extracted evidence without altering verdicts.

## Consequences
- Every compatibility verdict maps to an explicit `rule_id` and `rule_trace`.
- Even when ML risk scoring is gated (`Phase 9`), FLOWGUARD remains production-usable for deterministic compatibility checks.
