"use client";

import { Activity, CheckCircle2, ShieldCheck, Terminal, XCircle } from "lucide-react";

import { KpiStrip } from "@/components/KpiStrip";
import type { Incident, InvestigationReport, Severity, SocStats } from "@/lib/types";

const SEVERITY_PILL: Record<Severity, string> = {
  critical: "border-red-500/35 bg-red-500/15 text-red-300",
  high: "border-orange-500/35 bg-orange-500/15 text-orange-300",
  medium: "border-amber-500/35 bg-amber-500/15 text-amber-300",
  low: "border-emerald-500/35 bg-emerald-500/15 text-emerald-300",
};

const STATUS_FILTERS = ["all", "open", "awaiting_approval", "resolved", "dismissed"] as const;

interface WorkbenchViewProps {
  stats: SocStats | null;
  incidents: Incident[];
  selectedIncident: Incident | null;
  report: InvestigationReport | null;
  statusFilter: string;
  notes: string;
  busyAction: string | null;
  onSelectFilter: (filter: string) => void;
  onSelectIncident: (id: string) => void;
  onNotesChange: (value: string) => void;
  onInvestigate: (id: string) => void;
  onDecision: (id: string, decision: "approve" | "reject") => void;
}

export function WorkbenchView({
  stats,
  incidents,
  selectedIncident,
  report,
  statusFilter,
  notes,
  busyAction,
  onSelectFilter,
  onSelectIncident,
  onNotesChange,
  onInvestigate,
  onDecision,
}: WorkbenchViewProps) {
  const compressionSub =
    stats && stats.total_alerts > 0
      ? `${Math.round((1 - stats.total_incidents / stats.total_alerts) * 100)}% noise reduced`
      : "correlation active";

  return (
    <div>
      <KpiStrip
        items={[
          {
            label: "Incident Clusters",
            value: stats ? `${stats.total_incidents}` : "—",
            sub: stats ? `from ${stats.total_alerts} alerts (${compressionSub})` : "waiting stream",
            subTone: "emerald",
          },
          {
            label: "Awaiting Approval",
            value: stats ? `${stats.awaiting_approval_count}` : "—",
            sub: "HITL gate enforced",
            subTone: "indigo",
          },
          {
            label: "Unknown Triage",
            value: stats ? `${stats.unknown_triage_count}` : "—",
            sub: "conf < 60% routed",
            subTone: "violet",
          },
          {
            label: "False Positives Filtered",
            value: stats ? `${stats.likely_false_positives}` : "—",
            sub: `${stats ? stats.resolved_count + stats.dismissed_count : 0} closed`,
            subTone: "muted",
          },
        ]}
      />

      <div className="mx-auto grid max-w-[1440px] grid-cols-1 gap-5 px-4 py-5 sm:px-6 lg:grid-cols-12">
        {/* Left: Incident Queue */}
        <section className="rounded-lg border border-[#212534] bg-[#12151e] lg:col-span-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#212534] px-4 py-3">
            <div className="flex flex-wrap items-center gap-1">
              <span className="mr-1.5 font-mono text-[11px] uppercase tracking-wider text-slate-500">
                Queue:
              </span>
              {STATUS_FILTERS.map((f) => (
                <button
                  key={f}
                  onClick={() => onSelectFilter(f)}
                  className={`rounded px-2 py-1 text-[11px] font-medium capitalize transition ${
                    statusFilter === f
                      ? "bg-[#222738] text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {f.replace("_", " ")}
                </button>
              ))}
            </div>
            <span className="font-mono text-[11px] text-slate-500">{incidents.length} items</span>
          </div>

          <div className="divide-y divide-[#1c202e]">
            {incidents.length === 0 ? (
              <div className="px-4 py-12 text-center text-xs text-slate-500">
                No incidents in queue. Click <span className="text-slate-300">Replay ML Stream</span>{" "}
                or <span className="text-slate-300">Inject Burst</span> in the top bar.
              </div>
            ) : (
              incidents.map((inc) => {
                const active = selectedIncident?.incident_id === inc.incident_id;
                return (
                  <button
                    key={inc.incident_id}
                    onClick={() => onSelectIncident(inc.incident_id)}
                    className={`w-full px-4 py-3 text-left transition ${
                      active ? "bg-[#191d2b]" : "hover:bg-[#151924]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-white">
                          {inc.src_ip}
                        </span>
                        <span className="font-mono text-[11px] text-slate-500">
                          {inc.incident_id.toUpperCase()}
                        </span>
                      </div>
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                          SEVERITY_PILL[inc.contextual_severity]
                        }`}
                      >
                        {inc.contextual_severity}
                      </span>
                    </div>

                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                      <span className="text-slate-300">{inc.attack_classes.join(", ")}</span>
                      <span className="text-slate-600">•</span>
                      <span className="font-mono text-[11px]">{inc.alert_count} alerts</span>
                      <span className="text-slate-600">•</span>
                      <span className="font-mono text-[11px] text-emerald-400">
                        {(inc.min_confidence * 100).toFixed(1)}% min conf
                      </span>
                    </div>

                    <div className="mt-2 flex items-center gap-1.5">
                      <span className="rounded border border-[#272c3d] bg-[#171b26] px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-300">
                        {inc.status.replace("_", " ")}
                      </span>
                      {inc.requires_unknown_triage && (
                        <span className="rounded border border-purple-500/35 bg-purple-500/15 px-1.5 py-0.5 font-mono text-[10px] uppercase text-purple-300">
                          Unknown Triage
                        </span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </section>

        {/* Right: Inspector */}
        <section className="rounded-lg border border-[#212534] bg-[#12151e] lg:col-span-7">
          {!selectedIncident ? (
            <div className="flex min-h-[360px] items-center justify-center px-6 text-xs text-slate-500">
              Select an incident from the queue to inspect AI investigation traces and approve containment.
            </div>
          ) : (
            <div className="divide-y divide-[#212534]">
              {/* Incident Header */}
              <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <span className="font-mono text-base font-semibold text-white">
                      {selectedIncident.src_ip}
                    </span>
                    <span className="rounded border border-indigo-500/30 bg-indigo-500/15 px-2 py-0.5 font-mono text-[11px] text-indigo-300">
                      {selectedIncident.incident_id.toUpperCase()}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-[11px] text-slate-400">
                    Targets: {selectedIncident.target_ips.join(", ")} • MITRE:{" "}
                    {selectedIncident.mitre_techniques.join(", ") || "Unmapped"}
                  </p>
                </div>

                {!report && (
                  <button
                    disabled={busyAction !== null}
                    onClick={() => onInvestigate(selectedIncident.incident_id)}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#5b6af0] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#4c5ce0] disabled:opacity-50"
                  >
                    <Activity className="h-3.5 w-3.5" />
                    {busyAction === "investigate" ? "Investigating..." : "Run LangGraph Triage"}
                  </button>
                )}
              </div>

              {/* Investigation Report */}
              {report && (
                <div className="space-y-4 px-5 py-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="h-4 w-4 text-emerald-400" />
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                        LangGraph Investigation Report
                      </span>
                    </div>
                    <div className="flex items-center gap-2 font-mono text-[11px]">
                      <span className="rounded border border-[#2a3042] bg-[#171b26] px-2 py-0.5 uppercase text-slate-300">
                        {report.analysis_mode}
                      </span>
                      {report.is_likely_false_positive ? (
                        <span className="rounded border border-emerald-500/35 bg-emerald-500/15 px-2 py-0.5 uppercase text-emerald-300">
                          FP-AUTO CANDIDATE
                        </span>
                      ) : (
                        <span className="rounded border border-red-500/35 bg-red-500/15 px-2 py-0.5 uppercase text-red-300">
                          ACTIONABLE THREAT
                        </span>
                      )}
                    </div>
                  </div>

                  <p className="text-sm leading-relaxed text-slate-200">{report.summary}</p>

                  {/* Threat Intel */}
                  <div className="space-y-1.5">
                    <h4 className="font-mono text-[11px] uppercase tracking-wider text-slate-500">
                      Threat Intelligence
                    </h4>
                    {report.threat_intel_findings.map((f, idx) => (
                      <div
                        key={`${f.indicator}-${idx}`}
                        className="flex items-center justify-between gap-3 rounded border border-[#1f2433] bg-[#0e1118] px-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <span className="font-mono font-medium text-slate-200">
                            {f.indicator}
                          </span>
                          <span className="ml-2 text-slate-400">{f.summary}</span>
                        </div>
                        <span className="shrink-0 rounded border border-[#2a3042] bg-[#171b26] px-2 py-0.5 font-mono text-[10px] uppercase text-slate-300">
                          {f.reputation}
                        </span>
                      </div>
                    ))}
                  </div>

                  {/* Recommended Actions */}
                  <div>
                    <h4 className="mb-1.5 font-mono text-[11px] uppercase tracking-wider text-slate-500">
                      Recommended Playbook Actions
                    </h4>
                    <ul className="space-y-1 text-xs text-slate-300">
                      {report.recommended_actions.map((act) => (
                        <li key={act} className="flex items-start gap-2">
                          <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-[#7c8aff]" />
                          <span>{act}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Execution Trace */}
                  <div>
                    <h4 className="mb-1.5 flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-slate-500">
                      <Terminal className="h-3 w-3" />
                      LangGraph Execution Trace
                    </h4>
                    <div className="divide-y divide-[#1d2230] rounded border border-[#1f2433] bg-[#0e1118]">
                      {report.trace.map((step, idx) => (
                        <div key={`${step.node}-${idx}`} className="px-3 py-2 text-xs">
                          <span className="font-mono font-medium text-[#8b98ff]">
                            0{idx + 1} · {step.node}
                          </span>
                          <p className="mt-0.5 text-slate-400">{step.summary}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* HITL Gate */}
              <div className="space-y-3 px-5 py-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                    Human-in-the-Loop Approval Gate
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    Writes to Immutable Ledger
                  </span>
                </div>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => onNotesChange(e.target.value)}
                  placeholder="Add analyst justification note before approval or dismissal..."
                  className="w-full rounded-md border border-[#252a3b] bg-[#0c0f16] px-3 py-2 text-xs text-slate-200 placeholder-slate-500 focus:border-[#5b6af0] focus:outline-none"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={busyAction !== null}
                    onClick={() => onDecision(selectedIncident.incident_id, "approve")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-medium text-emerald-300 transition hover:bg-emerald-500/25 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Approve Containment
                  </button>
                  <button
                    disabled={busyAction !== null}
                    onClick={() => onDecision(selectedIncident.incident_id, "reject")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#2b3042] bg-[#171b26] px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-[#1f2433] disabled:opacity-50"
                  >
                    <XCircle className="h-3.5 w-3.5 text-slate-400" />
                    Dismiss False Positive
                  </button>
                </div>
              </div>

              {/* Correlated Raw Alerts */}
              <div className="px-5 py-4">
                <h4 className="mb-2 font-mono text-[11px] uppercase tracking-wider text-slate-500">
                  Correlated Raw Alerts ({selectedIncident.alerts.length})
                </h4>
                <div className="overflow-x-auto rounded border border-[#1f2433]">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[#1f2433] bg-[#0e1118] font-mono text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Target : Port</th>
                        <th className="px-3 py-2">Classification</th>
                        <th className="px-3 py-2">MITRE</th>
                        <th className="px-3 py-2">Confidence</th>
                        <th className="px-3 py-2">Source</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1a1e2b]">
                      {selectedIncident.alerts.map((a) => (
                        <tr key={a.alert_id} className="hover:bg-[#151924]">
                          <td className="px-3 py-2 font-mono text-slate-200">
                            {a.dst_ip}:{a.dst_port}
                          </td>
                          <td className="px-3 py-2 text-slate-300">{a.attack_class}</td>
                          <td className="px-3 py-2 font-mono text-slate-400">
                            {a.mitre_technique ?? "—"}
                          </td>
                          <td className="px-3 py-2 font-mono text-emerald-400 tabular-nums">
                            {(a.confidence * 100).toFixed(1)}%
                          </td>
                          <td className="px-3 py-2 font-mono text-[11px] text-slate-400">
                            {a.source_system}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
