import React, { useState } from "react";
import { GitCompareArrows, X } from "lucide-react";

interface Props {
  onClose: () => void;
  onSubmit: (payload: {
    contract_name: string;
    format: string;
    v1_text: string;
    v2_text: string;
    rename_map: Record<string, string>;
  }) => Promise<void>;
}

const DEFAULT_V1 = `{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SyntheticDeliveryAssignmentEvent",
  "type": "object",
  "additionalProperties": false,
  "required": ["assignment_id", "order_id", "dark_store_id", "rider_id", "eta_seconds", "assigned_at"],
  "properties": {
    "assignment_id": { "type": "string" },
    "order_id": { "type": "string" },
    "dark_store_id": { "type": "string" },
    "rider_id": { "type": "string" },
    "eta_seconds": { "type": "integer", "minimum": 60, "maximum": 3600 },
    "batch_sequence": { "type": ["integer", "null"], "default": null },
    "assigned_at": { "type": "string" }
  }
}`;

const DEFAULT_V2 = `{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SyntheticDeliveryAssignmentEvent",
  "type": "object",
  "additionalProperties": false,
  "required": ["assignment_id", "order_id", "dark_store_id", "rider_id", "eta_seconds", "assigned_at"],
  "properties": {
    "assignment_id": { "type": "string" },
    "order_id": { "type": "string" },
    "dark_store_id": { "type": "string" },
    "rider_id": { "type": "string" },
    "eta_seconds": { "type": "integer", "minimum": 60, "maximum": 3600 },
    "drop_sequence_idx": { "type": ["integer", "null"], "default": null },
    "assigned_at": { "type": "string" }
  }
}`;

export const CustomDiffModal: React.FC<Props> = ({ onClose, onSubmit }) => {
  const [contractName, setContractName] = useState("delivery_assignment");
  const [format, setFormat] = useState("json_schema");
  const [v1Text, setV1Text] = useState(DEFAULT_V1);
  const [v2Text, setV2Text] = useState(DEFAULT_V2);
  const [renameText, setRenameText] = useState('{"batch_sequence": "drop_sequence_idx"}');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    let renameMap: Record<string, string> = {};
    try {
      renameMap = renameText.trim() ? JSON.parse(renameText) : {};
    } catch {
      setError('Rename map must be a valid JSON object, e.g. {"old_field": "new_field"}.');
      return;
    }
    setBusy(true);
    try {
      await onSubmit({
        contract_name: contractName.trim(),
        format,
        v1_text: v1Text,
        v2_text: v2Text,
        rename_map: renameMap,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(39, 35, 51, 0.36)",
        display: "grid",
        placeItems: "center",
        zIndex: 40,
        padding: 16,
      }}
    >
      <div
        className="panel"
        style={{ width: "min(960px, 100%)", maxHeight: "92vh", overflowY: "auto", boxShadow: "var(--shadow-md)" }}
      >
        <div className="panel-header">
          <div className="panel-title-wrap">
            <GitCompareArrows size={16} />
            <h2 className="panel-title">Compare Custom Schemas &amp; Explicit Renames</h2>
          </div>
          <button type="button" className="btn btn-icon btn-sm" onClick={onClose} title="Close modal">
            <X size={14} />
          </button>
        </div>
        <form onSubmit={handleRun} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {error && <div className="notice-banner notice-error">{error}</div>}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10 }}>
            <div>
              <div className="meta-label" style={{ marginBottom: 4 }}>Contract Domain</div>
              <input
                className="field-input mono"
                value={contractName}
                onChange={(e) => setContractName(e.target.value)}
                required
              />
            </div>
            <div>
              <div className="meta-label" style={{ marginBottom: 4 }}>Format</div>
              <select className="field-select" style={{ width: "100%" }} value={format} onChange={(e) => setFormat(e.target.value)}>
                <option value="json_schema">JSON Schema</option>
                <option value="openapi">OpenAPI 3.x (YAML/JSON)</option>
                <option value="avro">Avro (.avsc Record)</option>
              </select>
            </div>
            <div>
              <div className="meta-label" style={{ marginBottom: 4 }}>Rename Map (JSON)</div>
              <input
                className="field-input mono"
                value={renameText}
                onChange={(e) => setRenameText(e.target.value)}
              />
            </div>
          </div>
          <div className="schema-split">
            <div>
              <div className="meta-label" style={{ marginBottom: 4 }}>v1 Schema</div>
              <textarea
                className="field-textarea"
                rows={13}
                value={v1Text}
                onChange={(e) => setV1Text(e.target.value)}
              />
            </div>
            <div>
              <div className="meta-label" style={{ marginBottom: 4 }}>v2 Schema</div>
              <textarea
                className="field-textarea"
                rows={13}
                value={v2Text}
                onChange={(e) => setV2Text(e.target.value)}
              />
            </div>
          </div>
          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <GitCompareArrows size={14} />
              {busy ? "Analyzing…" : "Compare"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
