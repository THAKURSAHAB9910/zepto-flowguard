import React, { useEffect, useState } from "react";
import { AlertTriangle, BarChart3, FlaskConical } from "lucide-react";
import { fetchMlMetrics, fetchRealEvaluation } from "../api";
import type { MlMetricsResponse, ModelMetricsRow, RealEvalReport } from "../types";

function renderSyntheticRows(rows: Record<string, ModelMetricsRow>) {
  return Object.entries(rows).map(([name, m]) => {
    const cm = m.confusion_matrix;
    const cmText = cm ? `TN=${cm[0][0]} FP=${cm[0][1]} | FN=${cm[1][0]} TP=${cm[1][1]}` : "—";
    return (
      <tr key={name}>
        <td className="mono" style={{ fontWeight: 600 }}>{name}</td>
        <td className="mono">{m.precision.toFixed(4)}</td>
        <td className="mono">{m.recall.toFixed(4)}</td>
        <td className="mono">{m.f1.toFixed(4)}</td>
        <td className="mono" style={{ fontWeight: 700, color: "var(--purple-deep)" }}>{m.pr_auc.toFixed(4)}</td>
        <td className="mono">{m.brier_score.toFixed(4)}</td>
        <td className="mono" style={{ fontSize: 11 }}>{cmText}</td>
      </tr>
    );
  });
}

