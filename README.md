# ZEPTO FLOWGUARD

**Understand the contract. Prevent the break. Ship with confidence.**

> **Live Deployment (Vercel):** [https://zepto-flowguard.vercel.app](https://zepto-flowguard.vercel.app)  
> **GitHub Repository:** [https://github.com/THAKURSAHAB9910/zepto-flowguard](https://github.com/THAKURSAHAB9910/zepto-flowguard)

ZEPTO FLOWGUARD is an evidence-grounded data-contract compatibility and downstream impact intelligence platform. It parses schema changes across **JSON Schema**, **OpenAPI 3.x**, and **Avro (`.avsc`)**, discovers verified producer–consumer lineage from actual source files, applies deterministic compatibility rules, tracks uncertainty when lineage is incomplete, and gates validation execution behind human approval and an append-only audit trail.

> **Provenance & Independence Notice:** ZEPTO FLOWGUARD evaluates **44 real historical schema transitions** extracted from 5 public open-source repositories (`cloudevents/spec`, `modelcontextprotocol/modelcontextprotocol`, `box/box-openapi`, `frictionlessdata/specs`, `asyncapi/spec-json-schemas`) separately from its **quarantined synthetic quick-commerce repository** (`synthetic_repo/`). It has zero access to Zepto internal schemas, services, or production incidents.

---

## Why FLOWGUARD Exists

Schema changes frequently pass local syntax checks while breaking downstream Python services, SQL models, or consumer expectations. Naive schema diffs create two opposite failures:
1. **False alarms** when an additive or conditional change does not break existing readers.
2. **Silent blind spots** when dynamic lookups (`dict.get(var)`), SQL `SELECT *`, or schema-only repositories hide downstream impact.

FLOWGUARD separates **deterministic compatibility classification** (authoritative) from **verified lineage discovery** (`CONFIRMED | INFERRED | UNKNOWN`) and **pre-validation ML risk ranking** (explicitly gated when verified real-world consumer failure labels are insufficient).

---

## Core Workflow & Bounded State Machine

```mermaid
flowchart LR
    INSPECT --> PARSE --> DIFF --> TRACE --> CLASSIFY --> SCORE --> EXPLAIN --> APPROVE
    APPROVE -->|Approved| VALIDATE --> REPORT
    APPROVE -->|Rejected| REJECTED
    PARSE -.->|Invalid / Unsupported| FAILED
```

1. **Contract Ingestion (`backend/flowguard/parser.py`):** Normalizes JSON Schema (`$defs`, `definitions`, bundled URI `$ref`s), OpenAPI 3.x (`components.schemas`), and Avro `.avsc` records (`record`, unions, defaults, aliases).
2. **Field-Level Diff (`backend/flowguard/diff.py`):** Tracks additions, removals, type changes, required/nullability flips, defaults, enums, constraints, `additionalProperties`, root `not`/`allOf`/`oneOf`/`anyOf` rules, and explicit rename mappings (`rename_map`).
3. **Verified Lineage (`backend/flowguard/lineage.py`):** Connects `Contract → Field → Producer/Consumer → Transformation → DownstreamTable → Test` with `CONFIRMED`, `INFERRED`, or `UNKNOWN` provenance and exact `file:line` snippets.
4. **Deterministic Compatibility (`backend/flowguard/compatibility.py`):** Classifies each field and overall contract into `FULLY_COMPATIBLE`, `BACKWARD_COMPATIBLE`, `FORWARD_COMPATIBLE`, `CONDITIONAL`, `BREAKING`, or `UNKNOWN`.
5. **Human Approval & Bounded Validation (`backend/flowguard/state_machine.py`, `validator.py`):** Pauses at `APPROVE`, executes bounded payload + allowlisted `pytest` validation only after approval, and logs every transition to SQLite + JSONL (`backend/flowguard/audit.py`).

---

## Workspace Screenshots

### Real OSS Repository Analysis (`cloudevents/spec` commit `54774e6` + `cloudevents/sdk-python`)
![Real OSS CloudEvents Workspace](screenshots/01-real-cloudevents-workspace.png)

### Incomplete / Ambiguous Lineage (`UNKNOWN` Verdict & Provenance Boundaries)
![Synthetic Ambiguous Lineage Workspace](screenshots/02-synthetic-ambiguous-lineage.png)

### Real-Data Evaluation & Phase 9 ML Decision Gate
![Real Evaluation and Phase 9 ML Gate](screenshots/03-real-eval-ml-gate.png)

### Immutable SQLite + JSONL Audit Trail
![Audit Trail View](screenshots/04-audit-trail.png)

---

## Real-Data Benchmark & ML Decision Gate

Evaluated strictly on **44 real public OSS schema transitions** (`real_data/real_benchmark.json`), with **10** independently verified executable outcomes (`3` confirmed compatibility failures, `7` confirmed compatible) across 2 repositories (`cloudevents-spec`, `asyncapi-schemas`) and **34** schema-only or unverified transitions:

| Method (`n = 10` verified real outcomes) | Precision | Recall | F1 | Confusion Matrix (`[[TN, FP], [FN, TP]]`) |
| --- | ---: | ---: | ---: | --- |
| Schema-Only Deterministic Check | 0.6000 | 1.0000 | 0.7500 | `[[5, 2], [0, 3]]` |
| Compatibility-Rule Baseline | 0.7500 | 1.0000 | 0.8571 | `[[6, 1], [0, 3]]` |
| Compatibility + Verified Lineage | 0.7500 | 1.0000 | 0.8571 | `[[6, 1], [0, 3]]` |
| Supervised ML Risk Ranking | — | — | — | **GATED (`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`)** |

- **Phase 9 Decision Gate:** Because only `10` verified real consumer outcomes exist across `2` repositories (below the `50`-sample / `4`-repo gate), supervised ML failure prediction is marked **experimental and gated** on real contracts. Deterministic compatibility rules remain the authoritative core.
- **Quarantined Synthetic Stress-Test (`ml/artifacts/metrics.json`):** A separate `1,200`-sample synthetic simulation (`GroupKFold` by contract family) is retained solely for pipeline ablation testing (`Compatibility + Lineage Logistic Regression`: PR-AUC `0.8484`, Brier `0.1653` vs. `0.7201` / `0.2278` for the deterministic-rule baseline) and is never mixed with real-world benchmarks.

---

## Quick Start

Use the hosted Vercel deployment at [https://zepto-flowguard.vercel.app](https://zepto-flowguard.vercel.app), or run locally:

```powershell
# 1. Create virtual environment & install dependencies (add requirements-ml.txt for offline ML training)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt

# 2. Build frontend UI
Set-Location frontend
npm install
npm run build
Set-Location ..

# 3. Run full test suite (unit, ML, API, real-data, synthetic consumer tests)
.\.venv\Scripts\python.exe -m pytest tests synthetic_repo/tests -v

# 4. Launch server (API + UI)
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` in your browser.

---

## Documentation Index

- [Product Overview](docs/product-overview.md) & [Problem and Use Cases](docs/problem-and-use-cases.md)
- [Architecture](docs/architecture.md) & [Technical Design](docs/technical-design.md)
- [Schema Compatibility Rules](docs/schema-compatibility.md) & [Data Lineage & Provenance](docs/data-lineage.md)
- [Data & ML Methodology](docs/data-and-ml-methodology.md) & [Experiments and Results](docs/experiments-and-results.md)
- [Security and Limitations](docs/security-and-limitations.md) & [Setup and Deployment](docs/setup-and-deployment.md)
- [Architecture Decision Records](docs/decisions/0001-deterministic-compatibility-authority.md)
- [Research Design](research/experiment-design.md), [Reproducibility](research/reproducibility.md), & [Benchmarks](benchmarks/README.md)

## Known Limitations

- Verified real-world consumer failure labels remain small (`n = 10`) because public specification repositories rarely include production downstream runtime telemetry; real-contract ML prediction returns `GATED` under Phase 9.
- Explanation and consumer migration patch synthesis (`backend/flowguard/explainer.py`) supports optional local `Ollama` (`FLOWGUARD_LLM_PROVIDER=ollama`) or `OpenAI`-compatible endpoints, falling back to deterministic evidence-cited templates when unconfigured.
- OpenAPI analysis inspects `components.schemas` (plus inline `paths` request/response JSON schemas when `components.schemas` is absent) rather than full HTTP header/query parameter matrices.
- Avro support covers `.avsc` record schemas (`fields`, nested records, unions, defaults, aliases) without Schema Registry wire-ID governance.
- Hosted Vercel preview uses ephemeral `/tmp` storage; `fallback_payload` re-hydrates approval requests statelessly across serverless cold starts, while long-term audit history requires an external database (e.g. PostgreSQL). Set `FLOWGUARD_APPROVAL_TOKEN` to require `X-FlowGuard-Approval-Token` on `/approve`.
- Released under the [MIT License](LICENSE).
