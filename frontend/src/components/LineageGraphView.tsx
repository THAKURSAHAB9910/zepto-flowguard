import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, GitBranch, X } from "lucide-react";
import type { EvidenceSnippet, LineageEdge, LineageGraph, LineageNode, ProvenanceStatus } from "../types";
import { ProvenanceChip } from "./StatusChip";

const LAYER_ORDER = [
  "Producer",
  "Contract",
  "Field",
  "Consumer",
  "Transformation",
  "DownstreamTable",
  "Test",
];

interface Props {
  graph: LineageGraph;
}

function edgeStroke(prov: ProvenanceStatus): { color: string; dash?: string } {
  if (prov === "CONFIRMED") return { color: "#7045D8" };
  if (prov === "INFERRED") return { color: "#E6A23C", dash: "6 4" };
  return { color: "#817B8D", dash: "3 4" };
}

export const LineageGraphView: React.FC<Props> = ({ graph }) => {
  const [showOnlyChangedFields, setShowOnlyChangedFields] = useState(true);
  const [selectedEvidence, setSelectedEvidence] = useState<{
    title: string;
    provenance: ProvenanceStatus;
    evidence: EvidenceSnippet[];
  } | null>(null);

  useEffect(() => {
    setSelectedEvidence(null);
  }, [graph]);

  const { visibleNodes, visibleEdges, positions, svgWidth, svgHeight } = useMemo(() => {
    const hiddenFieldIds = new Set<string>();
    if (showOnlyChangedFields) {
      for (const n of graph.nodes) {
        if (n.layer === "Field" && !n.metadata?.changed) {
          hiddenFieldIds.add(n.id);
        }
      }
    }

    const vNodes = graph.nodes.filter((n) => !hiddenFieldIds.has(n.id));
    const vNodeIds = new Set(vNodes.map((n) => n.id));
    const vEdges = graph.edges.filter((e) => vNodeIds.has(e.source) && vNodeIds.has(e.target));

    const byLayer = new Map<string, LineageNode[]>();
    for (const l of LAYER_ORDER) byLayer.set(l, []);
    for (const n of vNodes) {
      const bucket = byLayer.get(n.layer) || [];
      bucket.push(n);
      byLayer.set(n.layer, bucket);
    }

    const activeLayers = LAYER_ORDER.filter((l) => (byLayer.get(l)?.length || 0) > 0);
    const colWidth = 188;
    const nodeWidth = 154;
    const nodeHeight = 42;
    const rowGap = 60;
    const maxRows = Math.max(1, ...activeLayers.map((l) => byLayer.get(l)?.length || 0));
    const width = Math.max(680, activeLayers.length * colWidth + 28);
    const height = Math.max(250, maxRows * rowGap + 72);

    const pos = new Map<string, { x: number; y: number; w: number; h: number }>();
    activeLayers.forEach((layer, colIdx) => {
      const colNodes = byLayer.get(layer) || [];
      const colSpan = colNodes.length * rowGap;
      const topOffset = 44 + Math.max(0, (height - 58 - colSpan) / 2);
      colNodes.forEach((n, rIdx) => {
        pos.set(n.id, {
          x: 16 + colIdx * colWidth,
          y: topOffset + rIdx * rowGap,
          w: nodeWidth,
          h: nodeHeight,
        });
      });
    });

    return { visibleNodes: vNodes, visibleEdges: vEdges, positions: pos, svgWidth: width, svgHeight: height };
  }, [graph, showOnlyChangedFields]);

  const handleSelectNode = (n: LineageNode) => {
    setSelectedEvidence({
      title: `${n.layer}: ${n.label}`,
      provenance: n.provenance,
      evidence: n.evidence,
    });
  };

  const handleSelectEdge = (e: LineageEdge) => {
    setSelectedEvidence({
      title: `${e.source} —[${e.relation}]→ ${e.target}`,
      provenance: e.provenance,
      evidence: e.evidence,
    });
  };

  return (
    <div className="panel" data-testid="lineage-graph-panel">
      <div className="panel-header">
        <div className="panel-title-wrap">
          <GitBranch size={16} />
          <h2 className="panel-title">Producer–Consumer Lineage</h2>
        </div>
        <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
          <span className="chip chip-purple">CONFIRMED {graph.confirmed_edge_count}</span>
          <span className="chip chip-warning">INFERRED {graph.inferred_edge_count}</span>
          <span className="chip chip-neutral">UNKNOWN {graph.unknown_edge_count}</span>
          <label
            style={{
              fontSize: 11.5,
              color: "var(--text-secondary)",
              display: "flex",
              alignItems: "center",
              gap: 5,
              cursor: "pointer",
              marginLeft: 4,
            }}
          >
            <input
              type="checkbox"
              checked={showOnlyChangedFields}
              onChange={(e) => setShowOnlyChangedFields(e.target.checked)}
            />
            Changed only
          </label>
        </div>
      </div>

      <div className="meta-strip">
        <div className="meta-item">
          <span className="meta-label">Scope</span>
          <span className="meta-val">{graph.repo_scope === "real" ? "REAL OSS" : "SYNTHETIC"}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Consumers</span>
          <span className="meta-val">{graph.affected_consumers.length}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Tables</span>
          <span className="meta-val">{graph.affected_tables.length}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Tests</span>
          <span className="meta-val">{graph.affected_tests.length}</span>
        </div>
        <div className="meta-item">
          <span className="meta-label">Depth</span>
          <span className="meta-val">{graph.lineage_depth}</span>
        </div>
      </div>

      {graph.lineage_limitation && (
        <div className="notice-banner notice-warning" data-testid="lineage-limitation-banner">
          <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Boundary:</strong> {graph.lineage_limitation}
          </div>
        </div>
      )}

      <div className="lineage-canvas">
        <svg width={svgWidth} height={svgHeight} role="img" aria-label="Contract field lineage DAG">
          <defs>
            <marker id="arrow-confirmed" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
              <polygon points="0 0, 8 3, 0 6" fill="#7045D8" />
            </marker>
            <marker id="arrow-inferred" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
              <polygon points="0 0, 8 3, 0 6" fill="#E6A23C" />
            </marker>
            <marker id="arrow-unknown" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
              <polygon points="0 0, 8 3, 0 6" fill="#817B8D" />
            </marker>
          </defs>

          {LAYER_ORDER.filter((l) => visibleNodes.some((n) => n.layer === l)).map((layer) => {
            const firstNode = visibleNodes.find((n) => n.layer === layer);
            const p = firstNode ? positions.get(firstNode.id) : null;
            if (!p) return null;
            return (
              <text
                key={layer}
                x={p.x + p.w / 2}
                y={22}
                textAnchor="middle"
                fontSize="10"
                fontWeight="700"
                fill="#817B8D"
                style={{ textTransform: "uppercase", letterSpacing: "0.06em" }}
              >
                {layer}
              </text>
            );
          })}

          {visibleEdges.map((edge) => {
            const src = positions.get(edge.source);
            const dst = positions.get(edge.target);
            if (!src || !dst) return null;
            const x1 = src.x + src.w;
            const y1 = src.y + src.h / 2;
            const x2 = dst.x;
            const y2 = dst.y + dst.h / 2;
            const mx = (x1 + x2) / 2;
            const st = edgeStroke(edge.provenance);
            const markerId =
              edge.provenance === "CONFIRMED"
                ? "url(#arrow-confirmed)"
                : edge.provenance === "INFERRED"
                  ? "url(#arrow-inferred)"
                  : "url(#arrow-unknown)";
            return (
              <path
                key={edge.id}
                d={`M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`}
                fill="none"
                stroke={st.color}
                strokeWidth={edge.provenance === "CONFIRMED" ? 2 : 1.7}
                strokeDasharray={st.dash}
                markerEnd={markerId}
                style={{ cursor: "pointer" }}
                onClick={() => handleSelectEdge(edge)}
              >
                <title>{`${edge.relation} (${edge.provenance}) — Click for file evidence`}</title>
              </path>
            );
          })}

          {visibleNodes.map((node) => {
            const p = positions.get(node.id);
            if (!p) return null;
            const isChanged = Boolean(node.metadata?.changed);
            const fill =
              node.provenance === "UNKNOWN"
                ? "#F4F2F8"
                : node.provenance === "INFERRED"
                  ? "#FEF6E7"
                  : isChanged
                    ? "#F0EAFE"
                    : "#FFFFFF";
            const stroke =
              node.provenance === "UNKNOWN"
                ? "#B7B2C4"
                : node.provenance === "INFERRED"
                  ? "#E6A23C"
                  : isChanged
                    ? "#7045D8"
                    : "#A58AEF";
            const shortLabel = node.label.length > 20 ? `${node.label.slice(0, 18)}…` : node.label;
            return (
              <g
                key={node.id}
                transform={`translate(${p.x}, ${p.y})`}
                style={{ cursor: "pointer" }}
                onClick={() => handleSelectNode(node)}
              >
                <rect
                  width={p.w}
                  height={p.h}
                  rx={7}
                  fill={fill}
                  stroke={stroke}
                  strokeWidth={isChanged ? 2 : 1.3}
                />
                <text x={9} y={17} fontSize="11" fontWeight="600" fill="#272333" fontFamily="monospace">
                  {shortLabel}
                </text>
                <text x={9} y={32} fontSize="9.5" fill={isChanged ? "#5933BC" : "#817B8D"} fontWeight="600">
                  {node.provenance}
                  {isChanged ? " · CHANGED" : ""}
                </text>
                <title>{`${node.layer}: ${node.label} (${node.provenance})`}</title>
              </g>
            );
          })}
        </svg>
      </div>

      {selectedEvidence ? (
        <div className="evidence-box" data-testid="evidence-drawer">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
            <strong className="mono" style={{ fontSize: 12, color: "var(--purple-deep)" }}>
              {selectedEvidence.title}
            </strong>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <ProvenanceChip value={selectedEvidence.provenance} />
              <button
                type="button"
                className="btn btn-icon btn-sm"
                onClick={() => setSelectedEvidence(null)}
                title="Close evidence"
              >
                <X size={13} />
              </button>
            </div>
          </div>
          {selectedEvidence.evidence.length === 0 ? (
            <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
              No static file snippet anchored for this edge/node.
            </div>
          ) : (
            selectedEvidence.evidence.slice(0, 3).map((ev, idx) => (
              <div key={idx} style={{ marginTop: 6 }}>
                <div className="mono" style={{ fontSize: 11, color: "var(--purple-deep)", marginBottom: 3 }}>
                  {ev.file_path} (L{ev.line_start}–L{ev.line_end}) · {ev.rule}
                </div>
                <pre className="code-block" style={{ maxHeight: 150 }}>
                  {ev.snippet}
                </pre>
              </div>
            ))
          )}
        </div>
      ) : (
        <div style={{ marginTop: 8, fontSize: 12, color: "var(--text-secondary)" }}>
          Click any node or edge to inspect repository source evidence.
        </div>
      )}
    </div>
  );
};
