"""FastAPI backend for ZEPTO FLOWGUARD."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.flowguard.audit import AuditStore
from backend.flowguard.evidence import read_evidence_snippet, resolve_safe_repo_path
from backend.flowguard.models import AuditEvent, PipelineRun
from backend.flowguard.parser import ContractParseError
from backend.flowguard.scorer import RiskScorer
from backend.flowguard.state_machine import FlowGuardOrchestrator

REPO_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_DIR = REPO_ROOT / "synthetic_repo"
DATA_DIR = Path("/tmp/flowguard_data") if os.environ.get("VERCEL") else (REPO_ROOT / "data")
ML_METRICS_PATH = REPO_ROOT / "ml" / "artifacts" / "metrics.json"
REAL_BENCHMARK_PATH = REPO_ROOT / "real_data" / "real_benchmark.json"
REAL_EVAL_PATH = REPO_ROOT / "real_data" / "real_eval_report.json"
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"


class CreateRunRequest(BaseModel):
    case_id: Optional[str] = Field(default=None, max_length=100)
    real_case_id: Optional[str] = Field(default=None, max_length=140)
    contract_name: Optional[str] = Field(default=None, max_length=120)
    format: Optional[str] = Field(default=None, max_length=30)
    schema_name: Optional[str] = Field(default=None, max_length=180)
    v1_text: Optional[str] = Field(default=None, max_length=5_000_000)
    v2_text: Optional[str] = Field(default=None, max_length=5_000_000)
    rename_map: Dict[str, str] = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    approved: bool
    reviewer: str = Field(..., min_length=1, max_length=80)
    rationale: str = Field(..., min_length=2, max_length=500)
    acknowledged_risks: bool = False
    fallback_payload: Optional[CreateRunRequest] = None


def create_app(repo_root: Path = REPO_ROOT, data_dir: Path = DATA_DIR) -> FastAPI:
    app = FastAPI(
        title="ZEPTO FLOWGUARD API",
        description="Evidence-grounded predictive data-contract compatibility and downstream impact intelligence platform (SYNTHETIC DEMO).",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    audit_store = AuditStore(
        db_path=data_dir / "flowguard.db",
        jsonl_path=data_dir / "audit_trail.jsonl",
    )
    orchestrator = FlowGuardOrchestrator(repo_root=repo_root, audit_store=audit_store, scorer=RiskScorer())

    def _load_demo_cases() -> List[Dict[str, Any]]:
        demo_file = repo_root / "synthetic_repo" / "contracts" / "demo_cases.json"
        if not demo_file.is_file():
            return []
        return json.loads(demo_file.read_text(encoding="utf-8")).get("demo_cases", [])

    def _load_real_benchmark() -> Dict[str, Any]:
        if not REAL_BENCHMARK_PATH.is_file():
            return {"total_records": 0, "records": []}
        return json.loads(REAL_BENCHMARK_PATH.read_text(encoding="utf-8"))

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "service": "zepto-flowguard",
            "real_data_available": REAL_BENCHMARK_PATH.is_file(),
            "synthetic_disclaimer": "Synthetic quick-commerce demos are strictly separated from real public OSS repository benchmarks.",
        }

    @app.get("/api/real-cases")
    def list_real_cases() -> Dict[str, Any]:
        return _load_real_benchmark()

    @app.get("/api/ml/real-evaluation")
    def get_real_ml_evaluation() -> Dict[str, Any]:
        if not REAL_EVAL_PATH.is_file():
            raise HTTPException(status_code=404, detail="Real evaluation report not found; run ml/real_eval.py.")
        return json.loads(REAL_EVAL_PATH.read_text(encoding="utf-8"))

    @app.get("/api/demo-cases")
    def list_demo_cases() -> Dict[str, Any]:
        cases = _load_demo_cases()
        enriched = []
        for c in cases:
            v1_text = (repo_root / c["v1_path"]).read_text(encoding="utf-8")
            v2_text = (repo_root / c["v2_path"]).read_text(encoding="utf-8")
            enriched.append({**c, "v1_text": v1_text, "v2_text": v2_text})
        return {"demo_cases": enriched}

    @app.get("/api/contracts")
    def list_contracts() -> Dict[str, Any]:
        contracts_dir = repo_root / "synthetic_repo" / "contracts"
        files = sorted(
            f.name for f in contracts_dir.iterdir()
            if f.is_file() and f.name != "demo_cases.json"
        )
        return {"contracts": files}

    @app.get("/api/ml/metrics")
    def get_ml_metrics() -> Dict[str, Any]:
        if not ML_METRICS_PATH.is_file():
            raise HTTPException(status_code=404, detail="ML metrics artifact not found; run ml.train_and_eval.")
        return json.loads(ML_METRICS_PATH.read_text(encoding="utf-8"))

    @app.get("/api/evidence")
    def get_evidence(
        path: str = Query(..., min_length=1, max_length=320),
        line_start: int = Query(1, ge=1, le=50000),
        line_end: Optional[int] = Query(None, ge=1, le=50000),
    ) -> Dict[str, Any]:
        norm = path.replace("\\", "/").lstrip("/")
        allowed_prefixes = ("synthetic_repo/", "real_data/repos/", "real_data/snapshots/")
        if not norm.startswith(allowed_prefixes):
            raise HTTPException(
                status_code=403,
                detail="Evidence reads are bounded strictly to synthetic_repo/, real_data/repos/, and real_data/snapshots/.",
            )
        try:
            ev = read_evidence_snippet(repo_root, norm, line_start, line_end, rule="api_evidence_view", max_lines=60)
            return ev.model_dump()
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/runs", response_model=PipelineRun)
    def create_run(req: CreateRunRequest) -> PipelineRun:
        v1_source_path: Optional[str] = None
        v2_source_path: Optional[str] = None
        data_origin = "SYNTHETIC"
        real_repo_key: Optional[str] = None
        provenance_meta: Dict[str, Any] = {}
        case_ref: Optional[str] = req.case_id

        if req.real_case_id:
            real_records = _load_real_benchmark().get("records", [])
            rec = next((r for r in real_records if r["id"] == req.real_case_id), None)
            if not rec:
                raise HTTPException(status_code=404, detail=f"Real benchmark case not found: {req.real_case_id}")
            contract_name = req.contract_name or rec["contract_name"]
            explicit_format = req.format or rec["format"]
            schema_name = req.schema_name or rec.get("schema_name")
            v1_source_path = rec["v1_path"]
            v2_source_path = rec["v2_path"]
            v1_text = req.v1_text or resolve_safe_repo_path(repo_root, v1_source_path).read_text(encoding="utf-8")
            v2_text = req.v2_text or resolve_safe_repo_path(repo_root, v2_source_path).read_text(encoding="utf-8")
            rename_map = req.rename_map or rec.get("rename_map", {})
            data_origin = "REAL_OSS"
            real_repo_key = rec["repo_key"]
            case_ref = rec["id"]
            provenance_meta = {
                "repo_key": rec["repo_key"],
                "repo_url": rec["repo_url"],
                "license": rec["license"],
                "commit_v1": rec["commit_v1"],
                "commit_v2": rec["commit_v2"],
                "commit_message": rec["commit_message"],
                "label_quality": rec["label_quality"],
            }
        elif req.case_id:
            cases = _load_demo_cases()
            case = next((c for c in cases if c["id"] == req.case_id), None)
            if not case:
                raise HTTPException(status_code=404, detail=f"Demo case not found: {req.case_id}")
            contract_name = req.contract_name or case["contract_name"]
            explicit_format = req.format or case["format"]
            schema_name = req.schema_name or case.get("schema_name")
            v1_source_path = case["v1_path"]
            v2_source_path = case["v2_path"]
            v1_text = req.v1_text or resolve_safe_repo_path(repo_root, v1_source_path).read_text(encoding="utf-8")
            v2_text = req.v2_text or resolve_safe_repo_path(repo_root, v2_source_path).read_text(encoding="utf-8")
            rename_map = req.rename_map or case.get("rename_map", {})
            data_origin = "SYNTHETIC"
        else:
            if not req.contract_name or not req.v1_text or not req.v2_text:
                raise HTTPException(
                    status_code=422,
                    detail="Provide 'real_case_id', 'case_id', or all of ('contract_name', 'v1_text', 'v2_text').",
                )
            contract_name = req.contract_name
            explicit_format = req.format
            schema_name = req.schema_name
            v1_text = req.v1_text
            v2_text = req.v2_text
            rename_map = req.rename_map
            data_origin = "CUSTOM"

        try:
            return orchestrator.start_run(
                contract_name=contract_name,
                v1_text=v1_text,
                v2_text=v2_text,
                explicit_format=explicit_format,
                schema_name=schema_name,
                rename_map=rename_map,
                case_id=case_ref,
                v1_source_path=v1_source_path,
                v2_source_path=v2_source_path,
                data_origin=data_origin,
                real_repo_key=real_repo_key,
                provenance_meta=provenance_meta,
            )
        except ContractParseError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/runs", response_model=List[PipelineRun])
    def list_runs(limit: int = Query(25, ge=1, le=100)) -> List[PipelineRun]:
        return audit_store.list_runs(limit=limit)

    @app.get("/api/runs/{run_id}", response_model=PipelineRun)
    def get_run(run_id: str) -> PipelineRun:
        run = audit_store.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        return run

    @app.post("/api/runs/{run_id}/approve", response_model=PipelineRun)
    def approve_or_reject_run(
        run_id: str,
        req: ApprovalRequest,
        x_flowguard_approval_token: Optional[str] = Header(default=None),
    ) -> PipelineRun:
        required_token = os.environ.get("FLOWGUARD_APPROVAL_TOKEN")
        if required_token and x_flowguard_approval_token != required_token:
            raise HTTPException(status_code=403, detail="Invalid or missing X-FlowGuard-Approval-Token.")
        target_run_id = run_id
        if audit_store.get_run(run_id) is None and req.fallback_payload is not None:
            rehydrated = create_run(req.fallback_payload)
            target_run_id = rehydrated.run_id
        try:
            return orchestrator.submit_approval(
                run_id=target_run_id,
                approved=req.approved,
                reviewer=req.reviewer,
                rationale=req.rationale,
                acknowledged_risks=req.acknowledged_risks,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/runs/{run_id}/report")
    def get_run_report(run_id: str) -> Dict[str, Any]:
        run = audit_store.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        return {
            "run_id": run.run_id,
            "state": run.current_state.value,
            "approval": run.approval.model_dump(),
            "validation": run.validation.model_dump(),
            "report_markdown": run.report_markdown or "Report not finalized yet (awaiting approval/validation).",
        }

    @app.get("/api/audit", response_model=List[AuditEvent])
    def list_audit_events(run_id: Optional[str] = None, limit: int = Query(100, ge=1, le=500)) -> List[AuditEvent]:
        return audit_store.list_events(run_id=run_id, limit=limit)

    # Serve built Vite frontend if available
    if (FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

        @app.get("/")
        def serve_index() -> FileResponse:
            return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app


app = create_app()
