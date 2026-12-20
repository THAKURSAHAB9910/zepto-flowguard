import React, { useEffect, useState } from "react";
import { Code2, Eye, FileCode2, X } from "lucide-react";
import type { FieldCompatibility, PipelineRun } from "../types";
import { compatChipClass, ProvenanceChip } from "./StatusChip";

interface Props {
  run: PipelineRun;
  defaultShowRaw?: boolean;
}

export const SchemaDiffPanel: React.FC<Props> = ({ run, defaultShowRaw = false }) => {
  const [showRawSchemas, setShowRawSchemas] = useState(defaultShowRaw);
  const [selectedField, setSelectedField] = useState<FieldCompatibility | null>(null);

  useEffect(() => {
    setSelectedField(null);
    setShowRawSchemas(defaultShowRaw);
  }, [run.run_id, defaultShowRaw]);

  const report = run.compatibility_report;
  const diff = run.diff_result;
  if (!report || !diff) return null;

  return (
    <div className="panel" data-testid="schema-compatibility-panel">
      <div className="panel-header">
        <div className="panel-title-wrap">
          <FileCode2 size={16} />
          <h2 className="panel-title">Schema Diff &amp; Compatibility</h2>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <span className={compatChipClass(report.overall_classification)} data-testid="overall-verdict">
            {report.overall_classification}
          </span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setShowRawSchemas((prev) => !prev)}
            title="Toggle raw v1 and v2 schema source comparison"
          >
            <Code2 size={13} />
            {showRawSchemas ? "Hide Source" : "Compare Source"}
          </button>
        </div>
      </div>

      <div className="meta-strip">
        <div className="meta-item">
          <span className="meta-label">Contract</span>
          <span className="meta-val">{run.contract_name}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Format</span>
          <span className="meta-val">{run.format}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Added</span>
          <span className="meta-val">{diff.added_count}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Removed</span>
          <span className="meta-val">{diff.removed_count}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Modified</span>
          <span className="meta-val">{diff.modified_count}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Renamed</span>
          <span className="meta-val">{diff.renamed_count}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Backward</span>
          <span className="meta-val">
            {report.backward_compatible === null ? "UNCERTAIN" : report.backward_compatible ? "YES" : "NO"}
          </span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Forward</span>
          <span className="meta-val">
            {report.forward_compatible === null ? "UNCERTAIN" : report.forward_compatible ? "YES" : "NO"}
          </span>
        </div>
      </div>

      {showRawSchemas && (
        <div className="schema-split" style={{ marginBottom: 12 }}>
          <div>
            <div className="meta-label" style={{ marginBottom: 4 }}>v1 Source</div>
            <pre className="code-block">{run.v1_source}</pre>
          </div>
          <div>
            <div className="meta-label" style={{ marginBottom: 4 }}>v2 Source</div>
            <pre className="code-block">{run.v2_source}</pre>
          </div>
        </div>
      )}

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Field</th>
              <th>Verdict</th>
              <th>Rule &amp; Rationale</th>
              <th>Downstream</th>
              <th>Provenance</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {report.field_results.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ color: "var(--text-secondary)" }}>
                  No changed fields detected between v1 and v2.
                </td>
              </tr>
            ) : (
              report.field_results.map((fr) => {
                const fd = diff.field_diffs.find((d) => d.field_path === fr.field_path);
                const isSelected = selectedField?.field_path === fr.field_path;
                return (
                  <tr key={fr.field_path} className={isSelected ? "row-selected" : ""}>
                    <td className="mono" style={{ fontWeight: 600 }}>
                      {fr.field_path}
                      {fd && (
                        <div style={{ fontSize: 10.5, fontWeight: 400, color: "var(--text-secondary)", marginTop: 2 }}>
                          {fd.change_kinds.join(", ")}
                        </div>
                      )}
                    </td>
                    <td>
                      <span className={compatChipClass(fr.classification)}>
                        {fr.classification}
                      </span>
                    </td>
                    <td>
                      <div className="mono" style={{ fontSize: 11, color: "var(--purple-deep)", fontWeight: 600 }}>
                        {fr.rule_id}
                      </div>
                      <div style={{ fontSize: 12, color: "var(--charcoal)" }}>{fr.rationale}</div>
                    </td>
                    <td className="mono" style={{ fontSize: 11 }}>
                      {fr.impacted_consumers.length === 0 && fr.impacted_tables.length === 0 ? (
                        <span style={{ color: "var(--text-secondary)" }}>—</span>
                      ) : (
                        <>
                          {fr.impacted_consumers.map((c) => (
                            <div key={c}>svc:{c}</div>
                          ))}
                          {fr.impacted_tables.map((t) => (
                            <div key={t}>tbl:{t}</div>
                          ))}
                        </>
                      )}
                    </td>
                    <td>
                      <ProvenanceChip value={fr.lineage_provenance} />
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        title="Inspect field evidence snippets"
                        onClick={() => setSelectedField(isSelected ? null : fr)}
                      >
                        <Eye size={12} />
                        {fr.evidence.length}
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {selectedField && (
        <div className="evidence-box">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
            <strong className="mono" style={{ fontSize: 12, color: "var(--purple-deep)" }}>
              Evidence · {selectedField.field_path}
            </strong>
            <button type="button" className="btn btn-icon btn-sm" onClick={() => setSelectedField(null)} title="Close">
              <X size={13} />
            </button>
          </div>
          {selectedField.evidence.length === 0 ? (
            <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
              No static file snippet anchored for this field.
            </div>
          ) : (
            selectedField.evidence.slice(0, 3).map((ev, i) => (
              <div key={i} style={{ marginTop: 6 }}>
                <div className="mono" style={{ fontSize: 11, color: "var(--purple-deep)", marginBottom: 3 }}>
                  {ev.file_path}:L{ev.line_start}–L{ev.line_end} · {ev.rule}
                </div>
                <pre className="code-block" style={{ maxHeight: 140 }}>
                  {ev.snippet}
                </pre>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
