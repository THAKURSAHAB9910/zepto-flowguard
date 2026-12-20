# ZEPTO FLOWGUARD — Implementation Audit & Real-Data Report

## 1. Feature Implementation Status

### Implemented
- **Contract Ingestion & Parsing (`backend/flowguard/parser.py`):** JSON Schema (`$defs`, `definitions`, bundled URI `$ref`, nested objects, arrays, union nullability, defaults, enums, constraints, root `not`/`allOf`/`oneOf`/`anyOf`), OpenAPI 3.x (`components.schemas`), and Avro `.avsc` (`record`, unions, defaults, aliases). External `$ref`s and unsupported formats (`protobuf`, etc.) are rejected cleanly.
- **Schema & Field-Level Diff (`backend/flowguard/diff.py`):** Detects additions, removals, type changes, required/nullability flips, defaults, enums, constraints, `additionalProperties`, root composition rules, and explicit `rename_map` mappings.
- **Deterministic Compatibility Engine (`backend/flowguard/compatibility.py`):** Implements all 6 classifications (`FULLY_COMPATIBLE`, `BACKWARD_COMPATIBLE`, `FORWARD_COMPATIBLE`, `CONDITIONAL`, `BREAKING`, `UNKNOWN`).
- **Evidence-Grounded Lineage (`backend/flowguard/lineage.py`, `backend/flowguard/evidence.py`):**
  - Real OSS mode (`repo_scope="real"`): Verified SDK/code references in `cloudevents/sdk-python`, TypeScript `schema.ts` interfaces in `mcp-spec`, test references in `asyncapi-schemas`, and explicit `UNKNOWN` downstream boundaries on schema-only repos (`box-openapi`, `frictionless-specs`).
  - Synthetic mode (`repo_scope="synthetic"`): AST/SQL/test discovery across `synthetic_repo/` (`CONFIRMED`, `INFERRED`, `UNKNOWN` edges with line-level snippets, path-traversal protection, and secret redaction).
- **Real OSS Schema Benchmark (`real_data/build_real_benchmark.py`):** Extracted **44** real historical schema transitions from **5** public repositories (`cloudevents-spec` [2], `mcp-spec` [21], `box-openapi` [7], `frictionless-specs` [4], `asyncapi-schemas` [10]), with real commit/version IDs and repository licenses (`Apache-2.0`, `MIT`, `CC-BY-4.0`).
- **Bounded State Machine, Approval Gate, Validation & Audit (`backend/flowguard/state_machine.py`, `validator.py`, `audit.py`):** `INSPECT -> PARSE -> DIFF -> TRACE -> CLASSIFY -> SCORE -> EXPLAIN -> APPROVE -> VALIDATE/REJECTED -> REPORT`, persisted in SQLite (`data/flowguard.db`) and JSONL (`data/audit_trail.jsonl`).
- **Workspace UI (`frontend/`):** React + TypeScript + Vite SPA in FlowGuard palette (`#F5F0E8`, `#FBF9F5`, `#B9CFC1`, `#D5E9E2`, `#547A68`, `#28312F`), Real-Data-First workspace, interactive SVG lineage graph, Evidence Drawer, Real Eval & ML Gate view, and Audit Trail.

### Partial / Gated
- **Supervised ML Failure Risk Prediction (`ml/real_eval.py`, `ml/train_and_eval.py`):**
  - On real public OSS repositories, **Phase 9 Decision Gate triggered (`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`)** because only **10** transitions had independently executable pass/fail outcomes across **2** repositories (`3` positive failures, `7` negative compatible), whereas **34** lacked runtime consumer telemetry.
  - A synthetic stress-test ML pipeline (`ml/train_and_eval.py`, `1,200` simulated records across 12 contract families) exists strictly **quarantined** for architectural demonstration and is explicitly marked non-production.
- **Explanation Layer (`backend/flowguard/explainer.py`):** Implemented as an evidence-grounded deterministic synthesizer referencing extracted `file:line` citations and `lineage_limitation` notices; an external LLM API adapter is not wired to avoid non-deterministic runtime dependencies or API key requirements.

### Planned (Outside Current Scope)
- Connecting live CI/CD consumer contract test webhooks and Schema Registry rejection logs to collect >=50 independent multi-repo consumer failure labels required to lift the Phase 9 ML gate.
- Protobuf `.proto` schema parsing and diffing.

---

## 2. Real-Data vs Synthetic Data Separation & Label-Quality Audit

