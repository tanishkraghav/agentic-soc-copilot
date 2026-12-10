"""Unit and integration tests for the ML detection service."""

from pathlib import Path

from agent_service.correlator import AlertCorrelator
from agent_service.graph import IncidentInvestigator
from agent_service.store import IncidentStore
from agent_service.tools.threat_intel import ThreatIntelClient
from detection_service.dataset import generate_labeled_flows
from detection_service.eval_baseline import evaluate_split
from detection_service.main import health, predict_single, replay_realistic_traffic
from detection_service.model import IntrusionDetector


def test_detector_predicts_valid_alerts_with_confidence(tmp_path: Path) -> None:
    detector = IntrusionDetector(unknown_confidence_threshold=0.60)
    detector.fit_default_baseline(seed=42)

    flows, _ = generate_labeled_flows(
        counts_by_class={"BENIGN": 4, "DDoS": 3, "SSH-Patator": 2},
        seed=99,
    )
    alerts = detector.predict_flows(flows)
    assert len(alerts) == 9
    assert all(0.0 <= a.confidence <= 1.0 for a in alerts)

    model_file = tmp_path / "detector.joblib"
    detector.save(model_file)
    reloaded = IntrusionDetector.load(model_file)
    reloaded_alerts = reloaded.predict_flows(flows)
    assert [a.attack_class for a in reloaded_alerts] == [a.attack_class for a in alerts]


def test_low_confidence_threshold_routes_to_unknown() -> None:
    detector = IntrusionDetector(unknown_confidence_threshold=0.999)
    detector.fit_default_baseline(seed=42)

    flows, _ = generate_labeled_flows(counts_by_class={"PortScan": 2}, seed=11)
    # Force an ambiguous flow near boundary
    ambiguous = flows[0].model_copy(
        update={
            "dst_port": 8080,
            "flow_duration_ms": 120.0,
            "total_fwd_packets": 8,
            "total_bwd_packets": 5,
            "fwd_packet_len_mean": 180.0,
            "bwd_packet_len_mean": 210.0,
        }
    )
    alerts = detector.predict_flows([ambiguous])
    assert alerts[0].attack_class == "Unknown"
    assert alerts[0].mitre_technique is None


def test_imbalanced_baseline_evaluation_metrics() -> None:
    detector = IntrusionDetector(unknown_confidence_threshold=0.60)
    detector.fit_default_baseline(seed=42)

    imbalanced = evaluate_split(
        detector,
        split_name="realistic_90pct_benign",
        counts_by_class={
            "BENIGN": 180,
            "DDoS": 6,
            "SSH-Patator": 4,
            "PortScan": 4,
            "WebAttack": 3,
            "Remote-Scan": 3,
        },
        seed=202,
    )
    assert imbalanced.accuracy >= 0.90
    assert imbalanced.false_positive_rate <= 0.05


def test_detection_api_and_end_to_end_agent_pipeline() -> None:
    assert health()["model_trained"] is True

    flows, _ = generate_labeled_flows(counts_by_class={"DDoS": 1}, seed=7)
    single_alert = predict_single(flows[0], forward_to_agent=False)
    assert single_alert.attack_class == "DDoS"
    assert single_alert.mitre_technique == "T1498"

    replay = replay_realistic_traffic(forward_to_agent=False)
    assert replay.scored_flows == 24

    # End-to-end: feed detector alerts into Agent correlator + LangGraph investigator
    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))
    for alert in replay.alerts:
        store.ingest_alert(alert)

    incidents = store.list_incidents()
    assert len(incidents) <= 8

    investigator = IncidentInvestigator(
        threat_intel=ThreatIntelClient(abuseipdb_api_key=""),
        groq_api_key="",
    )
    reports = [investigator.investigate(inc) for inc in incidents]
    for rep in reports:
        store.save_report(rep)

    assert len(store.list_incidents(status="awaiting_approval")) >= 3
    assert len(store.list_incidents(status="dismissed")) >= 1
