"""Execution-grounded contract evaluation across synthetic quick-commerce contracts.

Unlike ml/dataset.py (which runs a quarantined 1,200-sample logit ablation), this
module evaluates deterministic compatibility rules against concrete executed
payload validations and synthetic consumer behavior without any scripted ML labels.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.flowguard.compatibility import evaluate_compatibility
from backend.flowguard.diff import diff_contracts
from backend.flowguard.lineage import discover_lineage
from backend.flowguard.parser import parse_contract
from backend.flowguard.validator import run_bounded_validation

EXEC_REPORT_PATH = REPO_ROOT / "ml" / "artifacts" / "execution_benchmark_report.json"


def evaluate_execution_grounded(save_report: bool = True) -> Dict[str, Any]:
    demo_path = REPO_ROOT / "synthetic_repo" / "contracts" / "demo_cases.json"
    cases: List[Dict[str, Any]] = json.loads(demo_path.read_text(encoding="utf-8")).get("demo_cases", [])

    rows: List[Dict[str, Any]] = []
    tp = fp = fn = tn = 0
    for c in cases:
        v1 = parse_contract((REPO_ROOT / c["v1_path"]).read_text(encoding="utf-8"), c["contract_name"], c["format"], c.get("schema_name"))
        v2 = parse_contract((REPO_ROOT / c["v2_path"]).read_text(encoding="utf-8"), c["contract_name"], c["format"], c.get("schema_name"))
        diff = diff_contracts(v1, v2, c.get("rename_map"))
        lin = discover_lineage(REPO_ROOT, v2, diff, repo_scope="synthetic")
        comp = evaluate_compatibility(v1, v2, diff, lin)

        val = run_bounded_validation(
            REPO_ROOT,
            c["contract_name"],
            v1,
            v2,
            case_id=c["id"],
            data_origin="SYNTHETIC",
        )
        actual_break = not bool(val.overall_passed)
        predicted_break = comp.overall_classification.value in ("BREAKING", "UNKNOWN")

        if actual_break and predicted_break:
            tp += 1
        elif not actual_break and predicted_break:
            fp += 1
        elif actual_break and not predicted_break:
            fn += 1
        else:
            tn += 1

        rows.append({
            "case_id": c["id"],
            "contract": c["contract_name"],
            "predicted_verdict": comp.overall_classification.value,
            "actual_validation_passed": val.overall_passed,
            "checks": [{"name": chk.name, "passed": chk.passed} for chk in val.checks],
            "confirmed_edges": lin.confirmed_edge_count,
            "unknown_edges": lin.unknown_edge_count,
        })

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    report: Dict[str, Any] = {
        "policy": "EXECUTION_GROUNDED_NO_LOGIT_FORMULA",
        "cases_evaluated": len(rows),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "cases": rows,
    }
    if save_report:
        EXEC_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate_execution_grounded(save_report=True), indent=2))
