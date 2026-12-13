export type CompatibilityClass =
  | "FULLY_COMPATIBLE"
  | "BACKWARD_COMPATIBLE"
  | "FORWARD_COMPATIBLE"
  | "CONDITIONAL"
  | "BREAKING"
  | "UNKNOWN";

export type ProvenanceStatus = "CONFIRMED" | "INFERRED" | "UNKNOWN";

export type WorkflowState =
  | "INSPECT"
  | "PARSE"
  | "DIFF"
  | "TRACE"
  | "CLASSIFY"
  | "SCORE"
  | "EXPLAIN"
  | "APPROVE"
  | "VALIDATE"
  | "REPORT"
  | "REJECTED"
  | "FAILED";

export interface EvidenceSnippet {
  file_path: string;
  line_start: number;
  line_end: number;
  snippet: string;
  rule: string;
}

export interface NormalizedField {
  path: string;
  name: string;
  types: string[];
  nullable: boolean;
  required: boolean;
  has_default: boolean;
  default_value: unknown;
  enum_values: unknown[] | null;
  constraints: Record<string, unknown>;
  description?: string | null;
  source_line?: number | null;
}

export interface NormalizedContract {
  contract_name: string;
  format: "json_schema" | "openapi" | "avro";
  schema_name?: string | null;
  title?: string | null;
  version?: string | null;
  source_path?: string | null;
  additional_properties?: boolean | null;
  fields: Record<string, NormalizedField>;
}

export interface FieldDiff {
  field_path: string;
  old_path?: string | null;
  new_path?: string | null;
  change_kinds: string[];
  old_field?: NormalizedField | null;
  new_field?: NormalizedField | null;
  details: string[];
}

export interface SchemaDiffResult {
  contract_name: string;
  added_count: number;
  removed_count: number;
  modified_count: number;
  renamed_count: number;
  field_diffs: FieldDiff[];
}

export interface LineageNode {
  id: string;
  layer: string;
  label: string;
  provenance: ProvenanceStatus;
  metadata: Record<string, unknown>;
  evidence: EvidenceSnippet[];
}

export interface LineageEdge {
  id: string;
  source: string;
  target: string;
  relation: string;
  provenance: ProvenanceStatus;
  evidence: EvidenceSnippet[];
}

export interface LineageGraph {
  contract_name: string;
  nodes: LineageNode[];
  edges: LineageEdge[];
  confirmed_edge_count: number;
  inferred_edge_count: number;
  unknown_edge_count: number;
  affected_consumers: string[];
  affected_tables: string[];
  affected_tests: string[];
  max_consumer_criticality: number;
  mean_consumer_criticality: number;
  lineage_depth: number;
  transformation_complexity: number;
  repo_scope?: string;
  lineage_limitation?: string | null;
}

export interface FieldCompatibility {
  field_path: string;
  classification: CompatibilityClass;
  rule_id: string;
  rationale: string;
  impacted_consumers: string[];
  impacted_tables: string[];
  lineage_provenance: ProvenanceStatus;
  evidence: EvidenceSnippet[];
}

export interface CompatibilityReport {
  contract_name: string;
  overall_classification: CompatibilityClass;
  backward_compatible: boolean | null;
  forward_compatible: boolean | null;
  summary: string;
  field_results: FieldCompatibility[];
  rule_trace: string[];
}

export interface RiskPrediction {
  model_name: string;
  failure_probability: number;
  risk_band: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | "GATED";
  predicted_failure: boolean;
  gated?: boolean;
  feature_vector: Record<string, number>;
  top_contributors: Array<{
    feature: string;
    value: number;
    importance: number;
    signal_score: number;
  }>;
  pre_validation_only: boolean;
  disclaimer: string;
}

export interface RecommendationItem {
  category: string;
  priority: string;
  title: string;
  action: string;
  target_path?: string | null;
  evidence_ref?: string | null;
}

export interface MigrationPatch {
  target_file: string;
  description: string;
  patch_diff: string;
  test_stub: string;
  evidence_ref?: string | null;
  requires_approval: boolean;
}

export interface ExplanationResult {
  summary: string;
  provider?: string;
  evidence_citations: string[];
  recommendations: RecommendationItem[];
  migration_patches?: MigrationPatch[];
  uncertainty_notes: string[];
  grounded_only: boolean;
}

export interface ApprovalDecision {
  status: "PENDING" | "APPROVED" | "REJECTED";
  reviewer?: string | null;
  rationale?: string | null;
  acknowledged_risks: boolean;
  decided_at?: string | null;
}

export interface ValidationCheck {
  name: string;
  passed: boolean;
  detail: string;
  blocking?: boolean;
}

export interface ValidationResult {
  executed: boolean;
  overall_passed: boolean | null;
  exit_code: number | null;
  checks: ValidationCheck[];
  stdout: string;
  stderr: string;
  duration_ms: number;
  executed_at?: string | null;
}

export interface AuditEvent {
  event_id: string;
  run_id: string;
  timestamp: string;
  from_state?: WorkflowState | null;
  to_state: WorkflowState;
  actor: string;
  message: string;
  metadata: Record<string, unknown>;
}

