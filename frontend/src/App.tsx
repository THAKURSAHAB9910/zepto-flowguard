import React, { useEffect, useState } from "react";
import {
  Activity,
  Database,
  Download,
  FileCode2,
  FlaskConical,
  GitBranch,
  GitCompareArrows,
  History,
  LayoutDashboard,
  Play,
  ShieldCheck,
  Zap,
} from "lucide-react";
import { createRun, fetchDemoCases, fetchRealCases, submitApproval } from "./api";
import { AuditPanel } from "./components/AuditPanel";
import { ContractsCatalogPanel } from "./components/ContractsCatalogPanel";
import { CustomDiffModal } from "./components/CustomDiffModal";
import { LineageGraphView } from "./components/LineageGraphView";
import { MlMetricsPanel } from "./components/MlMetricsPanel";
import { RiskPanel } from "./components/RiskPanel";
import { SchemaDiffPanel } from "./components/SchemaDiffPanel";
import { StateStepper } from "./components/StateStepper";
import { compatChipClass } from "./components/StatusChip";
import { ValidationAndReviewPanel } from "./components/ValidationAndReviewPanel";
import type { DemoCase, PipelineRun, RealBenchmarkRecord } from "./types";

type NavSection =
  | "overview"
  | "contracts"
  | "schemas"
  | "lineage"
  | "compatibility"
  | "risk"
  | "experiments"
  | "reports";

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.FC<{ size?: number }> }> = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "contracts", label: "Contracts", icon: Database },
  { id: "schemas", label: "Schemas", icon: FileCode2 },
  { id: "lineage", label: "Lineage", icon: GitBranch },
  { id: "compatibility", label: "Compatibility", icon: ShieldCheck },
  { id: "risk", label: "Risk", icon: Activity },
  { id: "experiments", label: "Experiments", icon: FlaskConical },
  { id: "reports", label: "Reports", icon: History },
];

const FEATURED_REAL_IDS = [
  "real-cloudevents-json-54774e6",
  "real-box-ab1f6b9-legalholdpolicyassignment",
  "real-mcp-2025-06-18-to-2025-11-25-tool",
];

