"""End-to-end benchmark: ML Detection -> Alert Correlator -> LangGraph Triage."""

from __future__ import annotations

import time

from agent_service.correlator import AlertCorrelator
from agent_service.graph import IncidentInvestigator
from agent_service.store import IncidentStore
from agent_service.tools.threat_intel import ThreatIntelClient
from detection_service.dataset import generate_labeled_flows
from detection_service.model import IntrusionDetector


def run_benchmark() -> None:
    """Measure alert compression and triage performance across 1,000 benign-heavy flows."""
    detector = IntrusionDetector(unknown_confidence_threshold=0.60)
    detector.fit_default_baseline(seed=42)

    flows, labels = generate_labeled_flows(
        counts_by_class={
            "BENIGN": 900,
            "DDoS": 25,
            "SSH-Patator": 20,
            "PortScan": 25,
            "WebAttack": 15,
            "Remote-Scan": 15,
        },
        seed=202,
    )

    t0 = time.perf_counter()
    alerts = detector.predict_flows(flows)
    flagged_alerts = [
        alert
        for alert in alerts
        if alert.attack_class != "BENIGN" or alert.confidence < 0.60
    ]

    store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))
    for alert in flagged_alerts:
        store.ingest_alert(alert)

    incidents = store.list_incidents()
    investigator = IncidentInvestigator(
        threat_intel=ThreatIntelClient(abuseipdb_api_key=""),
        groq_api_key="",
    )
    reports = [investigator.investigate(inc) for inc in incidents]
    elapsed_ms = (time.perf_counter() - t0) * 1000

    fp_incidents = sum(1 for r in reports if r.is_likely_false_positive)
    actionable_incidents = len(reports) - fp_incidents
    compression_pct = (
        (1.0 - len(incidents) / len(flagged_alerts)) * 100.0 if flagged_alerts else 0.0
    )

    print("End-to-End Pipeline Benchmark (1,000 flows, 90% BENIGN)")
    print(f"  Total Flows Scored:          {len(flows)}")
    print(f"  Flagged Non-Benign Alerts:   {len(flagged_alerts)}")
    print(f"  Correlated Incident Clusters:{len(incidents)} ({compression_pct:.1f}% compression)")
    print(f"  Filtered as False Positive:  {fp_incidents}")
    print(f"  Actionable Analyst Queue:    {actionable_incidents}")
    print(f"  End-to-End Runtime:          {elapsed_ms:.1f} ms")


if __name__ == "__main__":
    run_benchmark()
