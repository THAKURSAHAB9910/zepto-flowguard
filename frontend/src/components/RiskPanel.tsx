import React from "react";
import { Activity, AlertTriangle, ShieldAlert } from "lucide-react";
import type { PipelineRun } from "../types";
import { riskChipClass } from "./StatusChip";

interface Props {
  run: PipelineRun;
}

export const RiskPanel: React.FC<Props> = ({ run }) => {
  const risk = run.risk_prediction;
  if (!risk) return null;
  const isReal = run.data_origin === "REAL_OSS";

  return (
    <div className="panel" data-testid="ml-risk-panel">
      <div className="panel-header">
        <div className="panel-title-wrap">
          <Activity size={16} />
          <h2 className="panel-title">ML Risk Score (Experimental)</h2>
        </div>
        <span className={riskChipClass(risk.risk_band)}>
          {risk.gated || risk.risk_band === "GATED"
            ? "PHASE 9 GATED"
            : `${risk.risk_band} · ${(risk.failure_probability * 100).toFixed(1)}%`}
        </span>
      </div>

      <div className="notice-banner notice-warning">
        <ShieldAlert size={14} style={{ flexShrink: 0, marginTop: 2 }} />
        <div>{risk.disclaimer}</div>
      </div>

      <div className="meta-strip">
        <div className="meta-item">
          <span className="meta-label">Prior Model</span>
          <span className="meta-val">{risk.model_name}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Phase 9 Gate</span>
          <span className="meta-val">{isReal ? "GATED (n=10 < 50)" : "SYNTHETIC_ONLY"}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Pre-Validation</span>
          <span className="meta-val">{risk.pre_validation_only ? "YES" : "NO"}</span>
        </div>
      </div>

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Pre-Validation Feature</th>
              <th>Value</th>
              <th>Model Weight</th>
              <th>Signal</th>
            </tr>
          </thead>
          <tbody>
            {risk.top_contributors.map((fc) => (
              <tr key={fc.feature}>
                <td className="mono" style={{ fontSize: 11.5 }}>{fc.feature}</td>
                <td className="mono">{fc.value}</td>
                <td className="mono">{fc.importance}</td>
                <td className="mono" style={{ color: "var(--purple-deep)", fontWeight: 600 }}>
                  {fc.signal_score}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {run.explanation && run.explanation.uncertainty_notes.length > 0 && (
        <div style={{ marginTop: 10 }}>
          {run.explanation.uncertainty_notes.map((note, idx) => (
            <div key={idx} className="notice-banner notice-lavender" style={{ marginBottom: 6 }}>
              <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>{note}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
