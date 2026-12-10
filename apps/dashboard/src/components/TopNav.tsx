"use client";

import { Download, Play, RefreshCw, RotateCcw, Shield, Zap } from "lucide-react";

import { AGENT_TARGET_LABEL, DETECTION_TARGET_LABEL } from "@/lib/api";

export type ConsoleTab = "workbench" | "stream" | "audit";

interface TopNavProps {
  activeTab: ConsoleTab;
  onSelectTab: (tab: ConsoleTab) => void;
  agentOnline: boolean;
  detectionOnline: boolean;
  wakingBackends: boolean;
  checkingHealth: boolean;
  busyAction: string | null;
  onReplayStream: () => void;
  onInjectBurst: () => void;
  onRefresh: () => void;
  onReset: () => void;
  onExportAudit: () => void;
}

const TABS: { id: ConsoleTab; label: string }[] = [
  { id: "workbench", label: "Workbench" },
  { id: "stream", label: "ML Stream" },
  { id: "audit", label: "Playbooks & Audit" },
];

export function TopNav({
  activeTab,
  onSelectTab,
  agentOnline,
  detectionOnline,
  wakingBackends,
  checkingHealth,
  busyAction,
  onReplayStream,
  onInjectBurst,
  onRefresh,
  onReset,
  onExportAudit,
}: TopNavProps) {
  return (
    <header className="border-b border-[#212534] bg-[#0e1118]">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
        {/* Left: Brand + Tabs */}
        <div className="flex flex-wrap items-center gap-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-md border border-[#2c334a] bg-[#181d2b]">
              <Shield className="h-4 w-4 text-[#7c8aff]" />
            </div>
            <span className="text-sm font-semibold tracking-tight text-white">
              Agentic SOC Copilot
            </span>
            <span className="font-mono text-[11px] text-slate-500">v0.3.0</span>
          </div>

          <nav className="flex items-center gap-1">
            {TABS.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => onSelectTab(tab.id)}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    isActive
                      ? "bg-[#1e2333] text-white ring-1 ring-[#2c3246]"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Right: Health Pills + Contextual Actions */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="hidden items-center gap-2 md:flex">
            <StatusPill
              label="Agent API"
              target={AGENT_TARGET_LABEL}
              online={agentOnline}
              waking={wakingBackends}
            />
            <StatusPill
              label="Detection ML"
              target={DETECTION_TARGET_LABEL}
              online={detectionOnline}
              waking={wakingBackends}
            />
          </div>

          {activeTab === "audit" ? (
            <button
              onClick={onExportAudit}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#2b3042] bg-[#171b26] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-[#1f2433]"
            >
              <Download className="h-3.5 w-3.5 text-slate-400" />
              Export Audit Trail
            </button>
          ) : (
            <>
              <button
                disabled={busyAction !== null}
                onClick={onReplayStream}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#5b6af0] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#4c5ce0] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {busyAction === "replay" ? "Running ML..." : "Replay ML Stream"}
              </button>
              <button
                disabled={busyAction !== null}
                onClick={onInjectBurst}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#2b3042] bg-[#171b26] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-[#1f2433] disabled:opacity-50"
              >
                <Zap className="h-3.5 w-3.5 text-slate-400" />
                {busyAction === "mock" ? "Injecting..." : "Inject Burst"}
              </button>
              <button
                disabled={busyAction !== null}
                onClick={onRefresh}
                title="Refresh status and incidents"
                className="inline-flex items-center rounded-md border border-[#2b3042] bg-[#141721] p-1.5 text-slate-400 transition hover:text-slate-200 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${checkingHealth ? "animate-spin" : ""}`} />
              </button>
              <button
                disabled={busyAction !== null}
                onClick={onReset}
                title="Reset stored incidents"
                className="inline-flex items-center rounded-md border border-[#2b3042] bg-[#141721] p-1.5 text-slate-400 transition hover:text-red-300 disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

function StatusPill({
  label,
  target,
  online,
  waking,
}: {
  label: string;
  target: string;
  online: boolean;
  waking: boolean;
}) {
  const dotClass = online
    ? "bg-emerald-400"
    : waking
      ? "animate-pulse bg-amber-400"
      : "bg-red-400";

  const statusTextClass = online
    ? "text-emerald-400"
    : waking
      ? "text-amber-300"
      : "text-red-300";

  return (
    <span
      title={
        online
          ? `${label} connected`
          : waking
            ? `${label} waking up on Render free tier (~45-90s)`
            : `${label} unreachable`
      }
      className="inline-flex items-center gap-1.5 rounded-full border border-[#232838] bg-[#121620] px-2.5 py-1 text-[11px] font-medium text-slate-300"
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dotClass}`} />
      <span>{label}</span>
      <span className={`font-mono ${statusTextClass}`}>
        {online ? target : waking ? "Waking..." : target}
      </span>
    </span>
  );
}
