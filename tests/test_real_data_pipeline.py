"""Integration tests for Real-Data-First pipeline, verified lineage, and Phase 9 Decision Gate."""
from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.api import create_app
from ml.real_eval import evaluate_real_benchmark

ROOT = Path(__file__).resolve().parents[1]


def test_real_cases_and_real_evaluation_endpoints(tmp_path: Path) -> None:
    app = create_app(repo_root=ROOT, data_dir=tmp_path)
    client = TestClient(app)

    r_real = client.get("/api/real-cases")
    assert r_real.status_code == 200
    body = r_real.json()
    assert body["total_records"] >= 40
    assert "Zero synthetic records" in body["provenance_policy"]

    r_eval = client.get("/api/ml/real-evaluation")
    assert r_eval.status_code == 200
    ev = r_eval.json()
    assert ev["phase_9_decision_gate"]["status"] == "EXPERIMENTAL_GATED_INSUFFICIENT_REAL_LABELS"
    assert ev["verified_comparisons"]["ml_risk_ranking"]["pr_auc"] is None


def test_real_cloudevents_pipeline_with_sdk_validation(tmp_path: Path) -> None:
    app = create_app(repo_root=ROOT, data_dir=tmp_path)
    client = TestClient(app)

    r = client.post("/api/runs", json={"real_case_id": "real-cloudevents-json-54774e6"})
    assert r.status_code == 200
    run = r.json()
    assert run["data_origin"] == "REAL_OSS"
    assert run["provenance_meta"]["repo_key"] == "cloudevents-spec"
    assert run["compatibility_report"]["overall_classification"] == "BREAKING"
    assert run["risk_prediction"]["gated"] is True
    assert run["risk_prediction"]["risk_band"] == "GATED"
    assert run["risk_prediction"]["failure_probability"] == 0.0
    assert "cloudevents_json_format" in run["lineage_graph"]["affected_consumers"]

    # Approve and run real bounded validation (dual payload check + real cloudevents-sdk-python pytest)
    r_app = client.post(
        f"/api/runs/{run['run_id']}/approve",
        json={"approved": True, "reviewer": "oss-auditor", "rationale": "Verify real CloudEvents tightening", "acknowledged_risks": True},
    )
    assert r_app.status_code == 200
    fin = r_app.json()
    assert fin["current_state"] == "REPORT"
    assert fin["validation"]["executed"] is True
    # Dual payload check intentionally fails under v2 (confirming v2 rejects dual data+data_base64), while SDK pytest runs
    check_names = [c["name"] for c in fin["validation"]["checks"]]
    assert "real_pytest:cloudevents-sdk-python (test_json + test_v1_event)" in check_names


def test_real_box_openapi_honestly_reports_unknown_lineage(tmp_path: Path) -> None:
    app = create_app(repo_root=ROOT, data_dir=tmp_path)
    client = TestClient(app)

    r = client.post("/api/runs", json={"real_case_id": "real-box-ab1f6b9-legalholdpolicyassignment"})
    assert r.status_code == 200
    run = r.json()
    assert run["data_origin"] == "REAL_OSS"
    assert run["format"] == "openapi"
    assert run["lineage_graph"]["affected_consumers"] == []
    assert "UNKNOWN" in run["lineage_graph"]["lineage_limitation"]


def test_real_eval_computes_clean_verified_comparisons() -> None:
    report = evaluate_real_benchmark(save_report=False)
    assert report["verified_subset_summary"]["verified_sample_count"] == 10
    assert report["verified_comparisons"]["compatibility_rule_baseline"]["precision"] >= 0.75
    assert report["verified_comparisons"]["compatibility_rule_baseline"]["recall"] == 1.0
