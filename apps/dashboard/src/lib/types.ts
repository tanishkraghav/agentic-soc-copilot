export type Severity = "low" | "medium" | "high" | "critical";
export type IncidentStatus =
  | "open"
  | "investigating"
  | "awaiting_approval"
  | "resolved"
  | "dismissed";

export interface AlertEvent {
  alert_id: string;
  timestamp: string;
  src_ip: string;
  dst_ip: string;
  dst_port: number;
  protocol: string;
  attack_class: string;
  mitre_technique: string | null;
  severity: Severity;
  confidence: number;
  source_system: string;
}

export interface Incident {
  incident_id: string;
  created_at: string;
  updated_at: string;
  src_ip: string;
  target_ips: string[];
  attack_classes: string[];
  mitre_techniques: string[];
  alert_count: number;
  min_confidence: number;
  avg_confidence: number;
  requires_unknown_triage: boolean;
  base_severity: Severity;
  contextual_severity: Severity;
  status: IncidentStatus;
  alerts: AlertEvent[];
}

export interface ThreatIntelFinding {
  indicator: string;
  indicator_type: "ip" | "hash" | "domain";
  reputation: "clean" | "suspicious" | "malicious" | "unknown";
  source: string;
  summary: string;
}

export interface InvestigationTraceStep {
  node: string;
  summary: string;
  recorded_at: string;
}

export interface InvestigationReport {
  incident_id: string;
  generated_at: string;
  summary: string;
  contextual_severity: Severity;
  is_likely_false_positive: boolean;
  analysis_mode: "llm" | "heuristic";
  threat_intel_findings: ThreatIntelFinding[];
  mitre_techniques: string[];
  recommended_actions: string[];
  trace: InvestigationTraceStep[];
  requires_human_approval: boolean;
}

export interface ApprovalDecision {
  incident_id: string;
  analyst_id: string;
  decision: "approve" | "reject";
  notes: string;
  decided_at: string;
}

export interface SocStats {
  total_incidents: number;
  total_alerts: number;
  open_count: number;
  awaiting_approval_count: number;
  resolved_count: number;
  dismissed_count: number;
  unknown_triage_count: number;
  likely_false_positives: number;
  llm_report_count: number;
  heuristic_report_count: number;
}
