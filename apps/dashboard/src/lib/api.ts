import type {
  ApprovalDecision,
  Incident,
  InvestigationReport,
  SocStats,
} from "./types";

const CONFIGURED_AGENT_URL =
  process.env.NEXT_PUBLIC_AGENT_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";
const CONFIGURED_DETECTION_URL =
  process.env.NEXT_PUBLIC_DETECTION_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8001";

const AGENT_API = "/api/agent";
const DETECTION_API = "/api/detection";

export const AGENT_TARGET_LABEL = CONFIGURED_AGENT_URL.includes("onrender.com")
  ? "Render"
  : ":8000";
export const DETECTION_TARGET_LABEL = CONFIGURED_DETECTION_URL.includes("onrender.com")
  ? "Render"
  : ":8001";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function probeHealth(url: string): Promise<boolean> {
  try {
    const res = await fetch(url, { cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

export function checkAgentHealth(): Promise<boolean> {
  return probeHealth(`${AGENT_API}/health`);
}

export function checkDetectionHealth(): Promise<boolean> {
  return probeHealth(`${DETECTION_API}/health`);
}

export async function checkServicesHealth(): Promise<{
  agentOnline: boolean;
  detectionOnline: boolean;
}> {
  const [agentOk, detectionOk] = await Promise.all([
    checkAgentHealth(),
    checkDetectionHealth(),
  ]);
  return { agentOnline: agentOk, detectionOnline: detectionOk };
}

export function fetchStats(): Promise<SocStats> {
  return requestJson<SocStats>(`${AGENT_API}/stats`);
}

export function fetchIncidents(status?: string): Promise<Incident[]> {
  const qs = status && status !== "all" ? `?status=${encodeURIComponent(status)}` : "";
  return requestJson<Incident[]>(`${AGENT_API}/incidents${qs}`);
}

export function fetchAuditLog(): Promise<ApprovalDecision[]> {
  return requestJson<ApprovalDecision[]>(`${AGENT_API}/audit`);
}

export async function fetchReport(incidentId: string): Promise<InvestigationReport | null> {
  const res = await fetch(`${AGENT_API}/incidents/${incidentId}/report`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Failed to fetch report: ${res.status}`);
  return (await res.json()) as InvestigationReport;
}

export function runInvestigation(incidentId: string): Promise<InvestigationReport> {
  return requestJson<InvestigationReport>(`${AGENT_API}/incidents/${incidentId}/investigate`, {
    method: "POST",
  });
}

export function investigateAllOpen(): Promise<InvestigationReport[]> {
  return requestJson<InvestigationReport[]>(`${AGENT_API}/incidents/investigate-all`, {
    method: "POST",
  });
}

export function triggerMockStream(): Promise<{ ingested_alerts: number; total_incidents: number }> {
  return requestJson(`${AGENT_API}/alerts/mock`, { method: "POST" });
}

export function replayDetectionStream(): Promise<{ scored_flows: number; forwarded_count: number }> {
  return requestJson(`${DETECTION_API}/replay?forward_to_agent=true`, { method: "POST" });
}

export function submitDecision(
  incidentId: string,
  decision: "approve" | "reject",
  notes: string,
): Promise<Incident> {
  return requestJson<Incident>(`${AGENT_API}/incidents/${incidentId}/decision`, {
    method: "POST",
    body: JSON.stringify({
      analyst_id: "tanishk@soc.local",
      decision,
      notes,
    }),
  });
}

export function resetDemoData(): Promise<void> {
  return requestJson<void>(`${AGENT_API}/incidents/reset`, { method: "POST" });
}
