import React from "react";
import { Workflow } from "lucide-react";
import type { WorkflowState } from "../types";

const PIPELINE_STEPS: WorkflowState[] = [
  "INSPECT",
  "PARSE",
  "DIFF",
  "TRACE",
  "CLASSIFY",
  "SCORE",
  "EXPLAIN",
  "APPROVE",
  "VALIDATE",
  "REPORT",
];

interface Props {
  currentState: WorkflowState;
  stepCount: number;
  maxSteps: number;
}

export const StateStepper: React.FC<Props> = ({ currentState, stepCount, maxSteps }) => {
  const currentIdx = PIPELINE_STEPS.indexOf(currentState);
  const isRejected = currentState === "REJECTED";
  const isFailed = currentState === "FAILED";

  return (
    <div className="panel" data-testid="state-machine-panel" style={{ padding: "10px 14px" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          flexWrap: "wrap",
          marginBottom: 8,
        }}
      >
        <div className="panel-title-wrap">
          <Workflow size={15} />
          <span className="panel-title">Pipeline State</span>
        </div>
        <span className="chip chip-purple">
          {currentState} · {stepCount}/{maxSteps}
        </span>
      </div>
      <div className="stepper-row">
        {PIPELINE_STEPS.map((st, idx) => {
          let cls = "step-pill";
          if (isRejected && st === "APPROVE") {
            cls += " rejected";
          } else if (currentState === st) {
            cls += " current";
          } else if (currentIdx > idx || (isRejected && idx < 7)) {
            cls += " done";
          }
          return (
            <React.Fragment key={st}>
              <div className={cls}>{st}</div>
              {idx < PIPELINE_STEPS.length - 1 && (
                <span style={{ color: "var(--text-secondary)", fontSize: 11 }}>→</span>
              )}
            </React.Fragment>
          );
        })}
        {(isRejected || isFailed) && (
          <>
            <span style={{ color: "var(--text-secondary)", fontSize: 11 }}>→</span>
            <div className="step-pill rejected">{currentState}</div>
          </>
        )}
      </div>
    </div>
  );
};
