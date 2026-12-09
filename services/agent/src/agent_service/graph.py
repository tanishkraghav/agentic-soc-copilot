"""LangGraph-powered SOC incident investigation and triage workflow."""

from __future__ import annotations

import logging
import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from agent_service.config import settings
from agent_service.tools.mitre import MitreContext, lookup_mitre_technique
from agent_service.tools.threat_intel import ThreatIntelClient
from contracts.schemas import (
    Incident,
    InvestigationReport,
    InvestigationTraceStep,
    Severity,
    ThreatIntelFinding,
)

logger = logging.getLogger(__name__)

_SENSITIVE_PORTS: frozenset[int] = frozenset({22, 23, 3389, 445, 1433, 5432})
_SEVERITY_ORDER: tuple[Severity, ...] = ("low", "medium", "high", "critical")


class _LlmTriageOutput(BaseModel):
    """Structured output schema requested from the LLM when Groq is enabled."""

    summary: str = Field(..., description="Concise analyst-ready incident summary")
    contextual_severity: Severity
    is_likely_false_positive: bool
    recommended_actions: list[str]


class InvestigationState(TypedDict):
    """State passed across LangGraph investigation nodes."""

    incident: Incident
    evidence_summary: str
    threat_intel_findings: list[ThreatIntelFinding]
    mitre_contexts: list[MitreContext]
    report: InvestigationReport | None
    trace: Annotated[list[InvestigationTraceStep], operator.add]


def _max_sev(a: Severity, b: Severity) -> Severity:
    return a if _SEVERITY_ORDER.index(a) >= _SEVERITY_ORDER.index(b) else b


