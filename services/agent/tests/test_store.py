"""Tests for SQLite persistence across IncidentStore restarts."""

from pathlib import Path

from agent_service.correlator import AlertCorrelator
from agent_service.graph import IncidentInvestigator
from agent_service.store import IncidentStore
from agent_service.tools.threat_intel import ThreatIntelClient
from contracts.schemas import AlertEvent, ApprovalDecision


def test_sqlite_store_persists_incidents_reports_and_decisions(tmp_path: Path) -> None:
    db_file = tmp_path / "test_soc.db"

    store1 = IncidentStore(
        correlator=AlertCorrelator(confidence_threshold=0.60, window_seconds=300),
        db_path=db_file,
    )
    inc = store1.ingest_alert(
        AlertEvent(
            src_ip="185.220.101.45",
            dst_ip="10.0.1.15",
            dst_port=443,
            attack_class="DDoS",
            mitre_technique="T1498",
            severity="high",
            confidence=0.95,
        )
    )
    investigator = IncidentInvestigator(
        threat_intel=ThreatIntelClient(abuseipdb_api_key=""),
        groq_api_key="",
    )
    report = investigator.investigate(inc)
    store1.save_report(report)
    store1.close()

    # Re-open SQLite DB from disk in a fresh store instance
    store2 = IncidentStore(
        correlator=AlertCorrelator(confidence_threshold=0.60, window_seconds=300),
        db_path=db_file,
    )
    loaded_inc = store2.get_incident(inc.incident_id)
    loaded_report = store2.get_report(inc.incident_id)
    assert loaded_inc is not None
    assert loaded_inc.status == "awaiting_approval"
    assert loaded_report is not None
    assert len(loaded_report.trace) == 4

    updated = store2.record_decision(
        ApprovalDecision(
            incident_id=inc.incident_id,
            analyst_id="tanishk",
            decision="approve",
            notes="Persisted across restart",
        )
    )
    assert updated is not None
    assert updated.status == "resolved"
    store2.close()
