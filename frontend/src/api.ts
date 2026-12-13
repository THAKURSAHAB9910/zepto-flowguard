import type { AuditEvent, DemoCase, MlMetricsResponse, PipelineRun, RealBenchmarkBundle, RealEvalReport } from "./types";

const API_BASE = "/api";

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${url}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = await resp.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      detail = await resp.text();
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export function fetchDemoCases(): Promise<{ demo_cases: DemoCase[] }> {
  return jsonFetch("/demo-cases");
}

export function fetchRuns(): Promise<PipelineRun[]> {
  return jsonFetch("/runs");
}

export function fetchRealCases(): Promise<RealBenchmarkBundle> {
  return jsonFetch("/real-cases");
}

export function fetchRealEvaluation(): Promise<RealEvalReport> {
  return jsonFetch("/ml/real-evaluation");
}

export function createRun(payload: {
  case_id?: string;
  real_case_id?: string;
  contract_name?: string;
  format?: string;
  schema_name?: string;
  v1_text?: string;
  v2_text?: string;
  rename_map?: Record<string, string>;
}): Promise<PipelineRun> {
  return jsonFetch("/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitApproval(
  runId: string,
  payload: {
    approved: boolean;
    reviewer: string;
    rationale: string;
    acknowledged_risks: boolean;
    fallback_payload?: {
      case_id?: string;
      real_case_id?: string;
      contract_name?: string;
      format?: string;
      schema_name?: string;
      v1_text?: string;
      v2_text?: string;
      rename_map?: Record<string, string>;
    };
  }
): Promise<PipelineRun> {
  return jsonFetch(`/runs/${encodeURIComponent(runId)}/approve`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchMlMetrics(): Promise<MlMetricsResponse> {
  return jsonFetch("/ml/metrics");
}

export function fetchAuditEvents(runId?: string): Promise<AuditEvent[]> {
  const q = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
  return jsonFetch(`/audit${q}`);
}
