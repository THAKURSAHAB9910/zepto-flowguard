# ZEPTO FLOWGUARD — Executive Speaker Notes

## Slide 1 — Title & Executive Framing
- FLOWGUARD solves a quiet reliability gap: schema changes that validate syntactically on a producer branch still break downstream services and SQL models.
- Everything shown from quick-commerce is synthetic (`synthetic_repo/`); real-world validation comes strictly from 44 public OSS schema transitions. We make zero claims about Zepto internal systems or adoption.

## Slide 2 — Why Data-Contract Failures Create Downstream Risk
- Contract changes fail in two opposite ways: over-blocking safe additive edits or missing breaking shifts hidden behind `SELECT *` and dynamic dictionary lookups.
- On 10 independently verified OSS outcomes (`cloudevents-spec` and `asyncapi-schemas`), FLOWGUARD's deterministic compatibility rules cut false positives in half compared to naive schema-diff checks (`Precision 0.60 → 0.75`, `Recall 1.00`, `F1 0.8571`).

## Slide 3 — Quick-Commerce Scenario (Synthetic `order_lifecycle`)
- In this synthetic 10-minute delivery simulation, tightening `dark_store_id` and `substitution_policy` from optional/nullable to required non-null impacts 3 Python services and `fct_orders.sql` (`31 CONFIRMED` lineage edges).
- Deterministic classification flags `BREAKING` (`RULE_OPTIONAL_TO_REQUIRED`) before rollout, and bounded validation confirms v1 null payloads fail v2.

## Slide 4 — Bounded 10-State Workflow & Compact Navigation
- Unlike open-ended agents, FLOWGUARD enforces a strict 10-step state machine (`INSPECT → PARSE → DIFF → TRACE → CLASSIFY → SCORE → EXPLAIN → APPROVE → VALIDATE → REPORT`) and pauses at step 8 for human sign-off.
- The redesigned UI organizes engineering workflows across 8 workspace views (`Overview`, `Contracts`, `Schemas`, `Lineage`, `Compatibility`, `Risk`, `Experiments`, `Reports`).

## Slide 5 — System Architecture
- Deterministic parsing (`JSON Schema`, `OpenAPI 3.x`, `Avro .avsc`), diffing, lineage discovery, and compatibility classification form the authoritative core.
- Explanations are strictly grounded in extracted `file:line` snippets without calling an external LLM today, and ML risk scoring is subject to our Phase 9 data gate.

## Slide 6 — Live Demonstration (`cloudevents-spec` Commit `54774e6`)
- Real live screenshot of the redesigned workspace running commit `54774e6` (`not: {required: [data, data_base64]}`).
- Lineage links `cloudevents` to `cloudevents/sdk-python` (`14 CONFIRMED` edges, `59` real SDK pytests passing) while honestly flagging `1 UNKNOWN` edge for external brokers outside the repo.

## Slide 7 — Data Science Experiment & Phase 9 Gate
- Real-world evaluation (`n = 44` transitions, `n = 10` verified executable outcomes across 2 repos) is strictly quarantined from our `1,200`-sample synthetic `GroupKFold` simulation.
- Because `n = 10 < 50`, Phase 9 triggers `EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS` — we refuse to train or claim production ML accuracy until real CI failure telemetry accumulates.

## Slide 8 — Quick-Commerce & Real-World Use Cases
- Across 4 synthetic quick-commerce scenarios (`product_catalogue`, `pricing_quote`, `order_lifecycle`, `notifications_event`) and CloudEvents, FLOWGUARD passes safe additive changes, catches breaking type/nullability shifts, and explicitly surfaces `UNKNOWN` lineage on dynamic/wildcard queries.

## Slide 9 — Proposed Planto.ai + HP Z On-Premises Deployment
- Separates documented PlantoOS/Medhara and HP Z specs from proposed engineering work: wiring a local LLM endpoint into `explainer.py`, adding OIDC/RBAC, and moving audit storage to PostgreSQL.
- Shows exact VRAM/RAM feasibility: 7B–8B Q4 fits on Z2 Mini G1a / ZGX Nano at 4–8 streams; 70B Q4 fits 1–2 streams (FP16 does not fit 128 GB); high-concurrency 70B requires HP Z8 Fury G5. No on-prem deployment has been tested yet.

## Slide 10 — Security, Governance & Honest Gaps
- Path-safe evidence reads (`/api/evidence` bounded to allowlisted directories), secret redaction, external `$ref` blocking, 15s allowlisted `pytest` execution, and SQLite/JSONL audit logs are implemented and tested.
- Open gaps are disclosed transparently: no OAuth/RBAC yet, `n=10` real labels, OpenAPI `components.schemas`-only diffing, no Avro registry wire-ID checks, deterministic template explainer, and pending `LICENSE`.

## Slide 11 — Proposed 12-Week Pilot Plan
- Proposes a low-risk shadow-mode rollout first (Weeks 1–3), followed by CI consumer telemetry collection toward `>= 50` independent outcomes (Weeks 4–7), and only then re-evaluating the ML gate and optional HP Z PoC (Weeks 8–12), with explicit stop rules.

## Slide 12 — Executive Recommendation & Next Steps
- Recommendation: Approve the 3-week read-only CI shadow pilot on 3–5 internal contract repositories while keeping ML gated until real failure labels meet the Phase 9 threshold.
- Modelled ROI assumptions (not measured telemetry): at ~40 contract-touching PRs/week (~30 min saved per review) plus ~2 avoided breaking incidents/quarter (~6 eng-hrs each), shadow + gate checks save ~104 engineering hours/month with zero external cloud LLM token egress on HP Z hardware. Live workspace verified at https://zepto-flowguard.vercel.app and https://github.com/THAKURSAHAB9910/zepto-flowguard.
