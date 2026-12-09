"""Golden evaluation runner for Agentic SOC Copilot triage accuracy."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from agent_service.config import settings
from agent_service.correlator import AlertCorrelator
from agent_service.graph import IncidentInvestigator
from agent_service.store import IncidentStore
from agent_service.tools.threat_intel import ThreatIntelClient
from contracts.schemas import AlertEvent

SCENARIOS_PATH = Path(__file__).parent / "scenarios.json"


def run_evals(*, live_llm: bool = False) -> int:
    """Execute all labeled SOC scenarios and report triage metrics."""
    scenarios = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
    investigator = IncidentInvestigator(
        threat_intel=ThreatIntelClient(abuseipdb_api_key=""),
        groq_api_key=settings.groq_api_key if live_llm else "",
    )

    total = len(scenarios)
    severity_matches = 0
    fp_matches = 0
    unknown_matches = 0
    latencies_ms: list[float] = []
    failures: list[str] = []

    for item in scenarios:
        store = IncidentStore(AlertCorrelator(confidence_threshold=0.60, window_seconds=300))
        incident = None
        for raw_alert in item["alerts"]:
            incident = store.ingest_alert(AlertEvent.model_validate(raw_alert))

        assert incident is not None
        t0 = time.perf_counter()
        report = investigator.investigate(incident)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        latencies_ms.append(elapsed_ms)

        sev_ok = report.contextual_severity == item["expected_severity"]
        fp_ok = report.is_likely_false_positive == item["expected_false_positive"]
        unk_ok = incident.requires_unknown_triage == item["expected_unknown_triage"]

        severity_matches += int(sev_ok)
        fp_matches += int(fp_ok)
        unknown_matches += int(unk_ok)

        if not (sev_ok and fp_ok and unk_ok):
            failures.append(
                f"{item['scenario_id']}: got severity={report.contextual_severity} "
                f"(exp {item['expected_severity']}), fp={report.is_likely_false_positive} "
                f"(exp {item['expected_false_positive']}), "
                f"unknown={incident.requires_unknown_triage} "
                f"(exp {item['expected_unknown_triage']})"
            )

    avg_ms = sum(latencies_ms) / len(latencies_ms)
    mode_label = "live-llm" if live_llm else "heuristic"
    print(f"Evaluated {total} SOC scenarios [{mode_label}] (avg latency: {avg_ms:.2f} ms)")
    print(f"  Severity Accuracy:        {severity_matches}/{total}")
    print(f"  False-Positive Accuracy:  {fp_matches}/{total}")
    print(f"  Unknown-Triage Accuracy:  {unknown_matches}/{total}")

    if failures:
        print("Failures:")
        for line in failures:
            print(f"  - {line}")
        return 1

    print("All golden eval checks passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Agentic SOC Copilot golden evaluations.")
    parser.add_argument(
        "--live-llm",
        action="store_true",
        help="Use GROQ_API_KEY from .env instead of deterministic offline mode.",
    )
    args = parser.parse_args()
    return run_evals(live_llm=args.live_llm)


if __name__ == "__main__":
    sys.exit(main())
