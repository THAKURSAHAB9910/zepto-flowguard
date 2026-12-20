# Slide-by-Slide Evidence Audit

Every slide in [zepto-flowguard-ceo-deck.pptx](zepto-flowguard-ceo-deck.pptx) and [zepto-flowguard-ceo-deck.pdf](zepto-flowguard-ceo-deck.pdf) has been audited against actual repository code, test outputs, and verified external specs.

| Slide | Key Claims & Figures | Grounding Source / Tool Output | Status / Caveat |
| --- | --- | --- | --- |
| **1** | 3 formats, 6 verdicts, 44 real OSS transitions, 10-state machine, synthetic disclaimer | `backend/flowguard/parser.py`, `models.py`, `real_data/real_benchmark.json` | Verified; explicitly states no Zepto internal access. |
| **2** | `n=10` verified OSS outcomes: Schema-only P=0.60/F1=0.75 vs Compatibility-rule P=0.75/R=1.00/F1=0.8571; 25/44 missing consumer code | `real_data/real_eval_report.json` (`verified_comparisons`, `lineage_ablation_across_all_44_records`) | Verified exact numbers from `ml/real_eval.py`. |
| **3** | Case 3 `order_lifecycle`: `BREAKING`, 3 services + `fct_orders.sql`, 31 CONFIRMED edges, 99.3% CRITICAL prior, v1 null check fails | `synthetic_repo/contracts/order_lifecycle_v1.json` & `v2.json`, `collect.py` output | Clearly badged `SYNTHETIC DEMO`. |
| **4** | 10-state machine (`INSPECT..REPORT`, `APPROVE` gate) + 8-section icon-led navigation (`Overview`..`Reports`) | `backend/flowguard/state_machine.py`, `frontend/src/App.tsx` | Verified in live UI (`05-redesign-overview-validated.png`). |
| **5** | 4-layer architecture (`FastAPI`, `React+Vite`, `SQLite+JSONL`, deterministic `explainer.py`, Phase 9 gated ML) | `backend/api.py`, `backend/flowguard/*.py`, `ml/real_eval.py` | Verified against actual modules; zero fictional LLM calls claimed. |
| **6** | Live screenshot of redesigned light-purple UI on `cloudevents-spec` `54774e6` (`BREAKING`, 14 CONFIRMED, 1 UNKNOWN, 59 SDK tests passed) | `screenshots/05-redesign-overview-validated.png`, `collect.py`, browser verification | Real unedited screenshot captured on `127.0.0.1:8765`. |
| **7** | Real OSS (`n=44`, `n=10` verified, ML `EXPERIMENTAL_GATED`) vs Quarantined Synthetic (`n=1,200`, `GroupKFold`, LR PR-AUC 0.8484 / Brier 0.1653, HGB 0.8420) | `real_data/real_eval_report.json`, `ml/artifacts/metrics.json` | Strictly separated; synthetic priors explicitly quarantined. |
| **8** | 4 synthetic quick-commerce cases (`18.7% LOW` PASS, `87.9% CRIT` FAIL, `99.3% CRIT` FAIL, `48.4% MED` FAIL) + CloudEvents real check | `collect.py` live `TestClient` execution against `backend/api.py` | Verified all 5 runs end-to-end. |
| **9** | PlantoOS/Medhara + HP Z2 Mini G1a / ZGX Nano G1n / Z8 Fury G5 specs, VRAM/KV sizing math, and unintegrated gaps | Web search sources (`planto.ai`, `hp.com`, `storagereview.com`) + `backend/flowguard/explainer.py` | Explicitly marks integration & concurrency estimates as proposed/untested. |
| **10** | Path traversal block (`403`), secret redaction, external `$ref` block, 15s pytest allowlist, `APPROVE` gate; gaps (no OAuth, `n=10`, OpenAPI/Avro/explainer/LICENSE limits) | `backend/flowguard/evidence.py`, `validator.py`, `tests/test_api_and_state_machine.py` | All security controls verified by `pytest` (`24 passed`). |
| **11** | 12-week 3-phase shadow-to-gate pilot plan, target metrics (`>=50` labels, `<5%` parser fail), stop conditions | Product strategy design | Explicitly labeled `PROPOSED PILOT TARGETS · NOT MEASURED RESULTS`. |
| **12** | Shadow pilot recommendation, 24/24 test summary, 19-file doc audit (`0` broken links), pending `LICENSE` & remote push pause | `pytest` output, Markdown link audit output | Verified final repo state (`d:\educate.ai2`). |
