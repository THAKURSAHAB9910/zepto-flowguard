# ZEPTO FLOWGUARD — Architecture Overview

> **Scope & Provenance Notice:** ZEPTO FLOWGUARD separates **Real Public OSS Repository Benchmarks** (`real_data/`) from **Quarantined Synthetic Quick-Commerce Demos** (`synthetic_repo/`). It has zero access to Zepto internal contracts, production traffic, or incidents.

## 1. Bounded State Machine & Pipeline Flow

```mermaid
flowchart LR
    INSPECT --> PARSE --> DIFF --> TRACE --> CLASSIFY --> SCORE --> EXPLAIN --> APPROVE
    APPROVE -->|Approved| VALIDATE --> REPORT
    APPROVE -->|Rejected| REJECTED
    PARSE -.->|Parse Error| FAILED
```

- **State Machine (`backend/flowguard/state_machine.py`):** Enforces explicit `ALLOWED_TRANSITIONS` and a bounded step limit (`max_steps = 12`). Every transition records an immutable `AuditEvent` to both SQLite (`data/flowguard.db`) and JSONL (`data/audit_trail.jsonl`) with secret redaction (`backend/flowguard/evidence.py`).
- **Contract Ingestion (`backend/flowguard/parser.py`):** Parses JSON Schema (`$defs`, `definitions`, bundled URI `$ref`s, nested objects, arrays, union nullability, defaults, enums, numeric/string constraints, root `not`/`allOf`/`oneOf`/`anyOf`), OpenAPI 3.x (`components.schemas`), and Avro `.avsc` (`record`, `fields`, unions, defaults, aliases). Blocks external `$ref`s and sizes > 5 MB.
- **Schema Diff (`backend/flowguard/diff.py`):** Computes additions, removals, type changes, required/nullability flips, default/enum/constraint changes, `additionalProperties`, root constraint changes, and explicit rename mappings (`rename_map`).
- **Verified Lineage Discovery (`backend/flowguard/lineage.py`):**
  - `repo_scope="real"`: Inspects actual files in `real_data/repos/` (`cloudevents-sdk-python`, `mcp-spec/schema/*/schema.ts`, `asyncapi-schemas/test/`). Never invents cross-service links from shared field names alone; flags `UNKNOWN` consumer boundaries explicitly when a repository contains schemas without application consumers (`box-openapi`, `frictionless-specs`).
  - `repo_scope="synthetic"`: Scans `synthetic_repo/services/*.py` (Python AST), `synthetic_repo/sql/*.sql`, and `synthetic_repo/tests/*.py`, producing `Contract -> Field -> Producer/Consumer -> Transformation -> DownstreamTable -> Test` with `CONFIRMED | INFERRED | UNKNOWN` provenance and exact `file:line` snippets.
- **Deterministic Compatibility Engine (`backend/flowguard/compatibility.py`):** Authoritative rule engine classifying each field and overall contract into `FULLY_COMPATIBLE`, `BACKWARD_COMPATIBLE`, `FORWARD_COMPATIBLE`, `CONDITIONAL`, `BREAKING`, or `UNKNOWN`. Never overridden by ML or explanation layers.
- **ML Risk & Phase 9 Decision Gate (`ml/real_eval.py`, `ml/train_and_eval.py`, `backend/flowguard/scorer.py`):** Evaluates verified real-world outcomes separately from quarantined synthetic stress-tests. Enforces the Phase 9 gate (`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`) when verified real-world consumer failure labels are insufficient (`n=10 < 50`).
- **Bounded Validation (`backend/flowguard/validator.py`):** Executes schema payload validation and allowlisted `pytest` runs (`cloudevents-sdk-python` tests for real CloudEvents, `synthetic_repo/tests/` with `-k` filter for synthetic cases) inside a bounded 15s subprocess timeout.

See [Technical Design](technical-design.md) and [Setup and Deployment](setup-and-deployment.md) for API contracts and runtime setup.
