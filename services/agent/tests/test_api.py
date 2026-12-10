"""Integration tests for the FastAPI agent service endpoints and validation."""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from agent_service.main import (
    ApprovalRequest,
    decide_incident,
    get_incident,
    get_incident_report,
    get_stats,
    health,
    ingest_alert,
    ingest_mock_batch,
    investigate_incident,
    investigate_open_incidents,
    list_audit_decisions,
    list_incidents,
    root_redirect,
    store,
)
from contracts.schemas import AlertEvent


def _reset_store() -> None:
    store.reset()


def test_health_endpoint() -> None:
    resp = health()
    assert resp["status"] == "ok"
    assert resp["service"] == "agent"
    assert root_redirect().headers["location"] == "/docs"


def test_mock_batch_ingest_and_analyst_decision_flow() -> None:
    _reset_store()

    data = ingest_mock_batch()
    # 6 mock alerts from 4 distinct source IPs -> 4 grouped incidents
    assert data.ingested_alerts == 6
    assert data.total_incidents == 4
    assert len(list_incidents()) == 4

    target_inc_id = data.incidents[0].incident_id
    fetched = get_incident(target_inc_id)
    assert fetched.incident_id == target_inc_id

    report = investigate_incident(target_inc_id)
    assert report.incident_id == target_inc_id
    assert len(report.trace) == 4
    assert get_incident_report(target_inc_id).incident_id == target_inc_id
    assert get_incident(target_inc_id).status == "awaiting_approval"

    batch_reports = investigate_open_incidents()
    assert len(batch_reports) == 3

    # One of the 4 mock incidents is BENIGN and auto-dismisses; 3 stay awaiting_approval.
    assert len(list_incidents(status="dismissed")) == 1
    assert len(list_incidents(status="awaiting_approval")) == 3

    resolved = decide_incident(
        target_inc_id,
        ApprovalRequest(
            analyst_id="tanishk",
            decision="approve",
            notes="Verified DDoS burst",
        ),
    )
    assert resolved.status == "resolved"
    assert len(list_incidents(status="resolved")) == 1

    stats = get_stats()
    assert stats.total_incidents == 4
    assert stats.resolved_count == 1
    assert stats.awaiting_approval_count == 2
    assert stats.dismissed_count == 1
    assert stats.heuristic_report_count == 4

    audit = list_audit_decisions()
    assert len(audit) == 1
    assert audit[0].incident_id == target_inc_id
    assert audit[0].decision == "approve"


def test_unknown_incident_raises_404_and_invalid_confidence_rejected() -> None:
    _reset_store()

    with pytest.raises(HTTPException) as exc_info:
        get_incident("inc-does-not-exist")
    assert exc_info.value.status_code == 404

    with pytest.raises(ValidationError):
        AlertEvent(
            src_ip="10.0.0.1",
            dst_ip="10.0.0.2",
            dst_port=443,
            attack_class="DDoS",
            confidence=1.5,
        )

    created = ingest_alert(
        AlertEvent(
            src_ip="192.0.2.10",
            dst_ip="10.0.0.5",
            dst_port=443,
            attack_class="Unknown",
            confidence=0.35,
        ),
        auto_investigate=True,
    )
    assert created.requires_unknown_triage is True
    assert created.status == "awaiting_approval"
    assert get_incident_report(created.incident_id).incident_id == created.incident_id
