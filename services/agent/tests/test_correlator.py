"""Unit tests for alert correlation, severity escalation, and unknown routing."""

from datetime import UTC, datetime, timedelta

from agent_service.correlator import AlertCorrelator
from agent_service.store import IncidentStore
from contracts.schemas import AlertEvent


def _make_alert(
    *,
    offset_seconds: int = 0,
    src_ip: str = "185.220.101.45",
    dst_port: int = 443,
    attack_class: str = "DDoS",
    severity: str = "medium",
    confidence: float = 0.92,
) -> AlertEvent:
    base = datetime(2026, 12, 2, 10, 0, 0, tzinfo=UTC)
    return AlertEvent(
        timestamp=base + timedelta(seconds=offset_seconds),
        src_ip=src_ip,
        dst_ip="10.0.1.15",
        dst_port=dst_port,
        attack_class=attack_class,
        mitre_technique="T1498",
        severity=severity,  # type: ignore[arg-type]
        confidence=confidence,
    )


def test_correlator_groups_repeated_alerts_and_escalates_severity() -> None:
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))

    inc1 = store.ingest_alert(_make_alert(offset_seconds=0, severity="medium"))
    inc2 = store.ingest_alert(_make_alert(offset_seconds=30, severity="medium"))
    inc3 = store.ingest_alert(_make_alert(offset_seconds=60, severity="medium"))

    assert inc1.incident_id == inc2.incident_id == inc3.incident_id
    assert inc3.alert_count == 3
    assert inc3.base_severity == "medium"
    assert inc3.contextual_severity == "high"
    assert inc3.requires_unknown_triage is False


def test_correlator_splits_alerts_outside_time_window() -> None:
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=60))

    first = store.ingest_alert(_make_alert(offset_seconds=0))
    second = store.ingest_alert(_make_alert(offset_seconds=120))

    assert first.incident_id != second.incident_id
    assert len(store.list_incidents()) == 2


def test_low_confidence_alert_flags_unknown_triage() -> None:
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))

    inc = store.ingest_alert(_make_alert(confidence=0.42, attack_class="PortScan"))

    assert inc.requires_unknown_triage is True
    assert inc.min_confidence == 0.42


def test_sensitive_port_escalates_single_alert() -> None:
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))

    inc = store.ingest_alert(
        _make_alert(dst_port=22, attack_class="SSH-Patator", severity="medium")
    )

    assert inc.contextual_severity == "high"


def test_correlator_groups_subsequent_alerts_even_after_report_updates_timestamp() -> None:
    from contracts.schemas import InvestigationReport

    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))
    first = store.ingest_alert(_make_alert(offset_seconds=0))

    # Simulate report saved 1 day later updating incident.updated_at
    store.save_report(
        InvestigationReport(
            incident_id=first.incident_id,
            generated_at=datetime(2026, 12, 3, 10, 0, 0, tzinfo=UTC),
            summary="DDoS burst",
            contextual_severity="high",
            is_likely_false_positive=False,
        )
    )

    second = store.ingest_alert(_make_alert(offset_seconds=30))
    assert second.incident_id == first.incident_id
    assert second.alert_count == 2
