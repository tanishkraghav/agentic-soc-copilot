"use client";

import { useCallback, useEffect, useState } from "react";

import { MlStreamView } from "@/components/MlStreamView";
import { PlaybooksAuditView } from "@/components/PlaybooksAuditView";
import { TopNav, type ConsoleTab } from "@/components/TopNav";
import { WorkbenchView } from "@/components/WorkbenchView";
import {
  checkAgentHealth,
  checkDetectionHealth,
  fetchAuditLog,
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
import type { ApprovalDecision, Incident, InvestigationReport, SocStats } from "@/lib/types";

export default function SocConsolePage() {
  const [activeTab, setActiveTab] = useState<ConsoleTab>("workbench");
  const [stats, setStats] = useState<SocStats | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [allIncidents, setAllIncidents] = useState<Incident[]>([]);
  const [decisions, setDecisions] = useState<ApprovalDecision[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [notes, setNotes] = useState("");
  const [health, setHealth] = useState({ agentOnline: false, detectionOnline: false });
  const [checkingHealth, setCheckingHealth] = useState(true);
  const [wakingWindow, setWakingWindow] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedIncident = incidents.find((i) => i.incident_id === selectedId) ?? null;

  useEffect(() => {
    if (!wakingWindow) return;
    const timer = setTimeout(() => setWakingWindow(false), 120_000);
    return () => clearTimeout(timer);
  }, [wakingWindow]);

  const refreshHealth = useCallback(async () => {
    setCheckingHealth(true);
    try {
      await Promise.all([
        checkAgentHealth().then((ok) =>
          setHealth((prev) => ({ ...prev, agentOnline: ok })),
        ),
        checkDetectionHealth().then((ok) =>
          setHealth((prev) => ({ ...prev, detectionOnline: ok })),
        ),
      ]);
    } finally {
      setCheckingHealth(false);
    }
  }, []);

  const refreshAll = useCallback(async () => {
    void refreshHealth();
    try {
      setErrorMsg(null);
      const [s, filtered, fullList, audit] = await Promise.all([
        fetchStats(),
        fetchIncidents(statusFilter),
        fetchIncidents("all"),
        fetchAuditLog(),
      ]);
      setHealth((prev) => ({ ...prev, agentOnline: true }));
      setStats(s);
      setIncidents(filtered);
      setAllIncidents(fullList);
      setDecisions(audit);
      setSelectedId((prev) => {
        if (prev && filtered.some((i) => i.incident_id === prev)) return prev;
        return filtered[0]?.incident_id ?? null;
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to connect to Agent API");
    }
  }, [statusFilter, refreshHealth]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const intervalMs = health.agentOnline && health.detectionOnline ? 30_000 : 5_000;
    const timer = setInterval(() => {
      void refreshHealth();
    }, intervalMs);
    return () => clearInterval(timer);
  }, [health.agentOnline, health.detectionOnline, refreshHealth]);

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

  async function runAction(label: string, fn: () => Promise<void>) {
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

  function handleExportAudit() {
    const blob = new Blob([JSON.stringify(decisions, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `soc-audit-trail-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  function handleOpenIncidentFromTable(incidentId: string) {
    setStatusFilter("all");
    setSelectedId(incidentId);
    setActiveTab("workbench");
  }

  return (
    <div className="min-h-screen bg-[#0b0d13]">
      <TopNav
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        agentOnline={health.agentOnline}
        detectionOnline={health.detectionOnline}
        wakingBackends={wakingWindow || checkingHealth}
        checkingHealth={checkingHealth}
        busyAction={busyAction}
        onReplayStream={() =>
          void runAction("replay", async () => {
            await replayDetectionStream();
            await investigateAllOpen();
          })
        }
        onInjectBurst={() =>
          void runAction("mock", async () => {
            await triggerMockStream();
            await investigateAllOpen();
          })
        }
        onRefresh={() => {
          setWakingWindow(true);
          void refreshAll();
        }}
        onReset={() =>
          void runAction("reset", async () => {
            await resetDemoData();
            setReport(null);
            setNotes("");
          })
        }
        onExportAudit={handleExportAudit}
      />

      {errorMsg && (
        <div className="mx-auto max-w-[1440px] px-4 pt-4 sm:px-6">
          <div className="rounded-md border border-red-500/40 bg-red-950/30 px-4 py-2.5 text-xs text-red-200">
            {errorMsg}
          </div>
        </div>
      )}

      {activeTab === "workbench" && (
        <WorkbenchView
          stats={stats}
          incidents={incidents}
          selectedIncident={selectedIncident}
          report={report}
          statusFilter={statusFilter}
          notes={notes}
          busyAction={busyAction}
          onSelectFilter={setStatusFilter}
          onSelectIncident={setSelectedId}
          onNotesChange={setNotes}
          onInvestigate={(id) =>
            void runAction("investigate", async () => {
              const rep = await runInvestigation(id);
              setReport(rep);
            })
          }
          onDecision={(id, decision) =>
            void runAction(decision, async () => {
              await submitDecision(id, decision, notes);
              setNotes("");
            })
          }
        />
      )}

      {activeTab === "stream" && (
        <MlStreamView
          stats={stats}
          incidents={allIncidents}
          detectionOnline={health.detectionOnline}
          onOpenIncident={handleOpenIncidentFromTable}
        />
      )}

      {activeTab === "audit" && (
        <PlaybooksAuditView
          incidents={allIncidents}
          decisions={decisions}
          onOpenIncident={handleOpenIncidentFromTable}
        />
      )}
    </div>
  );
}
