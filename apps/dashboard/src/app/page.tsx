"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  XCircle,
} from "lucide-react";

import {
  checkServicesHealth,
  fetchIncidents,
  fetchReport,
  fetchStats,
  investigateAllOpen,
  replayDetectionStream,
  resetDemoData,
  runInvestigation,
  submitDecision,
  triggerMockStream,
} from "@/lib/api";
import type { Incident, InvestigationReport, Severity, SocStats } from "@/lib/types";

const SEVERITY_BADGE: Record<Severity, string> = {
  critical: "bg-red-500/20 text-red-300 border-red-500/40",
  high: "bg-orange-500/20 text-orange-300 border-orange-500/40",
  medium: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  low: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
};

const STATUS_FILTERS = ["all", "open", "awaiting_approval", "resolved", "dismissed"] as const;

export default function SocWorkbenchPage() {
  const [stats, setStats] = useState<SocStats | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [notes, setNotes] = useState("");
  const [health, setHealth] = useState({ agentOnline: false, detectionOnline: false });
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedIncident = incidents.find((i) => i.incident_id === selectedId) ?? null;

  const refreshAll = useCallback(async () => {
    try {
      setErrorMsg(null);
      const [h, s, list] = await Promise.all([
        checkServicesHealth(),
        fetchStats(),
        fetchIncidents(statusFilter),
      ]);
      setHealth(h);
      setStats(s);
      setIncidents(list);
      setSelectedId((prev) => {
        if (prev && list.some((i) => i.incident_id === prev)) return prev;
        return list[0]?.incident_id ?? null;
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to connect to Agent API");
    }
  }, [statusFilter]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    if (!selectedId) {
      setReport(null);
      return;
    }
    let cancelled = false;
    fetchReport(selectedId)
      .then((rep) => {
        if (!cancelled) setReport(rep);
      })
      .catch(() => {
        if (!cancelled) setReport(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, incidents]);

  async function handleAction(label: string, fn: () => Promise<void>) {
    setBusyAction(label);
    setErrorMsg(null);
    try {
      await fn();
      await refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusyAction(null);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      {/* Header */}
      <header className="mb-6 flex flex-col gap-4 border-b border-slate-800 pb-5 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="h-7 w-7 text-cyan-400" />
            <h1 className="text-2xl font-bold tracking-tight text-white">
              Agentic SOC Copilot
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            ML intrusion detection, LangGraph investigation traces, and human-in-the-loop triage.
          </p>
          <div className="mt-2.5 flex flex-wrap gap-2 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 ${
                health.agentOnline
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-red-500/40 bg-red-500/10 text-red-300"
              }`}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-current" />
              Agent API (:8000) {health.agentOnline ? "Online" : "Offline"}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 ${
                health.detectionOnline
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/40 bg-amber-500/10 text-amber-300"
              }`}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-current" />
              Detection ML (:8001) {health.detectionOnline ? "Online" : "Offline"}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            disabled={busyAction !== null || !health.detectionOnline}
            onClick={() =>
              handleAction("replay", async () => {
                await replayDetectionStream();
                await investigateAllOpen();
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Cpu className="h-4 w-4" />
            {busyAction === "replay" ? "Running ML + Agent..." : "Replay ML Stream & Triage"}
          </button>

          <button
            disabled={busyAction !== null}
            onClick={() =>
              handleAction("mock", async () => {
                await triggerMockStream();
                await investigateAllOpen();
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {busyAction === "mock" ? "Ingesting..." : "Ingest Mock Batch"}
          </button>

          <button
            disabled={busyAction !== null}
            onClick={() => handleAction("refresh", refreshAll)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>

          <button
            disabled={busyAction !== null}
            onClick={() =>
              handleAction("reset", async () => {
                await resetDemoData();
                setReport(null);
                setNotes("");
              })
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-900/50 bg-red-950/30 px-3 py-2 text-xs font-medium text-red-300 hover:bg-red-950/60"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
        </div>
      </header>

      {errorMsg && (
        <div className="mb-5 rounded-lg border border-red-500/40 bg-red-950/40 px-4 py-3 text-sm text-red-200">
          {errorMsg}
        </div>
      )}

      {/* KPI Row */}
      <section className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <KpiCard
          label="Incidents / Raw Alerts"
          value={stats ? `${stats.total_incidents} / ${stats.total_alerts}` : "—"}
          sub="Alert fatigue compression"
        />
        <KpiCard
          label="Awaiting Approval"
          value={stats ? String(stats.awaiting_approval_count) : "—"}
          sub="HITL analyst queue"
        />
        <KpiCard
          label="Unknown Triage"
          value={stats ? String(stats.unknown_triage_count) : "—"}
          sub="Low-confidence routing"
        />
        <KpiCard
          label="False Positives Caught"
          value={stats ? String(stats.likely_false_positives) : "—"}
          sub="Filtered by LangGraph"
        />
      </section>

      {/* Main Split Workbench */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Incident Queue */}
        <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 lg:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
              Incident Queue
            </h2>
            <span className="text-xs text-slate-500">{incidents.length} shown</span>
          </div>

          <div className="mb-4 flex flex-wrap gap-1.5">
            {STATUS_FILTERS.map((f) => (
              <button
                key={f}
                onClick={() => setStatusFilter(f)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize transition ${
                  statusFilter === f
                    ? "bg-cyan-500/20 text-cyan-300 ring-1 ring-cyan-500/40"
                    : "bg-slate-800/80 text-slate-400 hover:text-slate-200"
                }`}
              >
                {f.replace("_", " ")}
              </button>
            ))}
          </div>

          <div className="space-y-2.5">
            {incidents.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-800 p-8 text-center text-sm text-slate-500">
                No incidents yet. Click <strong>Replay ML Stream &amp; Triage</strong> or{" "}
                <strong>Ingest Mock Batch</strong> above.
              </div>
            ) : (
              incidents.map((inc) => {
                const active = inc.incident_id === selectedId;
                return (
                  <button
                    key={inc.incident_id}
                    onClick={() => setSelectedId(inc.incident_id)}
                    className={`w-full rounded-lg border p-3.5 text-left transition ${
                      active
                        ? "border-cyan-500/60 bg-slate-800/90"
                        : "border-slate-800 bg-slate-950/50 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-sm font-semibold text-white">
                        {inc.src_ip}
                      </span>
                      <span
                        className={`rounded border px-2 py-0.5 text-[11px] font-semibold uppercase ${
                          SEVERITY_BADGE[inc.contextual_severity]
                        }`}
                      >
                        {inc.contextual_severity}
                      </span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                      <span>{inc.attack_classes.join(", ")}</span>
                      <span>•</span>
                      <span>{inc.alert_count} alert(s)</span>
                      <span>•</span>
                      <span>min conf {(inc.min_confidence * 100).toFixed(0)}%</span>
                    </div>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                        {inc.status.replace("_", " ")}
                      </span>
                      {inc.requires_unknown_triage && (
                        <span className="rounded bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-300">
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

        {/* Right: Incident Inspector & Report */}
        <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 lg:col-span-7">
          {!selectedIncident ? (
            <div className="flex h-full min-h-[320px] items-center justify-center text-sm text-slate-500">
              Select an incident from the queue to inspect alerts, AI trace, and approval actions.
            </div>
          ) : (
            <div className="space-y-6">
              {/* Incident Header */}
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-mono text-lg font-bold text-white">
                      {selectedIncident.src_ip}
                    </h2>
                    <span className="font-mono text-xs text-slate-500">
                      {selectedIncident.incident_id}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">
                    Targets: {selectedIncident.target_ips.join(", ")} • MITRE:{" "}
                    {selectedIncident.mitre_techniques.join(", ") || "None"}
                  </p>
                </div>

                {!report && (
                  <button
                    disabled={busyAction !== null}
                    onClick={() =>
                      handleAction("investigate", async () => {
                        const rep = await runInvestigation(selectedIncident.incident_id);
                        setReport(rep);
                      })
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-400 disabled:opacity-50"
                  >
                    <Activity className="h-3.5 w-3.5" />
                    {busyAction === "investigate"
                      ? "Investigating..."
                      : "Run LangGraph Investigation"}
                  </button>
                )}
              </div>

              {/* Investigation Report */}
              {report && (
                <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="h-4 w-4 text-cyan-400" />
                      <h3 className="text-sm font-semibold text-white">
                        LangGraph Investigation Report
                      </h3>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                        mode: {report.analysis_mode}
                      </span>
                      {report.is_likely_false_positive ? (
                        <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-emerald-300">
                          Likely False Positive
                        </span>
                      ) : (
                        <span className="rounded bg-red-500/20 px-2 py-0.5 text-red-300">
                          Actionable Threat
                        </span>
                      )}
                    </div>
                  </div>

                  <p className="text-sm leading-relaxed text-slate-200">{report.summary}</p>

                  {/* Threat Intel */}
                  <div>
                    <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Threat Intelligence
                    </h4>
                    <div className="space-y-1.5">
                      {report.threat_intel_findings.map((f, idx) => (
                        <div
                          key={`${f.indicator}-${idx}`}
                          className="flex items-start justify-between gap-3 rounded border border-slate-800 bg-slate-900/70 px-3 py-2 text-xs"
                        >
                          <div>
                            <span className="font-mono font-semibold text-slate-200">
                              {f.indicator}
                            </span>{" "}
                            <span className="text-slate-400">— {f.summary}</span>
                          </div>
                          <span className="shrink-0 rounded bg-slate-800 px-2 py-0.5 uppercase text-slate-300">
                            {f.reputation}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Recommended Actions */}
                  <div>
                    <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Recommended Actions
                    </h4>
                    <ul className="list-inside list-disc space-y-1 text-xs text-slate-300">
                      {report.recommended_actions.map((act) => (
                        <li key={act}>{act}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Execution Trace */}
                  <div>
                    <h4 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                      <Terminal className="h-3.5 w-3.5" />
                      Agent Execution Trace
                    </h4>
                    <div className="space-y-1.5">
                      {report.trace.map((step, idx) => (
                        <div
                          key={`${step.node}-${idx}`}
                          className="rounded border border-slate-800/80 bg-slate-900/50 px-3 py-1.5 text-xs"
                        >
                          <span className="font-mono font-semibold text-cyan-300">
                            {idx + 1}. {step.node}
                          </span>
                          <p className="mt-0.5 text-slate-400">{step.summary}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* Human Approval Gate */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-white">
                  <AlertTriangle className="h-4 w-4 text-amber-400" />
                  Human-in-the-Loop Approval Gate
                </h3>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional analyst review notes..."
                  className="mb-3 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={busyAction !== null}
                    onClick={() =>
                      handleAction("approve", async () => {
                        await submitDecision(selectedIncident.incident_id, "approve", notes);
                        setNotes("");
                      })
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Approve &amp; Resolve
                  </button>
                  <button
                    disabled={busyAction !== null}
                    onClick={() =>
                      handleAction("reject", async () => {
                        await submitDecision(selectedIncident.incident_id, "reject", notes);
                        setNotes("");
                      })
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700 disabled:opacity-50"
                  >
                    <XCircle className="h-4 w-4" />
                    Dismiss as False Positive
                  </button>
                </div>
              </div>

              {/* Correlated Raw Alerts */}
              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Correlated Alerts ({selectedIncident.alerts.length})
                </h3>
                <div className="overflow-x-auto rounded-lg border border-slate-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-950 text-slate-400">
                      <tr>
                        <th className="px-3 py-2">Target</th>
                        <th className="px-3 py-2">Class</th>
                        <th className="px-3 py-2">MITRE</th>
                        <th className="px-3 py-2">Confidence</th>
                        <th className="px-3 py-2">Source</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/80">
                      {selectedIncident.alerts.map((a) => (
                        <tr key={a.alert_id} className="bg-slate-900/40">
                          <td className="px-3 py-2 font-mono text-slate-200">
                            {a.dst_ip}:{a.dst_port}
                          </td>
                          <td className="px-3 py-2 text-slate-200">{a.attack_class}</td>
                          <td className="px-3 py-2 font-mono text-slate-400">
                            {a.mitre_technique ?? "—"}
                          </td>
                          <td className="px-3 py-2 text-slate-300">
                            {(a.confidence * 100).toFixed(1)}%
                          </td>
                          <td className="px-3 py-2 text-slate-400">{a.source_system}</td>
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

function KpiCard({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <p className="text-xs font-medium text-slate-400">{label}</p>
      <p className="mt-1 text-2xl font-bold text-white">{value}</p>
      <p className="mt-0.5 text-[11px] text-slate-500">{sub}</p>
    </div>
  );
}
