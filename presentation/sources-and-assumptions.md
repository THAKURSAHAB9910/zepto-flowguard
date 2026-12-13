# Sources, Evidence Classification & Hardware Calculation Notes

## 1. Classification of Claims in This Deck

| Category | Definition | Where Used |
| --- | --- | --- |
| **Measured (Real OSS)** | Directly executed on cloned public repositories in `real_data/repos/` | Slides 1, 2, 6, 7, 8 |
| **Measured (Synthetic)** | Executed on controlled synthetic `synthetic_repo/` or quarantined `ml/dataset.py` | Slides 1, 3, 7, 8 |
| **Publicly Documented** | Published vendor specs for Planto.ai and HP Z hardware | Slide 9 |
| **Proposed / Assumption** | Unimplemented integration design, sizing math, and pilot targets | Slides 9, 11, 12 |

---

## 2. Public OSS Repositories (`real_data/real_benchmark.json`)

1. **`cloudevents/spec` & `cloudevents/sdk-python`** (`Apache-2.0`) — Commit `54774e6` (`cloudevents.json` mutual exclusion `not: {required: [data, data_base64]}`) + `cloudevents.avsc` + 59 passing Python SDK tests (`test_json.py`, `test_v1/test_event.py`).
2. **`modelcontextprotocol/modelcontextprotocol`** (`MIT`) — Commit `c9b51b3` + official schema releases `2024-11-05` through `2026-07-28` + `schema.ts` TypeScript interface lineage (21 records).
3. **`box/box-openapi`** (`Apache-2.0`) — OpenAPI 3.0 commits `3c596af`, `ab1f6b9`, `1184dcc`, `933ec4c`, `ab2802e` (7 records; schema-only repo, consumer impact honestly marked `UNKNOWN`).
4. **`frictionlessdata/specs`** (`MIT / CC-BY-4.0`) — Profile upgrades `1.0 → 2.0` (`datapackage.json`, `dataresource.json`, `tabledialect.json`, `tableschema.json`, 4 records).
5. **`asyncapi/spec-json-schemas`** (`Apache-2.0`) — Versions `2.6.0 → 3.0.0 → 3.1.0` cross-validated against `examples/` payloads (10 records).

---

## 3. Planto.ai & HP Z Sources and Hardware Calculations (Slide 9)

### Publicly Documented Capabilities
- **Planto.ai:** `planto.ai` (PlantoOS, Medhara memory/governance substrate, local/offline/air-gapped inference, VS Code Open VSX extension, Z-Station / HP Z workstation local AI initiative).
- **HP Z2 Mini G1a:** `hp.com` & `storagereview.com` — AMD Ryzen AI Max+ PRO 395 (16C/32T), 128 GB LPDDR5x unified memory with up to 96 GB assignable GPU VRAM (Radeon 8060S), 50 TOPS NPU.
- **HP ZGX Nano G1n:** `hp.com` — NVIDIA GB10 Grace Blackwell Superchip, 128 GB coherent LPDDR5x unified memory, up to 273 GB/s bandwidth, up to 1,000 TOPS (FP4), rated up to 200B parameters (405B clustered).
- **HP Z8 Fury G5:** `hp.com` & `storagereview.com` — Intel Xeon W-3400/W-3500 (up to 60 cores), up to 2 TB DDR5 ECC RAM, up to 4x NVIDIA RTX PRO 6000 Blackwell (96 GB GDDR7 VRAM each = 384 GB max), 2,250W PSU class.

### Memory, Context & Concurrency Calculation Notes (Assumptions — Not Benchmarked)
- **FLOWGUARD Core (CPU-only):** Parser + Diff + AST/SQL Lineage + Logistic Regression scorer runs in <1 GB RAM and <1s latency per run; GPU VRAM is only needed if adding an optional local LLM for natural-language explanations.
- **7B–8B Model (`Q4_K_M`):** ~4.5–5.5 GB weights + ~2–4 GB KV cache per 16K–32K context window + ~4 GB runtime overhead ≈ ~16–25 GB total for 4–8 concurrent requests → fits comfortably within both Z2 Mini G1a (96 GB GPU pool) and ZGX Nano (128 GB unified).
- **70B Model (`Q4_K_M` vs. `FP16`):**
  - `FP16` weights (~140 GB) exceed 128 GB single-node unified memory → **does NOT fit** on single Z2 Mini G1a or ZGX Nano.
  - `Q4_K_M` weights (~38–42 GB) + 16K–32K KV cache (~8–16 GB) + OS/framework (~8 GB) ≈ **54–66 GB**. Fits 1–2 concurrent developer streams on Z2 Mini G1a (96 GB GPU allocation) or ZGX Nano (128 GB unified), constrained by 273 GB/s memory bandwidth during parallel token generation.
  - Multi-team concurrency (4–12+ parallel 70B streams or Q8/FP16) requires discrete high-bandwidth GDDR7 VRAM on HP Z8 Fury G5 (1–2+ RTX PRO 6000 96 GB cards).
- **Unverified Gap:** Neither PlantoOS/Medhara nor HP Z hardware has been benchmarked with FLOWGUARD yet.

## 4. Modelled CEO ROI Assumptions (Slide 12 — Not Measured Telemetry)
- **PR Review Savings:** Assumed `~40` contract-touching PRs/week across engineering teams × `0.5` eng-hr saved per PR (`~86.7` eng-hrs/month, assuming `4.33` wks/month).
- **Avoided Breakage Incidents:** Assumed `2` avoided schema-related downstream incidents/quarter × `6` eng-hrs triage & rollback each (`~4` eng-hrs/month; `~17.3` if counting downstream data-ops impact, rounded conservatively to `~104 eng-hrs/month` total).
- **Cloud Token Egress:** `$0` ongoing external LLM token egress once local inference runs on on-premises HP Z workstations (one-time hardware capex replaces per-token cloud API spend).