export const App: React.FC = () => {
  const [section, setSection] = useState<NavSection>("overview");
  const [lowerSubTab, setLowerSubTab] = useState<"impact" | "risk">("impact");
  const [realCases, setRealCases] = useState<RealBenchmarkRecord[]>([]);
  const [demoCases, setDemoCases] = useState<DemoCase[]>([]);
  const [activeRun, setActiveRun] = useState<PipelineRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showCustomModal, setShowCustomModal] = useState(false);

  const [reviewer, setReviewer] = useState("data-platform-lead");
  const [rationale, setRationale] = useState("Reviewed deterministic diff, lineage evidence, and repository provenance.");
  const [ackRisk, setAckRisk] = useState(false);
  const [validating, setValidating] = useState(false);

  const runRealCase = async (realCaseId: string, jumpToOverview = true) => {
    setLoading(true);
    setError(null);
    setAckRisk(false);
    try {
      const run = await createRun({ real_case_id: realCaseId });
      setActiveRun(run);
      if (jumpToOverview) setSection("overview");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const runDemoCase = async (caseId: string, jumpToOverview = true) => {
    setLoading(true);
    setError(null);
    setAckRisk(false);
    try {
      const run = await createRun({ case_id: caseId });
      setActiveRun(run);
      if (jumpToOverview) setSection("overview");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    Promise.all([fetchRealCases(), fetchDemoCases()])
      .then(([realRes, demoRes]) => {
        setRealCases(realRes.records || []);
        setDemoCases(demoRes.demo_cases || []);
        const defaultId =
          realRes.records?.find((r) => r.id === FEATURED_REAL_IDS[0])?.id ||
          realRes.records?.[0]?.id;
        if (defaultId) {
          return runRealCase(defaultId, false);
        }
        if (demoRes.demo_cases.length > 0) {
          return runDemoCase(demoRes.demo_cases[0].id, false);
        }
        return undefined;
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  const handleDecision = async (approved: boolean) => {
    if (!activeRun) return;
    setValidating(true);
    setError(null);
    try {
      const fallback_payload =
        activeRun.data_origin === "REAL_OSS" && activeRun.case_id
          ? { real_case_id: activeRun.case_id }
          : activeRun.data_origin === "SYNTHETIC" && activeRun.case_id
            ? { case_id: activeRun.case_id }
            : {
                contract_name: activeRun.contract_name,
                format: activeRun.format,
                schema_name: activeRun.schema_name ?? undefined,
                v1_text: activeRun.v1_source,
                v2_text: activeRun.v2_source,
                rename_map: activeRun.rename_map,
              };
      const updated = await submitApproval(activeRun.run_id, {
        approved,
        reviewer: reviewer.trim() || "reviewer",
        rationale: rationale.trim() || (approved ? "Approved for validation" : "Rejected"),
        acknowledged_risks: ackRisk,
        fallback_payload,
      });
      setActiveRun(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setValidating(false);
    }
  };

  const handleCustomSubmit = async (payload: {
    contract_name: string;
    format: string;
    v1_text: string;
    v2_text: string;
    rename_map: Record<string, string>;
  }) => {
    setLoading(true);
    setError(null);
    try {
      const run = await createRun(payload);
      setActiveRun(run);
      setSection("overview");
    } finally {
      setLoading(false);
    }
  };

  const handleExportReport = () => {
    if (!activeRun?.report_markdown) return;
    const blob = new Blob([activeRun.report_markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${activeRun.contract_name}-${activeRun.run_id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleUnifiedSelect = (val: string) => {
    if (!val) return;
    if (val.startsWith("real::")) {
      runRealCase(val.slice(6), false);
    } else if (val.startsWith("synth::")) {
      runDemoCase(val.slice(7), false);
    }
  };

  const isReal = activeRun?.data_origin === "REAL_OSS";
  const selectValue = activeRun?.case_id
    ? `${isReal ? "real" : "synth"}::${activeRun.case_id}`
    : "";
  const expl = activeRun?.explanation;
  const risk = activeRun?.risk_prediction;

  return (
    <div className="fg-layout">
      {/* Compact Icon-Led Sidebar */}
      <aside className="fg-sidebar" aria-label="Primary Navigation">
        <div className="fg-brand">
          <div className="fg-brand-badge">
            <Zap size={17} />
          </div>
          <div className="fg-brand-text">
            <div className="fg-brand-name">FLOWGUARD</div>
            <div className="fg-brand-sub">Contract Intel</div>
          </div>
        </div>

        <nav className="fg-nav">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                data-testid={`nav-${item.id}`}
                className={`fg-nav-item ${section === item.id ? "active" : ""}`}
                onClick={() => setSection(item.id)}
                title={item.label}
              >
                <Icon size={16} />
                <span className="fg-nav-label">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="fg-sidebar-footer">
          <div>Real OSS: {realCases.length} transitions</div>
          <div>Synthetic: {demoCases.length} quarantined</div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="fg-main">
        {/* Top Context & Action Bar */}
        <header className="fg-topbar">
          <div className="fg-selector-group">
            <select
              aria-label="Contract and version selector"
              className="field-select mono"
              style={{ minWidth: 290, maxWidth: 420 }}
              value={selectValue}
              disabled={loading}
              onChange={(e) => handleUnifiedSelect(e.target.value)}
            >
              <option value="">Select contract transition…</option>
              <optgroup label={`Real Public OSS Repositories (${realCases.length})`}>
                {realCases.map((rc) => (
                  <option key={rc.id} value={`real::${rc.id}`}>
                    [{rc.repo_key}] {rc.contract_name} ({rc.commit_v1} → {rc.commit_v2}) · {rc.deterministic_compatibility.overall}
                  </option>
                ))}
              </optgroup>
              <optgroup label={`Synthetic Quick-Commerce Demos (${demoCases.length})`}>
                {demoCases.map((dc) => (
                  <option key={dc.id} value={`synth::${dc.id}`}>
                    [SYNTHETIC] {dc.contract_name} — {dc.title}
                  </option>
                ))}
              </optgroup>
            </select>

            {activeRun && (
              <span
                data-testid="origin-disclaimer-pill"
                className={`chip ${isReal ? "chip-purple" : "chip-warning"}`}
              >
                {isReal ? "REAL OSS" : activeRun.data_origin === "CUSTOM" ? "CUSTOM" : "SYNTHETIC"}
              </span>
            )}

            {activeRun?.compatibility_report && (
              <span className={compatChipClass(activeRun.compatibility_report.overall_classification)}>
                {activeRun.compatibility_report.overall_classification}
              </span>
            )}
          </div>

          <div className="fg-action-group">
            {/* Compact quick-switch buttons for demo verification */}
            <button
              type="button"
              data-testid="real-btn-real-cloudevents-json-54774e6"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => runRealCase("real-cloudevents-json-54774e6", false)}
              title="CloudEvents JSON Schema commit 54774e6"
            >
              CloudEvents
            </button>
            <button
              type="button"
              data-testid="real-btn-real-box-ab1f6b9-legalholdpolicyassignment"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => runRealCase("real-box-ab1f6b9-legalholdpolicyassignment", false)}
              title="Box OpenAPI commit ab1f6b9"
            >
              Box OpenAPI
            </button>
            <button
              type="button"
              data-testid="demo-btn-case-1-optional-addition"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => runDemoCase("case-1-optional-addition", false)}
              title="Synthetic Case 1: Optional Addition"
            >
              Synth 1
            </button>
            <button
              type="button"
              data-testid="demo-btn-case-4-ambiguous-lineage"
              className="btn btn-sm"
              disabled={loading}
              onClick={() => runDemoCase("case-4-ambiguous-lineage", false)}
              title="Synthetic Case 4: Ambiguous Lineage"
            >
              Synth 4
            </button>

            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={loading}
              onClick={() => setShowCustomModal(true)}
              title="Compare custom JSON Schema, OpenAPI, or Avro contracts"
            >
              <GitCompareArrows size={13} />
              Compare
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setSection("lineage")}
              title="Inspect full lineage graph"
            >
              <GitBranch size={13} />
              Trace
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setSection("reports")}
              title="Review and validate contract"
            >
              <Play size={13} />
              Review
            </button>
            {activeRun?.report_markdown && (
              <button
                type="button"
                className="btn btn-icon btn-sm"
                onClick={handleExportReport}
                title="Export Markdown report"
                aria-label="Export"
              >
                <Download size={13} />
              </button>
            )}
          </div>
        </header>

        <main className="fg-content">
          {error && <div className="notice-banner notice-error">{error}</div>}
          {loading && (
            <div className="panel mono" style={{ fontSize: 12, color: "var(--purple-deep)" }}>
              Running FlowGuard pipeline (INSPECT → PARSE → DIFF → TRACE → CLASSIFY → SCORE → EXPLAIN)…
            </div>
          )}

          {/* Provenance Strip for Active Run */}
          {activeRun && section !== "experiments" && section !== "contracts" && (
            <div className="panel" style={{ padding: "8px 14px" }} data-testid="provenance-strip">
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", fontSize: 12 }}>
                  <span className={`chip ${isReal ? "chip-purple" : "chip-warning"}`}>
                    {isReal ? "REAL PUBLIC OSS" : activeRun.data_origin === "CUSTOM" ? "CUSTOM INPUT" : "SYNTHETIC DEMO"}
                  </span>
                  {isReal && activeRun.provenance_meta ? (
                    <span className="mono">
                      <strong>{activeRun.provenance_meta.repo_key}</strong> · {activeRun.provenance_meta.commit_v1} →{" "}
                      {activeRun.provenance_meta.commit_v2} · {activeRun.provenance_meta.license} ·{" "}
                      <span style={{ color: "var(--purple-deep)" }}>{activeRun.provenance_meta.label_quality}</span>
                    </span>
                  ) : (
                    <span style={{ color: "var(--text-secondary)" }}>
                      Quarantined synthetic simulation — isolated from real-world evaluation.
                    </span>
                  )}
                </div>
                {isReal && activeRun.provenance_meta?.commit_message && (
                  <span className="mono" style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                    {activeRun.provenance_meta.commit_message}
                  </span>
                )}
              </div>
            </div>
          )}

          {/* SECTION: OVERVIEW */}
          {section === "overview" && activeRun && (
            <>
              <StateStepper
                currentState={activeRun.current_state}
                stepCount={activeRun.step_count}
                maxSteps={activeRun.max_steps}
              />

              <div className="split-centerpiece">
                <SchemaDiffPanel run={activeRun} />
                {activeRun.lineage_graph && <LineageGraphView graph={activeRun.lineage_graph} />}
              </div>

              <div className="split-lower">
                {/* Downstream Impact, Grounded Actions & Experimental ML Risk */}
                <div className="panel" data-testid="explanation-panel">
                  <div className="panel-header">
                    <div className="panel-title-wrap">
                      <ShieldCheck size={16} />
                      <h2 className="panel-title">Downstream Impact &amp; Risk</h2>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      {risk && (
                        <span className="chip chip-purple">
                          ML Prior: {(risk.failure_probability * 100).toFixed(1)}% ({risk.risk_band})
                        </span>
                      )}
                      <div className="subtabs">
                        <button
                          type="button"
                          className={`subtab ${lowerSubTab === "impact" ? "active" : ""}`}
                          onClick={() => setLowerSubTab("impact")}
                        >
                          Impact &amp; Actions
                        </button>
                        <button
                          type="button"
                          className={`subtab ${lowerSubTab === "risk" ? "active" : ""}`}
                          onClick={() => setLowerSubTab("risk")}
                        >
                          ML Risk
                        </button>
                      </div>
                    </div>
                  </div>

                  {lowerSubTab === "impact" && expl && (
                    <div>
                      <p style={{ margin: "0 0 10px", fontSize: 12.5 }}>{expl.summary}</p>
                      {expl.uncertainty_notes.map((u, idx) => (
                        <div key={idx} className="notice-banner notice-warning">
                          <strong>Boundary:</strong> {u}
                        </div>
                      ))}
                      {expl.recommendations.map((rec, idx) => (
                        <div key={idx} className="action-row">
                          <div style={{ display: "flex", justifyContent: "space-between", gap: 8, marginBottom: 2 }}>
                            <strong style={{ fontSize: 12.5 }}>{rec.title}</strong>
                            <span className="chip chip-purple">{rec.priority} · {rec.category}</span>
                          </div>
                          <div style={{ fontSize: 12 }}>{rec.action}</div>
                          {rec.evidence_ref && (
                            <div className="mono" style={{ fontSize: 10.5, color: "var(--text-secondary)", marginTop: 3 }}>
                              Source: {rec.evidence_ref}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {lowerSubTab === "risk" && <RiskPanel run={activeRun} />}
                </div>

                <ValidationAndReviewPanel
                  run={activeRun}
                  reviewer={reviewer}
                  rationale={rationale}
                  ackRisk={ackRisk}
                  validating={validating}
                  onReviewerChange={setReviewer}
                  onRationaleChange={setRationale}
                  onAckChange={setAckRisk}
                  onDecision={handleDecision}
                  onExportReport={handleExportReport}
                />
              </div>
            </>
          )}

          {/* SECTION: CONTRACTS */}
          {section === "contracts" && (
            <ContractsCatalogPanel
              realCases={realCases}
              demoCases={demoCases}
              activeCaseId={activeRun?.case_id}
              loading={loading}
              onSelectReal={(id) => runRealCase(id, true)}
              onSelectSynthetic={(id) => runDemoCase(id, true)}
              onOpenCompare={() => setShowCustomModal(true)}
            />
          )}

          {/* SECTION: SCHEMAS */}
          {section === "schemas" && activeRun && <SchemaDiffPanel run={activeRun} defaultShowRaw={true} />}

          {/* SECTION: LINEAGE */}
          {section === "lineage" && activeRun?.lineage_graph && (
            <LineageGraphView graph={activeRun.lineage_graph} />
          )}

          {/* SECTION: COMPATIBILITY */}
          {section === "compatibility" && activeRun?.compatibility_report && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <SchemaDiffPanel run={activeRun} />
              <div className="panel">
                <div className="panel-header">
                  <div className="panel-title-wrap">
                    <ShieldCheck size={16} />
                    <h2 className="panel-title">Deterministic Rule Trace</h2>
                  </div>
                </div>
                <pre className="code-block">
                  {activeRun.compatibility_report.rule_trace.join("\n") || "No rules triggered."}
                </pre>
              </div>
            </div>
          )}

          {/* SECTION: RISK */}
          {section === "risk" && activeRun && <RiskPanel run={activeRun} />}

          {/* SECTION: EXPERIMENTS */}
          {section === "experiments" && <MlMetricsPanel />}

          {/* SECTION: REPORTS */}
          {section === "reports" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              {activeRun && (
                <ValidationAndReviewPanel
                  run={activeRun}
                  reviewer={reviewer}
                  rationale={rationale}
                  ackRisk={ackRisk}
                  validating={validating}
                  onReviewerChange={setReviewer}
                  onRationaleChange={setRationale}
                  onAckChange={setAckRisk}
                  onDecision={handleDecision}
                  onExportReport={handleExportReport}
                />
              )}
              <AuditPanel activeRunId={activeRun?.run_id} />
            </div>
          )}
        </main>
      </div>

      {showCustomModal && (
        <CustomDiffModal onClose={() => setShowCustomModal(false)} onSubmit={handleCustomSubmit} />
      )}
    </div>
  );
};