export interface PipelineRun {
  run_id: string;
  created_at: string;
  updated_at: string;
  case_id?: string | null;
  contract_name: string;
  format: "json_schema" | "openapi" | "avro";
  schema_name?: string | null;
  current_state: WorkflowState;
  step_count: number;
  max_steps: number;
  data_origin?: string;
  synthetic_label: string;
  provenance_meta?: Record<string, string>;
  v1_source: string;
  v2_source: string;
  rename_map: Record<string, string>;
  v1_contract?: NormalizedContract | null;
  v2_contract?: NormalizedContract | null;
  diff_result?: SchemaDiffResult | null;
  lineage_graph?: LineageGraph | null;
  compatibility_report?: CompatibilityReport | null;
  risk_prediction?: RiskPrediction | null;
  explanation?: ExplanationResult | null;
  approval: ApprovalDecision;
  validation: ValidationResult;
  report_markdown?: string | null;
  error_message?: string | null;
  state_history: AuditEvent[];
}

export interface DemoCase {
  id: string;
  title: string;
  domain: string;
  contract_name: string;
  format: "json_schema" | "openapi";
  schema_name?: string;
  description: string;
  expected_behavior: string;
  v1_text: string;
  v2_text: string;
}

export interface ModelMetricsRow {
  precision: number;
  recall: number;
  f1: number;
  pr_auc: number;
  brier_score: number;
  confusion_matrix: number[][];
}

export interface RealBenchmarkRecord {
  id: string;
  title: string;
  repo_key: string;
  repo_url: string;
  license: string;
  contract_name: string;
  format: "json_schema" | "openapi" | "avro";
  schema_name?: string | null;
  commit_v1: string;
  commit_v2: string;
  commit_message: string;
  label_quality: string;
  verified_consumer_failure: boolean | null;
  deterministic_compatibility: {
    overall: CompatibilityClass;
    summary: string;
  };
  lineage_summary: {
    confirmed_edges: number;
    inferred_edges: number;
    unknown_edges: number;
    affected_consumers: string[];
    limitation?: string | null;
  };
}

export interface RealBenchmarkBundle {
  provenance_policy: string;
  total_records: number;
  repositories: Record<string, number>;
  compatibility_distribution: Record<string, number>;
  label_quality_distribution: Record<string, number>;
  records: RealBenchmarkRecord[];
}

export interface RealEvalComparisonRow {
  sample_count: number;
  positive_count: number;
  negative_count: number;
  precision: number;
  recall: number;
  f1: number;
  false_negatives: number;
  confusion_matrix: number[][];
}

export interface RealEvalReport {
  benchmark_policy: string;
  total_real_records: number;
  repositories: Record<string, number>;
  label_quality_summary: Record<string, number>;
  verified_subset_summary: {
    verified_sample_count: number;
    verified_positive_failures: number;
    verified_negative_compatible: number;
    verified_repositories: string[];
    unverified_or_missing_consumer_count: number;
  };
  verified_comparisons: {
    schema_only_deterministic: RealEvalComparisonRow;
    compatibility_rule_baseline: RealEvalComparisonRow;
    compatibility_plus_verified_lineage: RealEvalComparisonRow;
    ml_risk_ranking: {
      status: string;
      pr_auc: number | null;
      brier_score: number | null;
      reason: string;
    };
  };
  lineage_ablation_across_all_44_records: {
    repos_with_confirmed_code_or_ts_lineage: string[];
    records_with_confirmed_consumers: number;
    records_missing_consumer_code_unknown: number;
    potential_breaking_without_runtime_evidence: number;
    finding: string;
  };
  error_analysis: {
    verified_discrepancies: Array<{
      id: string;
      repo: string;
      actual_failure: boolean;
      deterministic_verdict: string;
      schema_only_pred: boolean;
      compat_rule_pred: boolean;
      note: string;
    }>;
    key_observation: string;
  };
  phase_9_decision_gate: {
    status: string;
    authoritative_core: string;
    ml_prediction_policy: string;
    missing_evidence_for_ml: string[];
  };
}

export interface MlMetricsResponse {
  quarantine_status?: string;
  not_real_production_evidence?: boolean;
  quarantine_note?: string;
  documentation: {
    synthetic_label_notice: string;
    prediction_target: string;
    leakage_guard: string;
    label_generation_assumptions: string[];
    limitations: string[];
  };
  dataset_summary: {
    total_samples: number;
    positive_rate: number;
    negative_rate: number;
    contract_families: number;
    cv_strategy: string;
  };
  models: Record<string, ModelMetricsRow>;
  ablations: Record<string, ModelMetricsRow>;
  selected_model: {
    name: string;
    metrics: ModelMetricsRow;
    gradient_boosting_justified: boolean;
    justification_note: string;
    feature_importances: Record<string, number>;
  };
  error_analysis: {
    false_positives_count: number;
    false_negatives_count: number;
    fp_top_archetypes: Record<string, number>;
    fn_top_archetypes: Record<string, number>;
    fp_mean_consumer_count: number;
    fn_mean_unknown_ratio: number;
  };
}
