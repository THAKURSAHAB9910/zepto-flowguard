import React from "react";
import { CheckCircle2, Download, ShieldCheck, XCircle } from "lucide-react";
import type { PipelineRun } from "../types";

interface Props {
  run: PipelineRun;
  reviewer: string;
  rationale: string;
  ackRisk: boolean;
  validating: boolean;
  onReviewerChange: (val: string) => void;
  onRationaleChange: (val: string) => void;
  onAckChange: (val: boolean) => void;
  onDecision: (approved: boolean) => void;
  onExportReport: () => void;
}

export const ValidationAndReviewPanel: React.FC<Props> = ({
  run,
  reviewer,
  rationale,
  ackRisk,
  validating,
  onReviewerChange,
  onRationaleChange,
  onAckChange,
  onDecision,
  onExportReport,
}) => {
  return (
    <div className="panel" data-testid="approval-validation-panel">
      <div className="panel-header">
        <div className="panel-title-wrap">
          <ShieldCheck size={16} />
          <h2 className="panel-title">Review &amp; Validation</h2>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span
            className={`chip ${
              run.approval.status === "APPROVED"
                ? "chip-success"
                : run.approval.status === "REJECTED"
                  ? "chip-error"
                  : "chip-purple"
            }`}
          >
            GATE: {run.approval.status}
          </span>
          {run.explanation?.migration_patches && run.explanation.migration_patches.length > 0 && (
            <details style={{ marginTop: 6 }}>
              <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: 12, color: "var(--purple-deep)" }}>
                Reviewable Consumer Migration Patches ({run.explanation.migration_patches.length}) ·{" "}
                {run.explanation.provider || "deterministic_fallback"}
              </summary>
              <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 8 }}>
                {run.explanation.migration_patches.map((mp, idx) => (
                  <div key={idx} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 8 }}>
                    <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                      {mp.target_file} — {mp.description}
                    </div>
                    <pre className="code-block" style={{ maxHeight: 130 }}>{mp.patch_diff}</pre>
                    <pre className="code-block" style={{ maxHeight: 100, marginTop: 4 }}>{mp.test_stub}</pre>
                  </div>
                ))}
              </div>
            </details>
          )}

          {run.report_markdown && (
            <button type="button" className="btn btn-sm" onClick={onExportReport} title="Export Markdown report">
              <Download size={13} />
              Export
            </button>
          )}
        </div>
      </div>

      {run.current_state === "APPROVE" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
            Paused at <strong>APPROVE</strong>. Bounded validation executes only after explicit reviewer approval.
          </div>
          <div>
            <div className="meta-label" style={{ marginBottom: 4 }}>Reviewer</div>
            <input
              className="field-input"
              value={reviewer}
              onChange={(e) => onReviewerChange(e.target.value)}
            />
          </div>
          <div>
            <div className="meta-label" style={{ marginBottom: 4 }}>Rationale</div>
            <textarea
              className="field-textarea"
              rows={2}
              value={rationale}
              onChange={(e) => onRationaleChange(e.target.value)}
            />
          </div>
          <label
            style={{
              fontSize: 12,
              display: "flex",
              alignItems: "center",
              gap: 7,
              cursor: "pointer",
              color: "var(--charcoal)",
            }}
          >
            <input
              type="checkbox"
              checked={ackRisk}
              onChange={(e) => onAckChange(e.target.checked)}
            />
            Acknowledge compatibility verdict and lineage boundaries
          </label>
          <div style={{ display: "flex", gap: 8, marginTop: 2, flexWrap: "wrap" }}>
            <button
              type="button"
              data-testid="btn-approve-validate"
              className="btn btn-primary"
              disabled={validating}
              onClick={() => onDecision(true)}
            >
              <CheckCircle2 size={14} />
              {validating ? "Validating…" : "Validate"}
            </button>
            <button
              type="button"
              data-testid="btn-reject"
              className="btn btn-danger"
              disabled={validating}
              onClick={() => onDecision(false)}
            >
              <XCircle size={14} />
              Reject
            </button>
          </div>
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="meta-strip" style={{ marginBottom: 0 }}>
            <div className="meta-item">
              <span className="meta-label">Decision</span>
              <span className="meta-val">{run.approval.status}</span>
            </div>
            <div className="meta-item">
              <span className="meta-label">Reviewer</span>
              <span className="meta-val">{run.approval.reviewer || "—"}</span>
            </div>
            {run.validation.executed && (
              <div className="meta-item">
                <span className="meta-label">Result</span>
                <span className="meta-val">
                  {run.validation.overall_passed ? "PASSED" : "FAILED"} (exit {run.validation.exit_code})
                </span>
              </div>
            )}
          </div>

          {run.validation.executed && (
            <>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Check</th>
                      <th>Status</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {run.validation.checks.map((c, idx) => (
                      <tr key={idx}>
                        <td className="mono" style={{ fontSize: 11 }}>{c.name}</td>
                        <td>
                          <span
                            className={`chip ${
                              c.passed ? "chip-success" : c.blocking === false ? "chip-warning" : "chip-error"
                            }`}
                          >
                            {c.passed ? "PASS" : c.blocking === false ? "INFO" : "FAIL"}
                          </span>
                        </td>
                        <td style={{ fontSize: 11.5 }}>{c.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {run.validation.stdout && (
                <div>
                  <div className="meta-label" style={{ marginBottom: 4 }}>
                    Pytest Output ({run.validation.duration_ms}ms)
                  </div>
                  <pre className="code-block" style={{ maxHeight: 165 }}>
                    {run.validation.stdout}
                  </pre>
                </div>
              )}
            </>
          )}

          {run.explanation?.migration_patches && run.explanation.migration_patches.length > 0 && (
            <details style={{ marginTop: 6 }}>
              <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: 12, color: "var(--purple-deep)" }}>
                Reviewable Consumer Migration Patches ({run.explanation.migration_patches.length}) ·{" "}
                {run.explanation.provider || "deterministic_fallback"}
              </summary>
              <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 8 }}>
                {run.explanation.migration_patches.map((mp, idx) => (
                  <div key={idx} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 8 }}>
                    <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                      {mp.target_file} — {mp.description}
                    </div>
                    <pre className="code-block" style={{ maxHeight: 130 }}>{mp.patch_diff}</pre>
                    <pre className="code-block" style={{ maxHeight: 100, marginTop: 4 }}>{mp.test_stub}</pre>
                  </div>
                ))}
              </div>
            </details>
          )}

          {run.report_markdown && (
            <details>
              <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: 12, color: "var(--purple-deep)" }}>
                View Markdown Report ({run.run_id})
              </summary>
              <pre className="code-block" style={{ marginTop: 8, whiteSpace: "pre-wrap" }}>
                {run.report_markdown}
              </pre>
            </details>
          )}
        </div>
      )}
    </div>
  );
};
