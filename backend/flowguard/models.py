"""Pydantic domain models for ZEPTO FLOWGUARD."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ContractFormat(str, Enum):
    JSON_SCHEMA = "json_schema"
    OPENAPI = "openapi"
    AVRO = "avro"


class CompatibilityClass(str, Enum):
    FULLY_COMPATIBLE = "FULLY_COMPATIBLE"
    BACKWARD_COMPATIBLE = "BACKWARD_COMPATIBLE"
    FORWARD_COMPATIBLE = "FORWARD_COMPATIBLE"
    CONDITIONAL = "CONDITIONAL"
    BREAKING = "BREAKING"
    UNKNOWN = "UNKNOWN"


class ProvenanceStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    INFERRED = "INFERRED"
    UNKNOWN = "UNKNOWN"


class ChangeKind(str, Enum):
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    RENAMED = "RENAMED"
    TYPE_CHANGED = "TYPE_CHANGED"
    REQUIRED_CHANGED = "REQUIRED_CHANGED"
    NULLABILITY_CHANGED = "NULLABILITY_CHANGED"
    DEFAULT_CHANGED = "DEFAULT_CHANGED"
    ENUM_CHANGED = "ENUM_CHANGED"
    CONSTRAINT_CHANGED = "CONSTRAINT_CHANGED"
    ADDITIONAL_PROPERTIES_CHANGED = "ADDITIONAL_PROPERTIES_CHANGED"
    ROOT_RULE_CHANGED = "ROOT_RULE_CHANGED"


class WorkflowState(str, Enum):
    INSPECT = "INSPECT"
    PARSE = "PARSE"
    DIFF = "DIFF"
    TRACE = "TRACE"
    CLASSIFY = "CLASSIFY"
    SCORE = "SCORE"
    EXPLAIN = "EXPLAIN"
    APPROVE = "APPROVE"
    VALIDATE = "VALIDATE"
    REPORT = "REPORT"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class NormalizedField(BaseModel):
    path: str
    name: str
    types: List[str] = Field(default_factory=list)
    nullable: bool = False
    required: bool = False
    has_default: bool = False
    default_value: Any = None
    enum_values: Optional[List[Any]] = None
    constraints: Dict[str, Any] = Field(default_factory=dict)
    description: Optional[str] = None
    source_line: Optional[int] = None


class NormalizedContract(BaseModel):
    contract_name: str
    format: ContractFormat
    schema_name: Optional[str] = None
    title: Optional[str] = None
    version: Optional[str] = None
    source_path: Optional[str] = None
    additional_properties: Optional[bool] = True
    root_constraints: Dict[str, Any] = Field(default_factory=dict)
    fields: Dict[str, NormalizedField] = Field(default_factory=dict)
    raw_schema: Dict[str, Any] = Field(default_factory=dict)


class FieldDiff(BaseModel):
    field_path: str
    old_path: Optional[str] = None
    new_path: Optional[str] = None
    change_kinds: List[ChangeKind] = Field(default_factory=list)
    old_field: Optional[NormalizedField] = None
    new_field: Optional[NormalizedField] = None
    details: List[str] = Field(default_factory=list)


class SchemaDiffResult(BaseModel):
    contract_name: str
    added_count: int = 0
    removed_count: int = 0
    modified_count: int = 0
    renamed_count: int = 0
    additional_properties_old: Optional[bool] = None
    additional_properties_new: Optional[bool] = None
    field_diffs: List[FieldDiff] = Field(default_factory=list)


class EvidenceSnippet(BaseModel):
    file_path: str
    line_start: int
    line_end: int
    snippet: str
    rule: str


class LineageNode(BaseModel):
    id: str
    layer: str  # Contract | Field | Producer | Consumer | Transformation | DownstreamTable | Test
    label: str
    provenance: ProvenanceStatus
    metadata: Dict[str, Any] = Field(default_factory=dict)
    evidence: List[EvidenceSnippet] = Field(default_factory=list)


class LineageEdge(BaseModel):
    id: str
    source: str
    target: str
    relation: str
    provenance: ProvenanceStatus
    evidence: List[EvidenceSnippet] = Field(default_factory=list)


class LineageGraph(BaseModel):
    contract_name: str
    nodes: List[LineageNode] = Field(default_factory=list)
    edges: List[LineageEdge] = Field(default_factory=list)
    confirmed_edge_count: int = 0
    inferred_edge_count: int = 0
    unknown_edge_count: int = 0
    affected_consumers: List[str] = Field(default_factory=list)
    affected_tables: List[str] = Field(default_factory=list)
    affected_tests: List[str] = Field(default_factory=list)
    max_consumer_criticality: int = 1  # 1=low, 2=medium, 3=high, 4=critical
    mean_consumer_criticality: float = 1.0
    lineage_depth: int = 1
    transformation_complexity: int = 0
    repo_scope: str = "synthetic"
    lineage_limitation: Optional[str] = None


class FieldCompatibility(BaseModel):
    field_path: str
    classification: CompatibilityClass
    rule_id: str
    rationale: str
    impacted_consumers: List[str] = Field(default_factory=list)
    impacted_tables: List[str] = Field(default_factory=list)
    lineage_provenance: ProvenanceStatus = ProvenanceStatus.UNKNOWN
    evidence: List[EvidenceSnippet] = Field(default_factory=list)


class CompatibilityReport(BaseModel):
    contract_name: str
    overall_classification: CompatibilityClass
    backward_compatible: Optional[bool] = None
    forward_compatible: Optional[bool] = None
    summary: str
    field_results: List[FieldCompatibility] = Field(default_factory=list)
    rule_trace: List[str] = Field(default_factory=list)


class RiskPrediction(BaseModel):
    model_name: str
    failure_probability: float
    risk_band: str  # LOW | MEDIUM | HIGH | CRITICAL | GATED
    predicted_failure: bool
    gated: bool = False
    feature_vector: Dict[str, float] = Field(default_factory=dict)
    top_contributors: List[Dict[str, Any]] = Field(default_factory=list)
    pre_validation_only: bool = True
    disclaimer: str = "Synthetic pre-validation ML risk estimate; deterministic rules remain authoritative."


class RecommendationItem(BaseModel):
    category: str  # MIGRATION | TEST | GOVERNANCE
    priority: str  # P0 | P1 | P2
    title: str
    action: str
    target_path: Optional[str] = None
    evidence_ref: Optional[str] = None


class MigrationPatch(BaseModel):
    target_file: str
    description: str
    patch_diff: str
    test_stub: str
    evidence_ref: Optional[str] = None
    requires_approval: bool = True


class ExplanationResult(BaseModel):
    summary: str
    provider: str = "deterministic_fallback"
    evidence_citations: List[str] = Field(default_factory=list)
    recommendations: List[RecommendationItem] = Field(default_factory=list)
    migration_patches: List[MigrationPatch] = Field(default_factory=list)
    uncertainty_notes: List[str] = Field(default_factory=list)
    grounded_only: bool = True


class ApprovalDecision(BaseModel):
    status: str  # PENDING | APPROVED | REJECTED
    reviewer: Optional[str] = None
    rationale: Optional[str] = None
    acknowledged_risks: bool = False
    decided_at: Optional[str] = None


class ValidationCheck(BaseModel):
    name: str
    passed: bool
    detail: str
    blocking: bool = True


class ValidationResult(BaseModel):
    executed: bool = False
    overall_passed: Optional[bool] = None
    exit_code: Optional[int] = None
    checks: List[ValidationCheck] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    duration_ms: int = 0
    executed_at: Optional[str] = None


class AuditEvent(BaseModel):
    event_id: str
    run_id: str
    timestamp: str
    from_state: Optional[WorkflowState] = None
    to_state: WorkflowState
    actor: str
    message: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PipelineRun(BaseModel):
    run_id: str
    created_at: str
    updated_at: str
    case_id: Optional[str] = None
    contract_name: str
    format: ContractFormat
    schema_name: Optional[str] = None
    current_state: WorkflowState
    step_count: int = 0
    max_steps: int = 12
    data_origin: str = "SYNTHETIC"  # REAL_OSS | SYNTHETIC | CUSTOM
    synthetic_label: str = "SYNTHETIC_DEMO"
    provenance_meta: Dict[str, Any] = Field(default_factory=dict)
    v1_source: str = ""
    v2_source: str = ""
    rename_map: Dict[str, str] = Field(default_factory=dict)
    v1_contract: Optional[NormalizedContract] = None
    v2_contract: Optional[NormalizedContract] = None
    diff_result: Optional[SchemaDiffResult] = None
    lineage_graph: Optional[LineageGraph] = None
    compatibility_report: Optional[CompatibilityReport] = None
    risk_prediction: Optional[RiskPrediction] = None
    explanation: Optional[ExplanationResult] = None
    approval: ApprovalDecision = Field(default_factory=lambda: ApprovalDecision(status="PENDING"))
    validation: ValidationResult = Field(default_factory=ValidationResult)
    report_markdown: Optional[str] = None
    error_message: Optional[str] = None
    state_history: List[AuditEvent] = Field(default_factory=list)
