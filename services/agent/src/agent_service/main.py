"""FastAPI entrypoint for the Agentic SOC Copilot triage service."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from agent_service.config import settings
from agent_service.correlator import AlertCorrelator
from agent_service.mock_stream import generate_mock_alert_batch
from agent_service.store import IncidentStore
from contracts.schemas import AlertEvent, ApprovalDecision, Incident, IncidentStatus

app = FastAPI(
    title="Agentic SOC Copilot — Agent Service",
    version="0.1.0",
    description="Alert correlation, low-confidence routing, and HITL incident management.",
)

correlator = AlertCorrelator(
    confidence_threshold=settings.agent_confidence_threshold,
    window_seconds=settings.incident_correlation_window_seconds,
)
store = IncidentStore(correlator=correlator)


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
