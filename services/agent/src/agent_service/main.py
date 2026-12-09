"""FastAPI entrypoint for the Agentic SOC Copilot triage service."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from agent_service.config import settings
from agent_service.correlator import AlertCorrelator
from agent_service.graph import IncidentInvestigator
from agent_service.mock_stream import generate_mock_alert_batch
from agent_service.store import IncidentStore
from contracts.schemas import (
    AlertEvent,
    ApprovalDecision,
    Incident,
    IncidentStatus,
    InvestigationReport,
)

app = FastAPI(
    title="Agentic SOC Copilot — Agent Service",
    version="0.3.0",
    description="Alert correlation, LangGraph investigation, SQLite persistence, and HITL flow.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

correlator = AlertCorrelator(
    confidence_threshold=settings.agent_confidence_threshold,
    window_seconds=settings.incident_correlation_window_seconds,
)
store = IncidentStore(correlator=correlator, db_path=settings.agent_db_path)
investigator = IncidentInvestigator()


class ApprovalRequest(BaseModel):
    """Payload submitted by an analyst to approve or reject an incident action."""

    analyst_id: str
    decision: Literal["approve", "reject"]
    notes: str = ""


class MockBatchResponse(BaseModel):
    """Summary returned after ingesting a simulated alert stream batch."""

    ingested_alerts: int
    total_incidents: int
    incidents: list[Incident]


class SocStatsResponse(BaseModel):
    """Summary KPIs displayed in the analyst dashboard."""

    total_incidents: int
    total_alerts: int
    open_count: int
    awaiting_approval_count: int
    resolved_count: int
    dismissed_count: int
    unknown_triage_count: int
    likely_false_positives: int
    llm_report_count: int
    heuristic_report_count: int


@app.get("/", include_in_schema=False)
def root_redirect() -> RedirectResponse:
    """Redirect root URL to interactive Swagger documentation."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "service": "agent", "env": settings.env}


@app.get("/stats", response_model=SocStatsResponse)
def get_stats() -> SocStatsResponse:
    """Return aggregate SOC KPIs for the dashboard."""
    incidents = store.list_incidents()
    reports = store.list_reports()
    return SocStatsResponse(
        total_incidents=len(incidents),
        total_alerts=sum(inc.alert_count for inc in incidents),
        open_count=sum(1 for inc in incidents if inc.status == "open"),
        awaiting_approval_count=sum(
            1 for inc in incidents if inc.status == "awaiting_approval"
        ),
        resolved_count=sum(1 for inc in incidents if inc.status == "resolved"),
        dismissed_count=sum(1 for inc in incidents if inc.status == "dismissed"),
        unknown_triage_count=sum(1 for inc in incidents if inc.requires_unknown_triage),
        likely_false_positives=sum(1 for rep in reports if rep.is_likely_false_positive),
        llm_report_count=sum(1 for rep in reports if rep.analysis_mode == "llm"),
        heuristic_report_count=sum(
            1 for rep in reports if rep.analysis_mode == "heuristic"
        ),
    )


@app.post("/alerts", response_model=Incident, status_code=201)
def ingest_alert(
    alert: AlertEvent,
    auto_investigate: Annotated[bool, Query()] = False,
) -> Incident:
    """Ingest a normalized AlertEvent and optionally trigger immediate triage."""
    incident = store.ingest_alert(alert)
    if auto_investigate:
        report = investigator.investigate(incident)
        updated = store.save_report(report)
        if updated is not None:
            return updated
    return incident


@app.post("/alerts/mock", response_model=MockBatchResponse, status_code=201)
def ingest_mock_batch() -> MockBatchResponse:
    """Generate and ingest a realistic batch of mock alerts for local testing."""
    batch = generate_mock_alert_batch()
    for alert in batch:
        store.ingest_alert(alert)
    incidents = store.list_incidents()
    return MockBatchResponse(
        ingested_alerts=len(batch),
        total_incidents=len(incidents),
        incidents=incidents,
    )


@app.get("/incidents", response_model=list[Incident])
def list_incidents(
    status: Annotated[IncidentStatus | None, Query()] = None,
) -> list[Incident]:
    """List correlated incidents, optionally filtered by status."""
    return store.list_incidents(status=status)


@app.get("/incidents/{incident_id}", response_model=Incident)
def get_incident(incident_id: str) -> Incident:
    """Retrieve a single incident by ID."""
    incident = store.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return incident


@app.post("/incidents/{incident_id}/investigate", response_model=InvestigationReport)
def investigate_incident(incident_id: str) -> InvestigationReport:
    """Run the LangGraph investigation workflow on an incident and store its report."""
    incident = store.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")

    report = investigator.investigate(incident)
    store.save_report(report)
    return report


@app.post("/incidents/investigate-all", response_model=list[InvestigationReport])
def investigate_open_incidents() -> list[InvestigationReport]:
    """Investigate all open incidents in batch and transition them to awaiting_approval."""
    reports: list[InvestigationReport] = []
    for incident in store.list_incidents(status="open"):
        report = investigator.investigate(incident)
        store.save_report(report)
        reports.append(report)
    return reports


@app.get("/incidents/{incident_id}/report", response_model=InvestigationReport)
def get_incident_report(incident_id: str) -> InvestigationReport:
    """Retrieve the generated InvestigationReport for an incident."""
    report = store.get_report(incident_id)
    if report is None:
        raise HTTPException(
            status_code=404, detail=f"Report for incident {incident_id} not found"
        )
    return report


@app.post("/incidents/{incident_id}/decision", response_model=Incident)
def decide_incident(incident_id: str, payload: ApprovalRequest) -> Incident:
    """Record an analyst's approval or rejection decision for an incident."""
    decision = ApprovalDecision(
        incident_id=incident_id,
        analyst_id=payload.analyst_id,
        decision=payload.decision,
        notes=payload.notes,
    )
    updated = store.record_decision(decision)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return updated


@app.get("/audit", response_model=list[ApprovalDecision])
def list_audit_decisions() -> list[ApprovalDecision]:
    """Return the immutable human-in-the-loop analyst approval audit log."""
    return store.list_decisions()


@app.post("/incidents/reset", status_code=204)
def reset_incidents() -> None:
    """Clear stored incidents and reports (development/demo helper)."""
    store.reset()