- **Real Dataset (`real_data/real_benchmark.json`):** `44` transitions (`BREAKING`: 14, `FULLY_COMPATIBLE`: 25, `CONDITIONAL`: 4, `UNKNOWN`: 1).
  - `confirmed_compatibility_failure`: **3** (CloudEvents `54774e6` verified against `cloudevents/sdk-python`; 2 AsyncAPI `2.6.0 -> 3.0.0` official examples failing v2 validation)
  - `confirmed_compatible_verified`: **7** (Official AsyncAPI examples passing v2 validation)
  - `potential_breaking_change`: **10** (Deterministic breaking schema diffs without runtime consumer telemetry)
  - `missing_consumer_evidence`: **23** (Non-breaking / baseline diffs in spec-only repos)
  - `unrelated_validation_failure`: **1** (Fixture failing `v1` baseline validation)
- **Measured Real-Data Verification (`n = 10` verified outcomes, `ml/real_eval.py`):**
  - Schema-Only Deterministic Check: Precision `0.6000`, Recall `1.0000`, F1 `0.7500`, Confusion `[[5, 2], [0, 3]]`
  - Compatibility-Rule Baseline: Precision `0.7500`, Recall `1.0000`, F1 `0.8571`, Confusion `[[6, 1], [0, 3]]`
  - Compatibility + Verified Lineage: Precision `0.7500`, Recall `1.0000`, F1 `0.8571`, Confusion `[[6, 1], [0, 3]]` (additionally isolates 23/44 transitions with confirmed code/TypeScript lineage from 21/44 schema-only `UNKNOWN` consumer transitions)
  - Supervised ML Risk Ranking: **GATED** (`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`)
- **Quarantined Synthetic Stress-Test (`ml/artifacts/metrics.json`, 4-fold `GroupKFold`, `n = 1200`):**
  - Deterministic-Rule Baseline: Precision `0.7619`, Recall `0.6055`, F1 `0.6748`, PR-AUC `0.7201`, Brier `0.2278`
  - Schema-Only Logistic Regression: PR-AUC `0.7620`, Brier `0.1976`
  - Schema-Only Random Forest: PR-AUC `0.7660`, Brier `0.2001`
  - Compatibility + Lineage Logistic Regression (Selected Simulator): Precision `0.7696`, Recall `0.8268`, F1 `0.7972`, PR-AUC `0.8484`, Brier `0.1653`
  - Compatibility + Lineage Random Forest: PR-AUC `0.8442`, Brier `0.1663`
  - Compatibility + Lineage HistGradientBoosting: PR-AUC `0.8420`, Brier `0.1732` (not justified over Logistic Regression)
  - *Limitation:* Synthetic labels depend on simulated logit priors and cannot be cited as real production failure accuracy.

---

## 3. Verified Test & Execution Results

- **Full Pytest Suite (`.\.venv\Scripts\python.exe -m pytest tests synthetic_repo/tests -v`):** **24 passed in 11.79s** (0 failed; 1 Starlette `httpx2` deprecation warning).
- **CloudEvents Real Python SDK Subset (`test_json.py` + `test_v1_event.py` executed inside bounded `VALIDATE`):** **59 passed in 0.10s**.
- **Frontend Production Build (`npm run build` in `frontend/`):** **Succeeded in 1.00s** (`tsc -b && vite build`, 36 modules bundled).
- **Browser End-to-End Verification (`http://127.0.0.1:8765`):** Verified 8-step walkthrough across `cloudevents-spec`, `box-openapi`, Synthetic Case 1 (`product_catalogue`), Synthetic Case 4 (`notifications_event`), `Real Eval & ML Gate` tab, and `Audit Trail` tab with zero console errors and zero HTTP >= 400 errors.

---

## 4. Remaining Limitations & Issues
1. **Verified Real Failure Sample Size (`n = 10`):** Public schema repositories rarely co-locate downstream production consumer execution suites alongside schema definitions, keeping ML risk scoring gated.
2. **Browser Post-Polish Re-Screenshot:** After the initial 8-step browser E2E pass, three minor UI fixes (resetting Evidence Drawer on case switch, CSS grid `min-width: 0` at 1280px, and resetting the Real OSS `<select>` on synthetic switch) were implemented, rebuilt via `vite build`, and verified by the 24-test suite; no second browser visual pass was launched afterward.
3. **OpenAPI Subset Scope:** OpenAPI validation resolves `components.schemas` (`allOf`, `$ref`, nested properties) rather than full HTTP path/header parameter diffing.
