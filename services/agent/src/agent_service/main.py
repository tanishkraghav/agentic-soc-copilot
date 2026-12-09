"""FastAPI entrypoint for the Agentic SOC Copilot triage service."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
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
    version="0.2.0",
    description="Alert correlation, LangGraph investigation, and HITL incident management.",
)

correlator = AlertCorrelator(
    confidence_threshold=settings.agent_confidence_threshold,
    window_seconds=settings.incident_correlation_window_seconds,
)
store = IncidentStore(correlator=correlator)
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


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "service": "agent", "env": settings.env}


@app.post("/alerts", response_model=Incident, status_code=201)
def ingest_alert(alert: AlertEvent) -> Incident:
    """Ingest a normalized AlertEvent and return its correlated Incident."""
    return store.ingest_alert(alert)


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