class IncidentInvestigator:
    """Runs multi-step incident triage using LangGraph + Threat Intel + MITRE ATT&CK."""

    def __init__(
        self,
        threat_intel: ThreatIntelClient | None = None,
        groq_api_key: str | None = None,
        llm_model: str | None = None,
    ) -> None:
        self.threat_intel = threat_intel or ThreatIntelClient(
            abuseipdb_api_key=settings.abuseipdb_api_key
        )
        self.groq_api_key = (
            settings.groq_api_key if groq_api_key is None else groq_api_key
        ).strip()
        self.llm_model = llm_model or settings.llm_model
        self._graph = self._build_graph()

    def _has_real_llm_key(self) -> bool:
        return bool(self.groq_api_key) and self.groq_api_key != "your_groq_api_key_here"

    def _collect_evidence(self, state: InvestigationState) -> dict:
        inc = state["incident"]
        ports = sorted({a.dst_port for a in inc.alerts})
        evidence = (
            f"Source IP {inc.src_ip} generated {inc.alert_count} alert(s) targeting "
            f"{', '.join(inc.target_ips)} on port(s) {', '.join(map(str, ports))}. "
            f"Classes: {', '.join(inc.attack_classes)}. "
            f"Confidence min={inc.min_confidence:.2f}, avg={inc.avg_confidence:.2f}. "
            f"Unknown triage flagged={inc.requires_unknown_triage}."
        )
        step = InvestigationTraceStep(node="collect_evidence", summary=evidence)
        return {"evidence_summary": evidence, "trace": [step]}

    def _enrich_threat_intel(self, state: InvestigationState) -> dict:
        inc = state["incident"]
        findings: list[ThreatIntelFinding] = [self.threat_intel.lookup_ip(inc.src_ip)]

        seen_hashes: set[str] = set()
        for alert in inc.alerts:
            for key in ("file_hash", "sha256", "md5"):
                val = alert.raw_metadata.get(key)
                if isinstance(val, str) and val.strip() and val not in seen_hashes:
                    seen_hashes.add(val)
                    findings.append(self.threat_intel.lookup_hash(val))

        summary = "; ".join(f"{f.indicator} -> {f.reputation} ({f.source})" for f in findings)
        step = InvestigationTraceStep(node="enrich_threat_intel", summary=summary)
        return {"threat_intel_findings": findings, "trace": [step]}

    def _map_mitre_context(self, state: InvestigationState) -> dict:
        inc = state["incident"]
        contexts = [lookup_mitre_technique(tid) for tid in inc.mitre_techniques]
        if contexts:
            summary = ", ".join(f"{c.technique_id} ({c.name})" for c in contexts)
        else:
            summary = "No MITRE ATT&CK technique IDs mapped on alerts."
        step = InvestigationTraceStep(node="map_mitre_context", summary=summary)
        return {"mitre_contexts": contexts, "trace": [step]}

    def _synthesize_with_llm(self, state: InvestigationState) -> _LlmTriageOutput | None:
        if not self._has_real_llm_key():
            return None

        try:
            from langchain_groq import ChatGroq

            llm = ChatGroq(
                api_key=self.groq_api_key,
                model=self.llm_model,
                temperature=0.0,
            ).with_structured_output(_LlmTriageOutput)

            ti_text = "\n".join(
                f"- {f.indicator} ({f.reputation}): {f.summary}"
                for f in state["threat_intel_findings"]
            )
            mitre_text = "\n".join(
                f"- {c.technique_id} {c.name} [{c.tactic}]: {c.description}"
                for c in state["mitre_contexts"]
            ) or "- None"

            prompt = (
                "You are a senior SOC analyst triaging a correlated security incident.\n"
                "Evaluate the evidence, threat intelligence, and MITRE context.\n"
                "Flag likely false positives accurately (e.g., BENIGN traffic or internal "
                "clean single low-confidence noise without malicious indicators), but never "
                "dismiss malicious TI hits, repeated bursts, or sensitive port probes.\n\n"
                f"Evidence:\n{state['evidence_summary']}\n\n"
                f"Threat Intel:\n{ti_text}\n\n"
                f"MITRE ATT&CK:\n{mitre_text}\n"
            )
            result = llm.invoke(prompt)
            if isinstance(result, _LlmTriageOutput):
                return result
        except Exception as exc:  # noqa: BLE001
            logger.warning("Groq LLM synthesis failed, falling back to heuristic: %s", exc)
        return None

    def _synthesize_heuristic(self, state: InvestigationState) -> _LlmTriageOutput:
        inc = state["incident"]
        findings = state["threat_intel_findings"]
        mitre_contexts = state["mitre_contexts"]

        has_malicious_ti = any(f.reputation == "malicious" for f in findings)
        has_suspicious_ti = any(f.reputation == "suspicious" for f in findings)
        all_benign = all(c.strip().upper() == "BENIGN" for c in inc.attack_classes)
        targets_sensitive = any(a.dst_port in _SENSITIVE_PORTS for a in inc.alerts)

        is_fp = (
            all_benign and not has_malicious_ti and not has_suspicious_ti
        ) or (
            inc.alert_count == 1
            and inc.base_severity == "low"
            and not inc.requires_unknown_triage
            and not has_malicious_ti
            and not has_suspicious_ti
            and not targets_sensitive
        )

        severity = inc.contextual_severity
        if is_fp:
            severity = "low"
        elif has_malicious_ti:
            severity = _max_sev(severity, "critical" if inc.alert_count >= 3 else "high")
        elif inc.requires_unknown_triage:
            severity = _max_sev(severity, "medium")

        actions: list[str] = []
        if is_fp:
            actions.append("Mark incident as false positive / benign baseline traffic")
        else:
            if has_malicious_ti or has_suspicious_ti:
                actions.append(f"Block or rate-limit external IP {inc.src_ip} at perimeter")
            for ctx in mitre_contexts:
                for act in ctx.recommended_actions:
                    if act not in actions:
                        actions.append(act)
            if inc.requires_unknown_triage:
                actions.append(
                    "Inspect raw flow/packet payload manually due to low model confidence"
                )
            if not actions:
                actions.append("Escalate incident to Tier-2 SOC analyst for host telemetry review")

        ti_note = findings[0].summary if findings else "No threat intel available."
        if is_fp:
            summary = (
                f"Likely false positive from {inc.src_ip} ({', '.join(inc.attack_classes)}). "
                f"TI: {ti_note}"
            )
        elif inc.requires_unknown_triage:
            summary = (
                f"Uncertain/low-confidence activity from {inc.src_ip} "
                f"(min confidence {inc.min_confidence:.2f}); flagged for analyst review. "
                f"TI: {ti_note}"
            )
        else:
            summary = (
                f"Confirmed {severity}-severity incident from {inc.src_ip} across "
                f"{inc.alert_count} alert(s) ({', '.join(inc.attack_classes)}). TI: {ti_note}"
            )

        return _LlmTriageOutput(
            summary=summary,
            contextual_severity=severity,
            is_likely_false_positive=is_fp,
            recommended_actions=actions,
        )

    def _synthesize_report(self, state: InvestigationState) -> dict:
        inc = state["incident"]
        llm_output = self._synthesize_with_llm(state)
        mode = "llm" if llm_output is not None else "heuristic"
        triage = llm_output if llm_output is not None else self._synthesize_heuristic(state)

        step = InvestigationTraceStep(
            node="synthesize_report",
            summary=(
                f"Generated report via {mode} mode "
                f"(severity={triage.contextual_severity}, fp={triage.is_likely_false_positive})."
            ),
        )
        full_trace = [*state["trace"], step]
        report = InvestigationReport(
            incident_id=inc.incident_id,
            summary=triage.summary,
            contextual_severity=triage.contextual_severity,
            is_likely_false_positive=triage.is_likely_false_positive,
            analysis_mode=mode,
            threat_intel_findings=state["threat_intel_findings"],
            mitre_techniques=inc.mitre_techniques,
            recommended_actions=triage.recommended_actions,
            trace=full_trace,
            requires_human_approval=True,
        )
        return {"report": report, "trace": [step]}

    def _build_graph(self):
        builder = StateGraph(InvestigationState)
        builder.add_node("collect_evidence", self._collect_evidence)
        builder.add_node("enrich_threat_intel", self._enrich_threat_intel)
        builder.add_node("map_mitre_context", self._map_mitre_context)
        builder.add_node("synthesize_report", self._synthesize_report)

        builder.add_edge(START, "collect_evidence")
        builder.add_edge("collect_evidence", "enrich_threat_intel")
        builder.add_edge("enrich_threat_intel", "map_mitre_context")
        builder.add_edge("map_mitre_context", "synthesize_report")
        builder.add_edge("synthesize_report", END)
        return builder.compile()

    def investigate(self, incident: Incident) -> InvestigationReport:
        """Execute the LangGraph triage workflow for an Incident."""
        final_state = self._graph.invoke(
            {
                "incident": incident,
                "evidence_summary": "",
                "threat_intel_findings": [],
                "mitre_contexts": [],
                "report": None,
                "trace": [],
            }
        )
        report = final_state.get("report")
        if report is None:
            raise RuntimeError(f"Investigation graph produced no report for {incident.incident_id}")
        return report
