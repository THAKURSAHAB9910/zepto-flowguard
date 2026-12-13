"""Bounded state machine orchestrating the ZEPTO FLOWGUARD analysis pipeline."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Set
import uuid

from backend.flowguard.audit import AuditStore
from backend.flowguard.compatibility import evaluate_compatibility
from backend.flowguard.diff import diff_contracts
from backend.flowguard.explainer import generate_grounded_explanation
from backend.flowguard.lineage import discover_lineage
from backend.flowguard.models import (
    ApprovalDecision,
    AuditEvent,
    ContractFormat,
    PipelineRun,
    WorkflowState,
)
from backend.flowguard.parser import ContractParseError, parse_contract
from backend.flowguard.scorer import RiskScorer
from backend.flowguard.validator import run_bounded_validation

ALLOWED_TRANSITIONS: Dict[WorkflowState, Set[WorkflowState]] = {
    WorkflowState.INSPECT: {WorkflowState.PARSE, WorkflowState.FAILED},
    WorkflowState.PARSE: {WorkflowState.DIFF, WorkflowState.FAILED},
    WorkflowState.DIFF: {WorkflowState.TRACE, WorkflowState.FAILED},
    WorkflowState.TRACE: {WorkflowState.CLASSIFY, WorkflowState.FAILED},
    WorkflowState.CLASSIFY: {WorkflowState.SCORE, WorkflowState.FAILED},
    WorkflowState.SCORE: {WorkflowState.EXPLAIN, WorkflowState.FAILED},
    WorkflowState.EXPLAIN: {WorkflowState.APPROVE, WorkflowState.FAILED},
    WorkflowState.APPROVE: {WorkflowState.VALIDATE, WorkflowState.REJECTED, WorkflowState.FAILED},
    WorkflowState.VALIDATE: {WorkflowState.REPORT, WorkflowState.FAILED},
    WorkflowState.REPORT: set(),
    WorkflowState.REJECTED: set(),
    WorkflowState.FAILED: set(),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _render_markdown_report(run: PipelineRun) -> str:
    lines = [
        f"# ZEPTO FLOWGUARD — Compatibility & Impact Report (`{run.run_id}`)",
        "",
        (
            f"> **Data Origin (`{run.data_origin}`):** Real public open-source repository schema transition."
            if run.data_origin == "REAL_OSS"
            else "> **Synthetic Environment Notice:** All contracts, lineage, ML risk estimates, and validation outcomes are from a synthetic quick-commerce simulation."
        ),
        "",
        f"- **Contract:** `{run.contract_name}` (`{run.format.value}`)",
        f"- **Final State:** `{run.current_state.value}`",
        f"- **Steps Executed:** {run.step_count} / {run.max_steps}",
    ]
    if run.compatibility_report:
        cr = run.compatibility_report
        lines.extend([
            f"- **Deterministic Verdict:** `{cr.overall_classification.value}`",
            f"- **Summary:** {cr.summary}",
        ])
    if run.risk_prediction:
        rp = run.risk_prediction
        lines.extend([
            f"- **Pre-Validation ML Risk:** `{rp.failure_probability * 100:.1f}%` (`{rp.risk_band}`, model=`{rp.model_name}`)",
        ])
    lines.extend([
        f"- **Human Approval:** `{run.approval.status}` (reviewer=`{run.approval.reviewer or 'N/A'}`, rationale=`{run.approval.rationale or 'N/A'}`)",
    ])
    if run.validation.executed:
        status_str = "PASSED" if run.validation.overall_passed else "FAILED"
        lines.append(
            f"- **Validation Execution:** `{status_str}` (exit_code={run.validation.exit_code}, duration={run.validation.duration_ms}ms)"
        )
        for chk in run.validation.checks:
            mark = "PASS" if chk.passed else "FAIL"
            lines.append(f"  - [{mark}] `{chk.name}`: {chk.detail}")
    else:
        lines.append("- **Validation Execution:** NOT EXECUTED")

    if run.compatibility_report and run.compatibility_report.field_results:
        lines.extend(["", "## Field-Level Compatibility"])
        for fr in run.compatibility_report.field_results:
            lines.append(
                f"- `{fr.field_path}` -> **{fr.classification.value}** (`{fr.rule_id}`, provenance=`{fr.lineage_provenance.value}`): {fr.rationale}"
            )

    if run.explanation and run.explanation.recommendations:
        lines.extend(["", "## Evidence-Grounded Recommendations"])
        for rec in run.explanation.recommendations:
            ref = f" [{rec.evidence_ref}]" if rec.evidence_ref else ""
            lines.append(f"- **[{rec.priority} / {rec.category}] {rec.title}**{ref}: {rec.action}")

    return "\n".join(lines)


class FlowGuardOrchestrator:
    """Executes the bounded 10-state FlowGuard workflow with full auditability."""

    def __init__(self, repo_root: Path, audit_store: AuditStore, scorer: Optional[RiskScorer] = None) -> None:
        self.repo_root = repo_root
        self.audit = audit_store
        self.scorer = scorer or RiskScorer()

    def _transition(
        self,
        run: PipelineRun,
        to_state: WorkflowState,
        actor: str,
        message: str,
        metadata: Optional[dict] = None,
    ) -> None:
        if run.step_count >= run.max_steps:
            raise RuntimeError(f"Bounded step limit ({run.max_steps}) exceeded.")
        if to_state not in ALLOWED_TRANSITIONS[run.current_state]:
            raise RuntimeError(f"Illegal state transition: {run.current_state.value} -> {to_state.value}")

        prev = run.current_state
        run.current_state = to_state
        run.step_count += 1
        run.updated_at = _now_iso()

        ev = AuditEvent(
            event_id=f"evt-{uuid.uuid4().hex[:10]}",
            run_id=run.run_id,
            timestamp=run.updated_at,
            from_state=prev,
            to_state=to_state,
            actor=actor,
            message=message,
            metadata=metadata or {},
        )
        run.state_history.append(ev)
        self.audit.append_event(ev)
        self.audit.save_run(run)

    def start_run(
        self,
        contract_name: str,
        v1_text: str,
        v2_text: str,
        explicit_format: Optional[str] = None,
        schema_name: Optional[str] = None,
        rename_map: Optional[Dict[str, str]] = None,
        case_id: Optional[str] = None,
        v1_source_path: Optional[str] = None,
        v2_source_path: Optional[str] = None,
        data_origin: str = "SYNTHETIC",
        real_repo_key: Optional[str] = None,
        provenance_meta: Optional[dict] = None,
    ) -> PipelineRun:
        now = _now_iso()
        run_id = f"fg-{uuid.uuid4().hex[:8]}"

        # Determine initial format safely (raise ContractParseError on unsupported before creating run)
        v1_parsed = parse_contract(v1_text, contract_name, explicit_format, schema_name, v1_source_path)
        v2_parsed = parse_contract(v2_text, contract_name, explicit_format, schema_name, v2_source_path)

        run = PipelineRun(
            run_id=run_id,
            created_at=now,
            updated_at=now,
            case_id=case_id,
            contract_name=contract_name,
            format=v2_parsed.format,
            schema_name=v2_parsed.schema_name,
            current_state=WorkflowState.INSPECT,
            step_count=1,
            max_steps=12,
            data_origin=data_origin,
            synthetic_label="REAL_PUBLIC_OSS" if data_origin == "REAL_OSS" else ("CUSTOM_INPUT" if data_origin == "CUSTOM" else "SYNTHETIC_DEMO"),
            provenance_meta=provenance_meta or {},
            v1_source=v1_text,
            v2_source=v2_text,
            rename_map=rename_map or {},
        )
        init_evt = AuditEvent(
            event_id=f"evt-{uuid.uuid4().hex[:10]}",
            run_id=run_id,
            timestamp=now,
            from_state=None,
            to_state=WorkflowState.INSPECT,
            actor="flowguard-agent",
            message=f"Inspected synthetic workspace & input contract '{contract_name}'",
            metadata={"case_id": case_id, "format": v2_parsed.format.value},
        )
        run.state_history.append(init_evt)
        self.audit.append_event(init_evt)
        self.audit.save_run(run)

        try:
            # PARSE
            run.v1_contract = v1_parsed
            run.v2_contract = v2_parsed
            self._transition(
                run,
                WorkflowState.PARSE,
                "flowguard-parser",
                f"Parsed v1 ({len(v1_parsed.fields)} fields) and v2 ({len(v2_parsed.fields)} fields).",
            )

            # DIFF
            run.diff_result = diff_contracts(v1_parsed, v2_parsed, rename_map=rename_map)
            self._transition(
                run,
                WorkflowState.DIFF,
                "flowguard-diff",
                f"Computed field diff: {len(run.diff_result.field_diffs)} change(s).",
            )

            # TRACE
            repo_scope = "real" if data_origin == "REAL_OSS" and real_repo_key else "synthetic"
            run.lineage_graph = discover_lineage(
                self.repo_root,
                v2_parsed,
                run.diff_result,
                repo_scope=repo_scope,
                real_repo_key=real_repo_key,
            )
            self._transition(
                run,
                WorkflowState.TRACE,
                "flowguard-lineage",
                (
                    f"Traced lineage ({repo_scope}): {len(run.lineage_graph.affected_consumers)} consumer(s), "
                    f"{len(run.lineage_graph.affected_tables)} table(s), "
                    f"edges C/I/U={run.lineage_graph.confirmed_edge_count}/"
                    f"{run.lineage_graph.inferred_edge_count}/{run.lineage_graph.unknown_edge_count}."
                ),
            )

            # CLASSIFY
            run.compatibility_report = evaluate_compatibility(
                v1_parsed, v2_parsed, run.diff_result, run.lineage_graph
            )
            self._transition(
                run,
                WorkflowState.CLASSIFY,
                "flowguard-compatibility",
                f"Deterministic classification: {run.compatibility_report.overall_classification.value}",
            )

            # SCORE
            run.risk_prediction = self.scorer.score(
                contract_name,
                run.diff_result,
                run.lineage_graph,
                run.compatibility_report,
                data_origin=data_origin,
            )
            if data_origin == "CUSTOM":
                run.risk_prediction.disclaimer = (
                    "EXPERIMENTAL (Phase 9 Gated): Synthetic-trained ML prior shown for exploratory ranking only. "
                    "Insufficient verified real-world consumer failure labels; deterministic compatibility rules remain authoritative."
                )
            self._transition(
                run,
                WorkflowState.SCORE,
                "flowguard-ml-scorer",
                f"Pre-validation ML risk: {run.risk_prediction.failure_probability:.3f} ({run.risk_prediction.risk_band})",
            )

            # EXPLAIN
            run.explanation = generate_grounded_explanation(
                run.compatibility_report, run.lineage_graph, run.risk_prediction
            )
            if run.lineage_graph.lineage_limitation:
                run.explanation.uncertainty_notes.insert(0, run.lineage_graph.lineage_limitation)
            self._transition(
                run,
                WorkflowState.EXPLAIN,
                "flowguard-explainer",
                f"Generated grounded explanation with {len(run.explanation.evidence_citations)} citation(s).",
            )

            # Pause at APPROVE gate awaiting human decision
            self._transition(
                run,
                WorkflowState.APPROVE,
                "flowguard-gate",
                "Awaiting human reviewer approval before bounded validation execution.",
            )
            return run

        except Exception as exc:
            run.error_message = str(exc)
            self._transition(run, WorkflowState.FAILED, "flowguard-agent", f"Pipeline failed: {exc}")
            raise

    def submit_approval(
        self,
        run_id: str,
        approved: bool,
        reviewer: str,
        rationale: str,
        acknowledged_risks: bool = False,
    ) -> PipelineRun:
        run = self.audit.get_run(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        if run.current_state != WorkflowState.APPROVE:
            raise RuntimeError(f"Run '{run_id}' is in state '{run.current_state.value}', expected APPROVE.")

        run.approval = ApprovalDecision(
            status="APPROVED" if approved else "REJECTED",
            reviewer=reviewer,
            rationale=rationale,
            acknowledged_risks=acknowledged_risks,
            decided_at=_now_iso(),
        )

        if not approved:
            run.report_markdown = _render_markdown_report(run)
            self._transition(
                run,
                WorkflowState.REJECTED,
                reviewer,
                f"Change rejected by {reviewer}: {rationale}",
            )
            return run

        # Approved -> execute VALIDATE -> REPORT
        assert run.v1_contract is not None and run.v2_contract is not None
        val_res = run_bounded_validation(
            self.repo_root,
            run.contract_name,
            run.v1_contract,
            run.v2_contract,
            case_id=run.case_id,
            data_origin=run.data_origin,
        )
        run.validation = val_res
        self._transition(
            run,
            WorkflowState.VALIDATE,
            "flowguard-validator",
            f"Executed bounded validation (passed={val_res.overall_passed}, exit_code={val_res.exit_code}).",
        )

        run.report_markdown = _render_markdown_report(run)
        self._transition(
            run,
            WorkflowState.REPORT,
            "flowguard-reporter",
            "Generated final evidence-grounded FlowGuard report.",
        )
        return run
