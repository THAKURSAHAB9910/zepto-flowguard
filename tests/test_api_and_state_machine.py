"""API and state-machine integration tests for ZEPTO FLOWGUARD."""
from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.api import create_app


def test_api_health_demo_cases_and_ml_metrics(tmp_path: Path) -> None:
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert "synthetic" in r_health.json()["synthetic_disclaimer"].lower()

    r_cases = client.get("/api/demo-cases")
    assert r_cases.status_code == 200
    assert len(r_cases.json()["demo_cases"]) == 4

    r_ml = client.get("/api/ml/metrics")
    assert r_ml.status_code == 200
    assert "models" in r_ml.json()


def test_evidence_endpoint_blocks_traversal(tmp_path: Path) -> None:
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    r_bad = client.get("/api/evidence", params={"path": "backend/api.py", "line_start": 1})
    assert r_bad.status_code == 403

    r_good = client.get("/api/evidence", params={"path": "synthetic_repo/services/pricing_service.py", "line_start": 19, "line_end": 26})
    assert r_good.status_code == 200
    assert "unit_price_paise" in r_good.json()["snippet"]


def test_full_pipeline_approve_validate_and_reject_paths(tmp_path: Path) -> None:
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    # Case 1: Approve -> Validate passes -> Report
    r1 = client.post("/api/runs", json={"case_id": "case-1-optional-addition"})
    assert r1.status_code == 200
    run1 = r1.json()
    assert run1["current_state"] == "APPROVE"
    assert run1["compatibility_report"]["overall_classification"] == "BACKWARD_COMPATIBLE"

    r1_app = client.post(
        f"/api/runs/{run1['run_id']}/approve",
        json={"approved": True, "reviewer": "qa-eng", "rationale": "Safe additive field", "acknowledged_risks": True},
    )
    assert r1_app.status_code == 200
    fin1 = r1_app.json()
    assert fin1["current_state"] == "REPORT"
    assert fin1["validation"]["executed"] is True
    assert fin1["validation"]["overall_passed"] is True

    # Double approval should conflict (409)
    r1_dup = client.post(
        f"/api/runs/{run1['run_id']}/approve",
        json={"approved": True, "reviewer": "qa-eng", "rationale": "Duplicate"},
    )
    assert r1_dup.status_code == 409

    # Case 2: Approve -> Bounded validation catches breaking failure
    r2 = client.post("/api/runs", json={"case_id": "case-2-breaking-type-change"})
    assert r2.status_code == 200
    run2 = r2.json()
    r2_app = client.post(
        f"/api/runs/{run2['run_id']}/approve",
        json={"approved": True, "reviewer": "qa-eng", "rationale": "Verify break", "acknowledged_risks": True},
    )
    assert r2_app.status_code == 200
    assert r2_app.json()["validation"]["overall_passed"] is False

    # Case 3: Reject path -> REJECTED state, validation NOT executed
    r3 = client.post("/api/runs", json={"case_id": "case-3-required-nullability"})
    assert r3.status_code == 200
    run3 = r3.json()
    r3_rej = client.post(
        f"/api/runs/{run3['run_id']}/approve",
        json={"approved": False, "reviewer": "qa-eng", "rationale": "Multi-consumer break"},
    )
    assert r3_rej.status_code == 200
    fin3 = r3_rej.json()
    assert fin3["current_state"] == "REJECTED"
    assert fin3["validation"]["executed"] is False

    # Audit trail persisted
    r_audit = client.get("/api/audit", params={"run_id": run1["run_id"]})
    assert r_audit.status_code == 200
    states = [e["to_state"] for e in r_audit.json()]
    assert states == ["INSPECT", "PARSE", "DIFF", "TRACE", "CLASSIFY", "SCORE", "EXPLAIN", "APPROVE", "VALIDATE", "REPORT"]


def test_unsupported_format_rejected_with_422(tmp_path: Path) -> None:
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    r = client.post(
        "/api/runs",
        json={
            "contract_name": "proto_demo",
            "format": "protobuf",
            "v1_text": '{"type": "record", "name": "R", "fields": []}',
            "v2_text": '{"type": "record", "name": "R", "fields": []}',
        },
    )
    assert r.status_code == 422
    assert "Unsupported contract format" in r.json()["detail"]


def test_stateless_approve_rehydrates_on_cold_start(tmp_path: Path) -> None:
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    r_app = client.post(
        "/api/runs/fg-coldstart-missing/approve",
        json={
            "approved": True,
            "reviewer": "vercel-reviewer",
            "rationale": "Stateless cold-start verification",
            "acknowledged_risks": True,
            "fallback_payload": {"case_id": "case-1-optional-addition"},
        },
    )
    assert r_app.status_code == 200
    fin = r_app.json()
    assert fin["current_state"] == "REPORT"
    assert fin["validation"]["overall_passed"] is True


def test_approval_token_guard_when_configured(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("FLOWGUARD_APPROVAL_TOKEN", "secret-gate-token")
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    r_run = client.post("/api/runs", json={"case_id": "case-1-optional-addition"})
    run_id = r_run.json()["run_id"]

    r_denied = client.post(
        f"/api/runs/{run_id}/approve",
        json={"approved": True, "reviewer": "qa", "rationale": "Missing header"},
    )
    assert r_denied.status_code == 403

    r_ok = client.post(
        f"/api/runs/{run_id}/approve",
        headers={"X-FlowGuard-Approval-Token": "secret-gate-token"},
        json={"approved": True, "reviewer": "qa", "rationale": "Authorized", "acknowledged_risks": True},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["current_state"] == "REPORT"


def test_custom_contract_ml_is_gated_and_unknown_generates_patch(tmp_path: Path) -> None:
    app = create_app(repo_root=Path(__file__).resolve().parents[1], data_dir=tmp_path)
    client = TestClient(app)

    r_custom = client.post(
        "/api/runs",
        json={
            "contract_name": "custom_order",
            "format": "json_schema",
            "v1_text": '{"type":"object","required":["id"],"properties":{"id":{"type":"string"}}}',
            "v2_text": '{"type":"object","required":["id","fee"],"properties":{"id":{"type":"string"},"fee":{"type":"number"}}}',
        },
    )
    assert r_custom.status_code == 200
    custom_run = r_custom.json()
    assert custom_run["risk_prediction"]["gated"] is True
    assert custom_run["risk_prediction"]["risk_band"] == "GATED"

    r_unk = client.post("/api/runs", json={"case_id": "case-4-ambiguous-lineage"})
    assert r_unk.status_code == 200
    assert len(r_unk.json()["explanation"]["migration_patches"]) >= 1
