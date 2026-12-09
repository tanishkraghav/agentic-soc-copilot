"""Canonical Pydantic contracts shared between detection, agent, and dashboard."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "investigating", "awaiting_approval", "resolved", "dismissed"]


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class AlertEvent(BaseModel):
    """Normalized alert emitted by a detection source (NEXUS-IDS or mock stream)."""

    alert_id: str = Field(default_factory=lambda: f"alt-{uuid4().hex[:12]}")
    timestamp: datetime = Field(default_factory=utc_now)
    src_ip: str = Field(..., min_length=1, description="Source IP address")
    dst_ip: str = Field(..., min_length=1, description="Destination IP address")
    dst_port: int = Field(..., ge=0, le=65535, description="Destination port number")
    protocol: str = Field(default="TCP", min_length=1)
    attack_class: str = Field(..., min_length=1, description="Predicted attack class or BENIGN")
    mitre_technique: str | None = Field(
        default=None, description="Mapped MITRE ATT&CK ID (e.g. T1498)"
    )
    severity: Severity = Field(default="medium")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model prediction confidence [0, 1]")
    source_system: str = Field(default="nexus-ids")
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ThreatIntelFinding(BaseModel):
    """Enrichment result for an IP, domain, or file hash."""

    indicator: str
    indicator_type: Literal["ip", "hash", "domain"]
    reputation: Literal["clean", "suspicious", "malicious", "unknown"]
    source: str
    summary: str


class Incident(BaseModel):
    """Correlated group of related alerts handled as a single SOC case."""

    incident_id: str = Field(default_factory=lambda: f"inc-{uuid4().hex[:10]}")
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    src_ip: str
    target_ips: list[str] = Field(default_factory=list)
    attack_classes: list[str] = Field(default_factory=list)
    mitre_techniques: list[str] = Field(default_factory=list)
    alert_count: int = Field(..., ge=1)
    min_confidence: float = Field(..., ge=0.0, le=1.0)
    avg_confidence: float = Field(..., ge=0.0, le=1.0)
    requires_unknown_triage: bool = Field(default=False)
    base_severity: Severity
    contextual_severity: Severity
    status: IncidentStatus = Field(default="open")
    alerts: list[AlertEvent] = Field(default_factory=list)


class InvestigationTraceStep(BaseModel):
    """Single recorded step executed by the investigation workflow."""

    node: str
    summary: str
    recorded_at: datetime = Field(default_factory=utc_now)


class InvestigationReport(BaseModel):
    """Structured triage report produced by the agent for analyst review."""

    incident_id: str
    generated_at: datetime = Field(default_factory=utc_now)
    summary: str
    contextual_severity: Severity
    is_likely_false_positive: bool
    analysis_mode: Literal["llm", "heuristic"] = "heuristic"
    threat_intel_findings: list[ThreatIntelFinding] = Field(default_factory=list)
    mitre_techniques: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    trace: list[InvestigationTraceStep] = Field(default_factory=list)
    requires_human_approval: bool = True


class ApprovalDecision(BaseModel):
    """Human-in-the-loop analyst approval or rejection for recommended actions."""

    incident_id: str
    analyst_id: str = Field(..., min_length=1)
    decision: Literal["approve", "reject"]
    notes: str = Field(default="")
    decided_at: datetime = Field(default_factory=utc_now)
