"use client";

import { useMemo, useState } from "react";

import { KpiStrip } from "@/components/KpiStrip";
import { DETECTION_TARGET_LABEL } from "@/lib/api";
import type { AlertEvent, Incident, SocStats } from "@/lib/types";

type StreamFilter = "all" | "unknown" | "clustered" | "suppressed";

interface FlattenedAlertRow {
  alert: AlertEvent;
  incidentId: string;
  routingKind: "unknown" | "clustered" | "suppressed";
  routingLabel: string;
}

interface MlStreamViewProps {
  stats: SocStats | null;
  incidents: Incident[];
  detectionOnline: boolean;
  onOpenIncident: (incidentId: string) => void;
}

function formatUtcTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toISOString().slice(11, 23);
}

export function MlStreamView({
  stats,
  incidents,
  detectionOnline,
  onOpenIncident,
}: MlStreamViewProps) {
  const [filter, setFilter] = useState<StreamFilter>("all");

  const rows = useMemo<FlattenedAlertRow[]>(() => {
    const out: FlattenedAlertRow[] = [];
    for (const inc of incidents) {
      for (const alert of inc.alerts) {
        const isUnknown =
          alert.confidence < 0.6 || alert.attack_class.trim().toLowerCase() === "unknown";
        const isSuppressed =
          alert.attack_class.trim().toUpperCase() === "BENIGN" || inc.status === "dismissed";

        const routingKind: FlattenedAlertRow["routingKind"] = isUnknown
          ? "unknown"
          : isSuppressed
            ? "suppressed"
            : "clustered";

        const shortInc = inc.incident_id.toUpperCase();
        const routingLabel =
          routingKind === "unknown"
            ? `UNKNOWN · ${shortInc}`
            : routingKind === "suppressed"
              ? "SUPPRESSED · FP-AUTO"
              : `CLUSTERED · ${shortInc}`;

        out.push({
          alert,
          incidentId: inc.incident_id,
          routingKind,
          routingLabel,
        });
      }
    }
    return out.sort(
      (a, b) => new Date(b.alert.timestamp).getTime() - new Date(a.alert.timestamp).getTime(),
    );
  }, [incidents]);

  const filteredRows = useMemo(() => {
    if (filter === "all") return rows;
    return rows.filter((r) => r.routingKind === filter);
  }, [rows, filter]);

  const unknownCount = rows.filter((r) => r.routingKind === "unknown").length;
  const unknownPct = rows.length > 0 ? ((unknownCount / rows.length) * 100).toFixed(1) : "0.0";

  const totalReports = (stats?.llm_report_count ?? 0) + (stats?.heuristic_report_count ?? 0);
  const llmPct =
    totalReports > 0 ? Math.round(((stats?.llm_report_count ?? 0) / totalReports) * 100) : 0;
  const heurPct = totalReports > 0 ? 100 - llmPct : 100;

  return (
    <div>
      <KpiStrip
        items={[
          {
            label: "Alert Flows Scored",
            value: `${rows.length}`,
            sub: `${incidents.length} clusters`,
            subTone: "emerald",
          },
          {
            label: "Novelty / Unknown Rate",
            value: `${unknownPct}%`,
            sub: "RandomForest prob < 0.60",
            subTone: "violet",
          },
          {
            label: "LLM vs Heuristic Ratio",
            value: totalReports > 0 ? `${llmPct}% / ${heurPct}%` : "0% / 100%",
            sub: "LangGraph routing",
            subTone: "muted",
          },
          {
            label: "Awaiting HITL Triage",
            value: `${stats?.awaiting_approval_count ?? 0}`,
            sub: "Approval queue",
            subTone: "indigo",
          },
        ]}
      />

      <div className="mx-auto max-w-[1440px] space-y-4 px-4 py-5 sm:px-6">
        {/* Stream Table Card */}
        <section className="overflow-hidden rounded-lg border border-[#212534] bg-[#12151e]">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#212534] px-4 py-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 font-mono text-[11px] uppercase tracking-wider text-slate-500">
                Stream Filter:
              </span>
              {(
                [
                  ["all", "All"],
                  ["unknown", "Unknown / Novel"],
                  ["clustered", "Clustered"],
                  ["suppressed", "Suppressed"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => setFilter(key)}
                  className={`rounded px-2.5 py-1 text-xs font-medium transition ${
                    filter === key
                      ? "bg-[#222738] text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <span className="font-mono text-[11px] font-medium text-emerald-400">
              {detectionOnline
                ? `LIVE · ${DETECTION_TARGET_LABEL}`
                : `WAKING · ${DETECTION_TARGET_LABEL}`}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#212534] bg-[#0f121a] font-mono text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Timestamp (UTC)</th>
                  <th className="px-4 py-2.5">Source IP</th>
                  <th className="px-4 py-2.5">Target : Port</th>
                  <th className="px-4 py-2.5">ML Classification</th>
                  <th className="px-4 py-2.5">Confidence</th>
                  <th className="px-4 py-2.5">Routing</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1b1f2d]">
                {filteredRows.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                      No alert flows recorded yet. Click{" "}
                      <span className="text-slate-300">Replay ML Stream</span> to score 20 flows.
                    </td>
                  </tr>
                ) : (
                  filteredRows.map(({ alert, incidentId, routingKind, routingLabel }) => (
                    <tr
                      key={alert.alert_id}
                      onClick={() => onOpenIncident(incidentId)}
                      className="cursor-pointer transition hover:bg-[#171b27]"
                    >
                      <td className="px-4 py-2.5 font-mono text-slate-400 tabular-nums">
                        {formatUtcTime(alert.timestamp)}
                      </td>
                      <td className="px-4 py-2.5 font-mono font-medium text-slate-100">
                        {alert.src_ip}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-slate-300">
                        {alert.dst_ip}:{alert.dst_port}
                      </td>
                      <td className="px-4 py-2.5 text-slate-200">{alert.attack_class}</td>
                      <td
                        className={`px-4 py-2.5 font-mono tabular-nums ${
                          alert.confidence < 0.6 ? "text-amber-300" : "text-emerald-400"
                        }`}
                      >
                        {(alert.confidence * 100).toFixed(1)}%
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`inline-block rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                            routingKind === "unknown"
                              ? "border-purple-500/35 bg-purple-500/15 text-purple-300"
                              : routingKind === "suppressed"
                                ? "border-slate-600/40 bg-slate-700/30 text-slate-300"
                                : "border-indigo-500/35 bg-indigo-500/15 text-indigo-300"
                          }`}
                        >
                          {routingLabel}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* Bottom 3 Engine Cards */}
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="rounded-lg border border-[#212534] bg-[#12151e] p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-white">Source-IP Alert Correlator</h3>
              <span className="font-mono text-[11px] font-semibold text-emerald-400">
                HEALTHY
              </span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              300s sliding window grouping by source IP and sensitive port escalation. Compressing{" "}
              <span className="font-mono text-slate-200">{rows.length}</span> raw alerts into{" "}
              <span className="font-mono text-slate-200">{incidents.length}</span> actionable
              incidents.
            </p>
          </div>

          <div className="rounded-lg border border-[#212534] bg-[#12151e] p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-white">Confidence Novelty Gate</h3>
              <span className="font-mono text-[11px] font-semibold text-purple-400">
                {unknownCount} FLAGGED
              </span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Routes predictions with <span className="font-mono text-slate-200">prob &lt; 0.60</span>{" "}
              as Unknown Triage instead of forcing a closed-set CICIDS attack label.
            </p>
          </div>

          <div className="rounded-lg border border-[#212534] bg-[#12151e] p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-white">LangGraph Triage Pipeline</h3>
              <span className="font-mono text-[11px] font-semibold text-indigo-400">
                4 NODES
              </span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Executes Threat Intel + MITRE ATT&amp;CK enrichment with automatic fallback to the
              deterministic heuristic synthesizer when no Groq API key is configured.
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
