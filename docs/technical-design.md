# Technical Design

## 1. Repository Layout

- `backend/api.py`: FastAPI REST API (`create_app`) and static SPA serving for `frontend/dist`.
- `backend/flowguard/`:
  - `models.py`: Pydantic v2 schemas (`PipelineRun`, `NormalizedContract`, `SchemaDiffResult`, `LineageGraph`, `CompatibilityReport`, `RiskPrediction`, `ValidationResult`, `AuditEvent`).
  - `parser.py`: Contract format detection and AST/schema normalization (`parse_contract`).
  - `diff.py`: Field-level structural diffing (`diff_contracts`).
  - `lineage.py`: Real OSS and synthetic static lineage discovery (`discover_lineage`, `discover_real_lineage`).
  - `compatibility.py`: Deterministic rule evaluator (`evaluate_compatibility`).
  - `scorer.py`: Pre-validation risk scorer (`RiskScorer`) loading `ml/artifacts/risk_model.joblib` with fallback.
  - `explainer.py`: Grounded explanation and migration recommendation synthesizer (`generate_grounded_explanation`).
  - `validator.py`: Bounded validation runner (`run_bounded_validation`, `validate_payload_against_contract`).
  - `audit.py`: SQLite (`data/flowguard.db`) and JSONL (`data/audit_trail.jsonl`) persistence (`AuditStore`).
  - `evidence.py`: Path-traversal-safe snippet reader (`read_evidence_snippet`) and credential redactor (`redact_secrets`).
  - `state_machine.py`: Bounded orchestrator (`FlowGuardOrchestrator`).
- `ml/`: `features.py`, `dataset.py`, `train_and_eval.py`, `real_eval.py`, and `artifacts/`.
- `real_data/`: `build_real_benchmark.py`, `real_benchmark.json`, `real_eval_report.json`, `snapshots/`, and cloned `repos/` (gitignored).
- `synthetic_repo/`: 7 quick-commerce domain contracts, Python services, SQL models, and pytest tests.
- `frontend/`: React 19 + TypeScript + Vite SPA.

## 2. Bounded Agent State Machine

Transitions in `backend/flowguard/state_machine.py` are governed by `ALLOWED_TRANSITIONS` and `max_steps = 12`:
1. `start_run(...)` initializes `INSPECT`, then executes `PARSE → DIFF → TRACE → CLASSIFY → SCORE → EXPLAIN → APPROVE` and pauses.
2. `submit_approval(...)` requires `current_state == WorkflowState.APPROVE`:
   - If `approved=False`: transitions to `REJECTED` and renders the rejection Markdown report without executing validation.
   - If `approved=True`: executes `run_bounded_validation(...)`, transitions `APPROVE → VALIDATE → REPORT`, and persists the final Markdown report.
3. Duplicate approvals on non-`APPROVE` runs return HTTP `409 Conflict`.

## 3. REST API Reference (`backend/api.py`)

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/health` | `GET` | Service health and real/synthetic separation notice |
| `/api/real-cases` | `GET` | Lists all 44 real OSS benchmark transitions |
| `/api/demo-cases` | `GET` | Lists 4 quarantined synthetic demo cases with v1/v2 text |
| `/api/contracts` | `GET` | Lists synthetic contract files in `synthetic_repo/contracts/` |
| `/api/ml/real-evaluation` | `GET` | Returns `real_data/real_eval_report.json` (Phase 9 gate report) |
| `/api/ml/metrics` | `GET` | Returns quarantined synthetic `ml/artifacts/metrics.json` |
| `/api/evidence` | `GET` | Reads bounded snippets (`synthetic_repo/`, `real_data/repos/`, `real_data/snapshots/`) |
| `/api/runs` | `POST` | Starts pipeline run from `real_case_id`, `case_id`, or custom `v1_text`/`v2_text` |
| `/api/runs` | `GET` | Lists recent `PipelineRun` records |
| `/api/runs/{run_id}` | `GET` | Fetches full `PipelineRun` state |
| `/api/runs/{run_id}/approve` | `POST` | Submits human `approve` or `reject` decision and runs validation if approved |
| `/api/runs/{run_id}/report` | `GET` | Returns approval, validation, and Markdown report |
| `/api/audit` | `GET` | Lists immutable `AuditEvent` records (optional `run_id` filter) |

### Example API Request (`POST /api/runs`)

```json
{
  "real_case_id": "real-cloudevents-json-54774e6"
}
```
