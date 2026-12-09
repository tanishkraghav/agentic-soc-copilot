"""Unit tests for LangGraph investigation workflow and enrichment tools."""

from datetime import UTC, datetime

from agent_service.correlator import AlertCorrelator
from agent_service.graph import IncidentInvestigator
from agent_service.store import IncidentStore
from agent_service.tools.mitre import lookup_mitre_technique
from agent_service.tools.threat_intel import ThreatIntelClient
from contracts.schemas import AlertEvent


def test_threat_intel_distinguishes_private_and_known_malicious_ips() -> None:
    client = ThreatIntelClient(abuseipdb_api_key="")

    private_finding = client.lookup_ip("10.0.1.15")
    assert private_finding.reputation == "clean"

    malicious_finding = client.lookup_ip("185.220.101.45")
    assert malicious_finding.reputation == "malicious"

    hash_finding = client.lookup_hash("44d88612fea8a8f36de82e1278abb02f")
    assert hash_finding.reputation == "malicious"


def test_mitre_lookup_handles_known_and_unknown_techniques() -> None:
    known = lookup_mitre_technique("T1498")
    assert known.tactic == "Impact"
    assert len(known.recommended_actions) >= 1

    unknown = lookup_mitre_technique("T9999")
    assert unknown.tactic == "Unknown"


def test_langgraph_investigator_produces_trace_and_false_positive_verdict() -> None:
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))
    investigator = IncidentInvestigator(
        threat_intel=ThreatIntelClient(abuseipdb_api_key=""),
        groq_api_key="",
    )

    benign_inc = store.ingest_alert(
        AlertEvent(
            timestamp=datetime(2026, 12, 9, 2, 0, 0, tzinfo=UTC),
            src_ip="10.0.5.42",
            dst_ip="10.0.1.15",
            dst_port=443,
            attack_class="BENIGN",
            mitre_technique=None,
            severity="low",
            confidence=0.98,
        )
    )

    report = investigator.investigate(benign_inc)
    assert report.is_likely_false_positive is True
    assert report.contextual_severity == "low"
    assert report.analysis_mode == "heuristic"
    assert [step.node for step in report.trace] == [
        "collect_evidence",
        "enrich_threat_intel",
        "map_mitre_context",
        "synthesize_report",
    ]


def test_langgraph_investigator_flags_low_confidence_and_hash_evidence() -> None:
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))
    investigator = IncidentInvestigator(
        threat_intel=ThreatIntelClient(abuseipdb_api_key=""),
        groq_api_key="",
    )

    inc = store.ingest_alert(
        AlertEvent(
            timestamp=datetime(2026, 12, 9, 2, 5, 0, tzinfo=UTC),
            src_ip="203.0.113.77",
            dst_ip="10.0.3.22",
            dst_port=8443,
            attack_class="PortScan",
            mitre_technique="T1046",
            severity="low",
            confidence=0.41,
            raw_metadata={"sha256": "44d88612fea8a8f36de82e1278abb02f"},
        )
    )

    report = investigator.investigate(inc)
    assert report.is_likely_false_positive is False
    assert report.contextual_severity == "critical" or report.contextual_severity == "high"
    assert len(report.threat_intel_findings) == 2
    assert report.requires_human_approval is True
