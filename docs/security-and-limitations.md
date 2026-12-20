# Security and Limitations

## 1. Implemented Security Controls

- **Bounded Evidence Retrieval (`backend/flowguard/evidence.py`, `backend/api.py`):**
  - `resolve_safe_repo_path` resolves paths strictly inside `repo_root` and raises `ValueError` on path traversal (`../`).
  - `/api/evidence` further restricts reads to `synthetic_repo/`, `real_data/repos/`, and `real_data/snapshots/`, capped at `60` lines per request.
- **Secret Redaction (`redact_secrets`):** Strips `api_key`, `secret`, `token`, `password`, `authorization`, `sk-...`, `ghp_...`, and `AKIA...` patterns from retrieved evidence snippets, audit logs, and pytest output before persisting to SQLite/JSONL.
- **Bounded Execution & Input Validation:**
  - `parse_contract` blocks external HTTP `$ref` resolution (`ContractParseError`), bounds schema nesting depth (`MAX_RECURSION_DEPTH = 12`), and caps payload size (`5 MB`).
  - `FlowGuardOrchestrator` enforces `ALLOWED_TRANSITIONS` and `max_steps = 12`.
  - `run_bounded_validation` executes only explicitly allowlisted test modules (`ALLOWED_CONTRACT_TESTS` or `cloudevents-sdk-python` core JSON/v1 tests) with `timeout_seconds = 15`.
- **Governance Gate:** `VALIDATE` cannot execute without an explicit human `approve` transition; rejected runs terminate in `REJECTED` with `validation.executed = False`.

## 2. Known Limitations & Failure Modes

1. **Insufficient Verified Real Failure Labels (`n = 10`):** Public schema repositories rarely co-locate downstream consumer test suites or production incident logs; supervised ML prediction remains gated (`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`).
2. **OpenAPI Parameter Scope:** `parser.py` inspects `components.schemas` (`$ref`, `allOf`, nested properties) and does not diff HTTP path templates, headers, or query parameter schemas.
3. **Avro Scope:** Supports `.avsc` record schemas (`fields`, nested records, unions, defaults, aliases) without Confluent Schema Registry wire-format ID checks.
4. **No Authentication / Multi-Tenancy:** FastAPI API runs locally without OAuth/RBAC; reviewer identity in `/api/runs/{run_id}/approve` is self-asserted for local demonstration.
5. **Deterministic Grounded Explainer:** `explainer.py` synthesizes explanations deterministically from extracted evidence without calling an external LLM API.
6. **UI Post-Polish Visual Re-Check:** Three minor UI layout/state resets were applied after the initial 8-step browser E2E pass; the first two views and tabs were re-verified in screenshots (`01`–`04`) cleanly, though full multi-case approval of all 44 real cases in the browser was not exhaustively clicked through.
