import React, { useEffect, useState } from "react";
import { History } from "lucide-react";
import { fetchAuditEvents } from "../api";
import type { AuditEvent } from "../types";

interface Props {
  activeRunId?: string;
}

export const AuditPanel: React.FC<Props> = ({ activeRunId }) => {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [filterRunOnly, setFilterRunOnly] = useState(false);

  useEffect(() => {
    fetchAuditEvents(filterRunOnly ? activeRunId : undefined).then(setEvents).catch(() => {});
  }, [activeRunId, filterRunOnly]);

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-title-wrap">
          <History size={16} />
          <h2 className="panel-title">Immutable Audit Trail (SQLite + JSONL)</h2>
        </div>
        {activeRunId && (
          <label
            style={{
              fontSize: 12,
              display: "flex",
              gap: 6,
              alignItems: "center",
              cursor: "pointer",
              color: "var(--text-secondary)",
            }}
          >
            <input
              type="checkbox"
              checked={filterRunOnly}
              onChange={(e) => setFilterRunOnly(e.target.checked)}
            />
            Filter active run ({activeRunId})
          </label>
        )}
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Timestamp (UTC)</th>
              <th>Run ID</th>
              <th>Transition</th>
              <th>Actor</th>
              <th>Message</th>
            </tr>
          </thead>
          <tbody>
            {events.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ color: "var(--text-secondary)" }}>
                  No audit events recorded yet.
                </td>
              </tr>
            ) : (
              events.map((ev) => (
                <tr key={ev.event_id}>
                  <td className="mono" style={{ fontSize: 11 }}>{ev.timestamp.replace("T", " ").slice(0, 19)}</td>
                  <td className="mono" style={{ fontSize: 11, color: "var(--purple-deep)" }}>{ev.run_id}</td>
                  <td className="mono" style={{ fontSize: 11 }}>
                    {ev.from_state ? `${ev.from_state} → ` : ""}
                    <strong>{ev.to_state}</strong>
                  </td>
                  <td className="mono" style={{ fontSize: 11 }}>{ev.actor}</td>
                  <td>{ev.message}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
