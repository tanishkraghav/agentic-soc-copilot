"""Deterministic mock alert stream matching NEXUS-IDS fields + confidence score."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from contracts.schemas import AlertEvent


def generate_mock_alert_batch(base_time: datetime | None = None) -> list[AlertEvent]:
    """Produce test scenarios: DDoS burst, SSH brute force, low-confidence anomaly, and noise."""
    t0 = base_time or datetime.now(UTC)

    return [
        # Scenario 1: Repeated DDoS burst from same IP (groups into 1 incident & escalates)
        AlertEvent(
            timestamp=t0,
            src_ip="185.220.101.45",
            dst_ip="10.0.1.15",
            dst_port=443,
            attack_class="DDoS",
            mitre_technique="T1498",
            severity="medium",
            confidence=0.94,
            source_system="mock-nexus-ids",
        ),
        AlertEvent(
            timestamp=t0 + timedelta(seconds=20),
            src_ip="185.220.101.45",
            dst_ip="10.0.1.15",
            dst_port=443,
            attack_class="DDoS",
            mitre_technique="T1498",
            severity="medium",
            confidence=0.91,
            source_system="mock-nexus-ids",
        ),
        AlertEvent(
            timestamp=t0 + timedelta(seconds=45),
            src_ip="185.220.101.45",
            dst_ip="10.0.1.16",
            dst_port=80,
            attack_class="DDoS",
            mitre_technique="T1498",
            severity="high",
            confidence=0.96,
            source_system="mock-nexus-ids",
        ),
        # Scenario 2: SSH brute-force attempt on sensitive port 22
        AlertEvent(
            timestamp=t0 + timedelta(seconds=60),
            src_ip="45.155.205.91",
            dst_ip="10.0.2.10",
            dst_port=22,
            attack_class="SSH-Patator",
            mitre_technique="T1110",
            severity="medium",
            confidence=0.88,
            source_system="mock-nexus-ids",
        ),
        # Scenario 3: Low-confidence prediction flagged for unknown-attack triage
        AlertEvent(
            timestamp=t0 + timedelta(seconds=90),
            src_ip="203.0.113.77",
            dst_ip="10.0.3.22",
            dst_port=8443,
            attack_class="PortScan",
            mitre_technique="T1046",
            severity="low",
            confidence=0.41,
            source_system="mock-nexus-ids",
        ),
        # Scenario 4: Likely benign traffic / false positive candidate
        AlertEvent(
            timestamp=t0 + timedelta(seconds=110),
            src_ip="10.0.5.42",
            dst_ip="10.0.1.15",
            dst_port=443,
            attack_class="BENIGN",
            mitre_technique=None,
            severity="low",
            confidence=0.98,
            source_system="mock-nexus-ids",
        ),
    ]