export const MlMetricsPanel: React.FC = () => {
  const [realEval, setRealEval] = useState<RealEvalReport | null>(null);
  const [synthData, setSynthData] = useState<MlMetricsResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetchRealEvaluation(), fetchMlMetrics()])
      .then(([rEval, sData]) => {
        setRealEval(rEval);
        setSynthData(sData);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <div className="notice-banner notice-error">{err}</div>;
  if (!realEval || !synthData) return <div className="panel">Loading benchmark evaluation reports…</div>;

  const vc = realEval.verified_comparisons;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* SECTION 1: REAL PUBLIC OSS BENCHMARK & PHASE 9 DECISION GATE */}
      <div className="panel" data-testid="real-eval-panel">
        <div className="panel-header">
          <div className="panel-title-wrap">
            <BarChart3 size={16} />
            <h2 className="panel-title">1. Real Public OSS Benchmark &amp; Phase 9 Decision Gate</h2>
          </div>
          <span className="chip chip-warning">
            {realEval.phase_9_decision_gate.status}
          </span>
        </div>

        <div className="notice-banner notice-lavender">
          <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Policy:</strong> {realEval.benchmark_policy} —{" "}
            <strong>Authoritative Core:</strong> {realEval.phase_9_decision_gate.authoritative_core}.
          </div>
        </div>

        <div className="meta-strip">
          <div className="meta-item"><span className="meta-label">Real Transitions</span><span className="meta-val">{realEval.total_real_records}</span></div>
          <div className="meta-item"><span className="meta-label">Verified Labels</span><span className="meta-val">{realEval.verified_subset_summary.verified_sample_count}</span></div>
          <div className="meta-item"><span className="meta-label">Confirmed Failures</span><span className="meta-val">{realEval.verified_subset_summary.verified_positive_failures}</span></div>
          <div className="meta-item"><span className="meta-label">Confirmed Compatible</span><span className="meta-val">{realEval.verified_subset_summary.verified_negative_compatible}</span></div>
          <div className="meta-item"><span className="meta-label">Missing Consumer Evidence</span><span className="meta-val">{realEval.verified_subset_summary.unverified_or_missing_consumer_count}</span></div>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Method (Verified Real Outcomes, n={realEval.verified_subset_summary.verified_sample_count})</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>F1</th>
                <th>False Negatives</th>
                <th>Confusion Matrix</th>
              </tr>
            </thead>
            <tbody>
              {[
                ["Schema-Only Deterministic Check", vc.schema_only_deterministic],
                ["Compatibility-Rule Baseline", vc.compatibility_rule_baseline],
                ["Compatibility + Verified Lineage", vc.compatibility_plus_verified_lineage],
              ].map(([label, row]) => {
                const m = row as RealEvalReport["verified_comparisons"]["schema_only_deterministic"];
                const cm = m.confusion_matrix;
                return (
                  <tr key={String(label)}>
                    <td style={{ fontWeight: 600 }}>{String(label)}</td>
                    <td className="mono">{m.precision.toFixed(4)}</td>
                    <td className="mono">{m.recall.toFixed(4)}</td>
                    <td className="mono" style={{ color: "var(--purple-deep)", fontWeight: 700 }}>{m.f1.toFixed(4)}</td>
                    <td className="mono">{m.false_negatives}</td>
                    <td className="mono" style={{ fontSize: 11 }}>
                      TN={cm[0][0]} FP={cm[0][1]} | FN={cm[1][0]} TP={cm[1][1]}
                    </td>
                  </tr>
                );
              })}
              <tr>
                <td style={{ fontWeight: 600 }}>ML Risk Ranking (Supervised)</td>
                <td colSpan={5} className="mono" style={{ color: "#9C650E" }}>
                  {vc.ml_risk_ranking.status}: {vc.ml_risk_ranking.reason}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="grid-two" style={{ marginTop: 14 }}>
          <div style={{ background: "var(--bg-violet)", border: "1px solid var(--border-subtle)", borderRadius: 8, padding: 12 }}>
            <strong style={{ fontSize: 12 }}>Label Quality Breakdown (n={realEval.total_real_records} Real Records)</strong>
            <ul style={{ margin: "6px 0", paddingLeft: 18, fontSize: 12 }}>
              {Object.entries(realEval.label_quality_summary).map(([k, v]) => (
                <li key={k} className="mono">
                  {k}: <strong>{v}</strong>
                </li>
              ))}
            </ul>
            <div style={{ fontSize: 12, color: "var(--charcoal)" }}>
              <strong>Lineage Ablation:</strong> {realEval.lineage_ablation_across_all_44_records.finding}
            </div>
          </div>

          <div style={{ background: "var(--bg-violet)", border: "1px solid var(--border-subtle)", borderRadius: 8, padding: 12 }}>
            <strong style={{ fontSize: 12 }}>Telemetry Required to Unlock Real ML Evaluation</strong>
            <ul style={{ margin: "6px 0", paddingLeft: 18, fontSize: 12 }}>
              {realEval.phase_9_decision_gate.missing_evidence_for_ml.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
            <div style={{ fontSize: 12, color: "var(--charcoal)" }}>
              <strong>Error Analysis:</strong> {realEval.error_analysis.key_observation}
            </div>
          </div>
        </div>
      </div>

      {/* SECTION 2: QUARANTINED SYNTHETIC SIMULATION BENCHMARK */}
      <div className="panel" data-testid="synthetic-quarantine-panel">
        <div className="panel-header">
          <div className="panel-title-wrap">
            <FlaskConical size={16} />
            <h2 className="panel-title">2. Quarantined Synthetic Stress-Test Simulation (Non-Production)</h2>
          </div>
          <span className="chip chip-neutral">
            {synthData.quarantine_status || "SYNTHETIC_STRESS_TEST_ONLY"}
          </span>
        </div>
        <div className="notice-banner notice-error">
          <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>{synthData.quarantine_note || synthData.documentation.synthetic_label_notice}</div>
        </div>
        <div className="meta-strip">
          <div className="meta-item"><span className="meta-label">Synthetic Samples</span><span className="meta-val">{synthData.dataset_summary.total_samples}</span></div>
          <div className="meta-item"><span className="meta-label">CV Strategy</span><span className="meta-val">{synthData.dataset_summary.cv_strategy}</span></div>
          <div className="meta-item"><span className="meta-label">Selected Simulator</span><span className="meta-val">{synthData.selected_model.name}</span></div>
          <div className="meta-item"><span className="meta-label">GB Justified</span><span className="meta-val">{synthData.selected_model.gradient_boosting_justified ? "YES" : "NO"}</span></div>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Synthetic Model / Baseline</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>F1</th>
                <th>PR-AUC</th>
                <th>Brier Score</th>
                <th>Confusion Matrix</th>
              </tr>
            </thead>
            <tbody>{renderSyntheticRows(synthData.models)}</tbody>
          </table>
        </div>

        <h3 className="panel-title" style={{ marginTop: 14, marginBottom: 8 }}>Synthetic Feature Ablations</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ablation Variant</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>F1</th>
                <th>PR-AUC</th>
                <th>Brier</th>
                <th>Confusion</th>
              </tr>
            </thead>
            <tbody>{renderSyntheticRows(synthData.ablations)}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
