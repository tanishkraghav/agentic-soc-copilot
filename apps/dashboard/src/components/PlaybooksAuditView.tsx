"use client";

import type { ApprovalDecision, Incident } from "@/lib/types";

interface PlaybooksAuditViewProps {
  incidents: Incident[];
  decisions: ApprovalDecision[];
  onOpenIncident: (incidentId: string) => void;
}

function formatUtcTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toISOString().slice(11, 23);
}

export function PlaybooksAuditView({
  incidents,
  decisions,
  onOpenIncident,
}: PlaybooksAuditViewProps) {
  const incidentById = new Map(incidents.map((i) => [i.incident_id, i]));
  const approvedDecisions = decisions.filter((d) => d.decision === "approve");
  const dismissedDecisions = decisions.filter((d) => d.decision === "reject");

  const ddosApproved = approvedDecisions.filter((d) =>
    incidentById.get(d.incident_id)?.attack_classes.some((c) => c.toLowerCase().includes("ddos")),
  ).length;
  const sshApproved = approvedDecisions.filter((d) =>
    incidentById.get(d.incident_id)?.attack_classes.some((c) => c.toLowerCase().includes("ssh")),
  ).length;
  const portIsolations = approvedDecisions.length - ddosApproved - sshApproved;

  const playbooks = [
    {
      name: "Edge IP Rate-Limit / Block",
      badge: "ACTIVE",
      badgeStyle: "border-emerald-500/35 bg-emerald-500/10 text-emerald-300",
      desc: "Pushes perimeter rate-limit or /32 source IP block rules upon analyst approval (MITRE T1498).",
      footer: `${ddosApproved} executions · 0 failures`,
    },
    {
      name: "SSH Auth & Bastion Hardening",
      badge: "ACTIVE",
      badgeStyle: "border-emerald-500/35 bg-emerald-500/10 text-emerald-300",
      desc: "Locks brute-forcing source IPs and flags port-22 host logs for credential audit (MITRE T1110).",
      footer: `${sshApproved} executions · 0 failures`,
    },
    {
      name: "Sensitive Port & Host Isolation",
      badge: "DRY-RUN",
      badgeStyle: "border-amber-500/35 bg-amber-500/10 text-amber-300",
      desc: "Simulates ACL quarantine for anomalous SMB (445) / RDP (3389) / unknown port probes (T1021 / T1046).",
      footer: `${Math.max(0, portIsolations)} simulated · 0 live`,
    },
    {
      name: "Benign False-Positive Suppress",
      badge: "ACTIVE",
      badgeStyle: "border-emerald-500/35 bg-emerald-500/10 text-emerald-300",
      desc: "Suppresses confirmed benign internal telemetry after analyst dismissal in the HITL gate.",
      footer: `${dismissedDecisions.length} suppressed · 0 failures`,
    },
  ];

  return (
    <div className="mx-auto max-w-[1440px] space-y-6 px-4 py-5 sm:px-6">
      {/* Containment Playbooks */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Automated Containment Playbooks</h2>
          <span className="font-mono text-[11px] text-slate-400">HITL Gate Enforced</span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {playbooks.map((pb) => (
            <div
              key={pb.name}
              className="flex flex-col justify-between rounded-lg border border-[#212534] bg-[#12151e] p-4"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-xs font-semibold text-white">{pb.name}</h3>
                  <span
                    className={`shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${pb.badgeStyle}`}
                  >
                    {pb.badge}
                  </span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">{pb.desc}</p>
              </div>
              <p className="mt-4 font-mono text-[11px] text-indigo-300">{pb.footer}</p>
            </div>
          ))}
        </div>
      </section>

      {/* HITL Audit Log */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Human-in-the-Loop Audit Log</h2>
          <span className="font-mono text-[11px] text-slate-400">Immutable SQLite Ledger</span>
        </div>

        <div className="overflow-hidden rounded-lg border border-[#212534] bg-[#12151e]">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#212534] bg-[#0f121a] font-mono text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Timestamp (UTC)</th>
                  <th className="px-4 py-2.5">Incident</th>
                  <th className="px-4 py-2.5">Analyst</th>
                  <th className="px-4 py-2.5">Decision</th>
                  <th className="px-4 py-2.5">Notes</th>
                  <th className="px-4 py-2.5">Playbook Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1b1f2d]">
                {decisions.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                      No analyst decisions recorded yet. Approve or dismiss an incident from the{" "}
                      <span className="text-slate-300">Workbench</span> tab.
                    </td>
                  </tr>
                ) : (
                  decisions.map((d, idx) => (
                    <tr
                      key={`${d.incident_id}-${d.decided_at}-${idx}`}
                      onClick={() => onOpenIncident(d.incident_id)}
                      className="cursor-pointer transition hover:bg-[#171b27]"
                    >
                      <td className="px-4 py-2.5 font-mono text-slate-400 tabular-nums">
                        {formatUtcTime(d.decided_at)}
                      </td>
                      <td className="px-4 py-2.5 font-mono font-medium text-indigo-300">
                        {d.incident_id.toUpperCase()}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-slate-200">{d.analyst_id}</td>
                      <td className="px-4 py-2.5">
                        {d.decision === "approve" ? (
                          <span className="rounded border border-emerald-500/35 bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-emerald-300">
                            APPROVED
                          </span>
                        ) : (
                          <span className="rounded border border-slate-600/40 bg-slate-700/30 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-slate-300">
                            DISMISSED
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-slate-300">
                        {d.notes || "No analyst notes provided."}
                      </td>
                      <td
                        className={`px-4 py-2.5 font-mono text-xs ${
                          d.decision === "approve" ? "text-emerald-400" : "text-slate-400"
                        }`}
                      >
                        {d.decision === "approve" ? "Containment Queued" : "Suppressed"}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </div>
  );
}
