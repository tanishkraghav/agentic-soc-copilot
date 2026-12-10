"""ML intrusion detector emitting canonical AlertEvent payloads with confidence scores."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier

from contracts.schemas import AlertEvent, Severity
from detection_service.dataset import generate_labeled_flows
from detection_service.features import FlowRecord, flows_to_matrix

_CLASS_TO_MITRE: dict[str, str | None] = {
    "BENIGN": None,
    "DDoS": "T1498",
    "SSH-Patator": "T1110",
    "PortScan": "T1046",
    "WebAttack": "T1190",
    "Remote-Scan": "T1021",
}

_CLASS_TO_SEVERITY: dict[str, Severity] = {
    "BENIGN": "low",
    "DDoS": "high",
    "SSH-Patator": "medium",
    "PortScan": "low",
    "WebAttack": "high",
    "Remote-Scan": "medium",
}


class IntrusionDetector:
    """RandomForest flow classifier producing AlertEvent objects with confidence."""

    def __init__(
        self,
        *,
        unknown_confidence_threshold: float = 0.60,
        random_state: int = 42,
    ) -> None:
        self.unknown_confidence_threshold = unknown_confidence_threshold
        self.classifier = RandomForestClassifier(
            n_estimators=100,
            max_depth=6,
            min_samples_leaf=5,
            max_features="sqrt",
            class_weight="balanced",
            random_state=random_state,
            n_jobs=1,
        )
        self.is_trained = False

    def fit(self, flows: list[FlowRecord], labels: list[str]) -> None:
        """Fit classifier on labeled network flow records."""
        x = flows_to_matrix(flows)
        self.classifier.fit(x, labels)
        self.is_trained = True

    def fit_default_baseline(self, seed: int = 42) -> None:
        """Train on a realistic benign-heavy synthetic CICIDS-style dataset."""
        flows, labels = generate_labeled_flows(
            counts_by_class={
                "BENIGN": 600,
                "DDoS": 90,
                "SSH-Patator": 90,
                "PortScan": 90,
                "WebAttack": 60,
                "Remote-Scan": 70,
            },
            seed=seed,
        )
        self.fit(flows, labels)

    def predict_flows(self, flows: list[FlowRecord]) -> list[AlertEvent]:
        """Score flow records and convert predictions into canonical AlertEvent contracts."""
        if not self.is_trained:
            raise RuntimeError("Detector must be trained before calling predict_flows().")
        if not flows:
            return []

        x = flows_to_matrix(flows)
        probs = self.classifier.predict_proba(x)
        classes: np.ndarray = self.classifier.classes_

        alerts: list[AlertEvent] = []
        for flow, row_probs in zip(flows, probs, strict=True):
            best_idx = int(np.argmax(row_probs))
            raw_label = str(classes[best_idx])
            confidence = round(float(row_probs[best_idx]), 4)

            is_uncertain = confidence < self.unknown_confidence_threshold
            attack_class = "Unknown" if is_uncertain else raw_label
            mitre = None if is_uncertain else _CLASS_TO_MITRE.get(raw_label)
            severity: Severity = (
                "medium" if is_uncertain else _CLASS_TO_SEVERITY.get(raw_label, "medium")
            )

            alerts.append(
                AlertEvent(
                    timestamp=flow.timestamp,
                    src_ip=flow.src_ip,
                    dst_ip=flow.dst_ip,
                    dst_port=flow.dst_port,
                    protocol=flow.protocol,
                    attack_class=attack_class,
                    mitre_technique=mitre,
                    severity=severity,
                    confidence=confidence,
                    source_system="nexus-ids-ml",
                    raw_metadata={
                        "predicted_raw_class": raw_label,
                        "flow_duration_ms": flow.flow_duration_ms,
                        "packets_per_sec": flow.packets_per_sec,
                    },
                )
            )
        return alerts

    def save(self, path: str | Path) -> None:
        """Persist trained classifier to disk via joblib."""
        joblib.dump(
            {
                "classifier": self.classifier,
                "unknown_confidence_threshold": self.unknown_confidence_threshold,
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path) -> IntrusionDetector:
        """Load persisted classifier from disk."""
        payload = joblib.load(path)
        instance = cls(
            unknown_confidence_threshold=float(payload["unknown_confidence_threshold"])
        )
        instance.classifier = payload["classifier"]
        instance.is_trained = True
        return instance
