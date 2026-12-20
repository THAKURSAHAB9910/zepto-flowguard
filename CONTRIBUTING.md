# Contributing to ZEPTO FLOWGUARD

Thank you for helping improve ZEPTO FLOWGUARD. Follow these engineering rules so compatibility decisions, lineage provenance, and ML evaluations remain verifiable and leakage-free.

## 1. Local Development Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location frontend; npm install; npm run build; Set-Location ..
.\.venv\Scripts\python.exe -m pytest tests synthetic_repo/tests -v
```

## 2. Core Invariants

1. **Deterministic Rules Are Authoritative:** Never allow ML scores or explanation text to override [evaluate_compatibility](backend/flowguard/compatibility.py).
2. **Never Fabricate Lineage:** Two files sharing a field name do not imply a dependency. Every edge in [lineage.py](backend/flowguard/lineage.py) must retain `CONFIRMED`, `INFERRED`, or `UNKNOWN` provenance and actual `file:line` evidence snippets when confirmed.
3. **Quarantine Real vs. Synthetic Data:**
   - Real public repository benchmarks live strictly under `real_data/`.
   - Synthetic quick-commerce simulations live strictly under `synthetic_repo/` and `ml/dataset.py`.
   - Never merge synthetic and real evaluation records into one benchmark table.
4. **Zero Post-Validation Feature Leakage:** Any feature added to [ml/features.py](ml/features.py) must be computable strictly before validation execution.
5. **Bounded Execution & Security:** Keep file evidence reads restricted to allowlisted repo paths via [evidence.py](backend/flowguard/evidence.py), redact secret patterns, and bound external subprocess calls with timeouts.

## 3. Pull Request Checklist

- [ ] Unit, API, and real-data tests pass (`pytest tests synthetic_repo/tests -v`)
- [ ] Frontend compiles cleanly (`cd frontend && npm run build`)
- [ ] Real vs. synthetic labels are preserved and documented
- [ ] New architectural choices include an ADR under `docs/decisions/`
- [ ] Documentation reflects verified code behavior and measured numbers only
