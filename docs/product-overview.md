# Product Overview

ZEPTO FLOWGUARD is a contract compatibility and downstream impact platform engineered around three principles:

1. **Deterministic compatibility rules are authoritative.** Schema parsing, field diffing, and compatibility verdicts never depend on probabilistic models or LLM text generation.
2. **Lineage is evidence-grounded, never invented.** Every dependency between a contract field and a consumer, SQL transformation, downstream table, or test carries explicit provenance (`CONFIRMED`, `INFERRED`, or `UNKNOWN`) and file/line citations.
3. **Real-world evidence is separated from synthetic simulations.** Public open-source repository transitions (`real_data/`) and synthetic quick-commerce scenarios (`synthetic_repo/`) are stored, evaluated, and displayed separately.

## Implemented vs. Partial vs. Planned Capabilities

| Capability | Status | Implementation Notes |
| --- | --- | --- |
| JSON Schema (`$defs`, `definitions`, URI `$ref`) parsing | **Implemented and tested** | `backend/flowguard/parser.py` |
| OpenAPI 3.x (`components.schemas`) parsing | **Implemented and tested** | `backend/flowguard/parser.py` |
| Avro `.avsc` record parsing | **Implemented and tested** | Parsed on `cloudevents.avsc`; no runtime Avro consumer tests |
| Field diff + explicit `rename_map` | **Implemented and tested** | `backend/flowguard/diff.py` |
| Deterministic 6-class compatibility engine | **Implemented and tested** | `backend/flowguard/compatibility.py` |
| Real OSS repo lineage (`cloudevents`, `mcp-spec`, `asyncapi`) | **Implemented and tested** | `discover_real_lineage` in `backend/flowguard/lineage.py` |
| Synthetic repo AST + SQL + pytest lineage | **Implemented and tested** | `discover_lineage` in `backend/flowguard/lineage.py` |
| Bounded 10-state agent & SQLite/JSONL audit | **Implemented and tested** | `FlowGuardOrchestrator`, `AuditStore` |
| Human approval gate & bounded validation | **Implemented and tested** | `submit_approval`, `run_bounded_validation` |
| Grounded explanation, migration patches & LLM copilot | **Implemented and tested** | `generate_grounded_explanation` (`Ollama` / `OpenAI` + deterministic fallback) |
| Real-data ML evaluation & Phase 9 gate | **Implemented and gated** | `ml/real_eval.py` (`EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS`) |
| Quarantined synthetic ML stress-test | **Implemented (non-production)** | `ml/train_and_eval.py` (`SYNTHETIC_STRESS_TEST_ONLY`) |
| External CI webhook / Schema Registry ingestion | **Planned** | Required to lift Phase 9 ML gate (`n >= 50` real labels) |
