import React, { useMemo, useState } from "react";
import { Database, GitCompareArrows, Play, Search } from "lucide-react";
import type { DemoCase, RealBenchmarkRecord } from "../types";
import { compatChipClass } from "./StatusChip";

interface Props {
  realCases: RealBenchmarkRecord[];
  demoCases: DemoCase[];
  activeCaseId?: string | null;
  loading: boolean;
  onSelectReal: (id: string) => void;
  onSelectSynthetic: (id: string) => void;
  onOpenCompare: () => void;
}

export const ContractsCatalogPanel: React.FC<Props> = ({
  realCases,
  demoCases,
  activeCaseId,
  loading,
  onSelectReal,
  onSelectSynthetic,
  onOpenCompare,
}) => {
  const [repoFilter, setRepoFilter] = useState("ALL");
  const [query, setQuery] = useState("");

  const repos = useMemo(
    () => ["ALL", ...Array.from(new Set(realCases.map((r) => r.repo_key))).sort()],
    [realCases]
  );

  const filteredReal = useMemo(() => {
    const q = query.trim().toLowerCase();
    return realCases.filter((r) => {
      if (repoFilter !== "ALL" && r.repo_key !== repoFilter) return false;
      if (!q) return true;
      return (
        r.title.toLowerCase().includes(q) ||
        r.contract_name.toLowerCase().includes(q) ||
        r.repo_key.toLowerCase().includes(q) ||
        r.deterministic_compatibility.overall.toLowerCase().includes(q)
      );
    });
  }, [realCases, repoFilter, query]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="panel">
        <div className="panel-header">
          <div className="panel-title-wrap">
            <Database size={16} />
            <h2 className="panel-title">Real Public OSS Contract Transitions ({realCases.length})</h2>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
              <Search size={13} style={{ position: "absolute", left: 9, color: "var(--text-secondary)" }} />
              <input
                className="field-input"
                style={{ paddingLeft: 28, width: 210 }}
                placeholder="Filter schema or verdict…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <select
              className="field-select"
              value={repoFilter}
              onChange={(e) => setRepoFilter(e.target.value)}
              aria-label="Filter by repository"
            >
              {repos.map((rp) => (
                <option key={rp} value={rp}>
                  {rp === "ALL" ? "All Repositories" : rp}
                </option>
              ))}
            </select>
            <button type="button" className="btn btn-primary" onClick={onOpenCompare}>
              <GitCompareArrows size={14} />
              Compare
            </button>
          </div>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Repository</th>
                <th>Contract / Transition</th>
                <th>Revisions</th>
                <th>Format</th>
                <th>Verdict</th>
                <th>Label Quality</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {filteredReal.map((rc) => (
                <tr key={rc.id} className={activeCaseId === rc.id ? "row-selected" : ""}>
                  <td className="mono" style={{ fontSize: 11.5, fontWeight: 600 }}>
                    {rc.repo_key}
                    <div style={{ fontSize: 10.5, fontWeight: 400, color: "var(--text-secondary)" }}>{rc.license}</div>
                  </td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{rc.title}</div>
                    <div className="mono" style={{ fontSize: 11, color: "var(--text-secondary)" }}>{rc.contract_name}</div>
                  </td>
                  <td className="mono" style={{ fontSize: 11 }}>
                    {rc.commit_v1} → {rc.commit_v2}
                  </td>
                  <td className="mono" style={{ fontSize: 11 }}>{rc.format}</td>
                  <td>
                    <span className={compatChipClass(rc.deterministic_compatibility.overall)}>
                      {rc.deterministic_compatibility.overall}
                    </span>
                  </td>
                  <td className="mono" style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                    {rc.label_quality}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={loading}
                      onClick={() => onSelectReal(rc.id)}
                    >
                      <Play size={12} />
                      Run
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div className="panel-title-wrap">
            <Database size={16} />
            <h2 className="panel-title">Quarantined Synthetic Quick-Commerce Scenarios ({demoCases.length})</h2>
          </div>
          <span className="chip chip-warning">SYNTHETIC ONLY</span>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Domain</th>
                <th>Scenario</th>
                <th>Format</th>
                <th>Expected Behavior</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {demoCases.map((dc) => (
                <tr key={dc.id} className={activeCaseId === dc.id ? "row-selected" : ""}>
                  <td className="mono" style={{ fontWeight: 600 }}>{dc.contract_name}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{dc.title}</div>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{dc.description}</div>
                  </td>
                  <td className="mono" style={{ fontSize: 11 }}>{dc.format}</td>
                  <td style={{ fontSize: 12 }}>{dc.expected_behavior}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={loading}
                      onClick={() => onSelectSynthetic(dc.id)}
                    >
                      <Play size={12} />
                      Run
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
