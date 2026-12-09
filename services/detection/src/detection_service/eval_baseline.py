"""Baseline detector evaluation comparing balanced vs benign-heavy traffic."""

from __future__ import annotations

from dataclasses import dataclass

from sklearn.metrics import accuracy_score, f1_score

from detection_service.dataset import generate_labeled_flows
from detection_service.model import IntrusionDetector


@dataclass(frozen=True)
class BaselineMetrics:
    """Summary metrics for a detector evaluation split."""

    split_name: str
    total_flows: int
    benign_ratio: float
    accuracy: float
    macro_f1: float
    false_positive_rate: float
    unknown_flagged_count: int


def evaluate_split(
    detector: IntrusionDetector,
    *,
    split_name: str,
    counts_by_class: dict[str, int],
    seed: int,
) -> BaselineMetrics:
    """Evaluate a trained detector on a specified class distribution."""
    flows, y_true = generate_labeled_flows(counts_by_class=counts_by_class, seed=seed)
    alerts = detector.predict_flows(flows)

    y_pred = [a.raw_metadata["predicted_raw_class"] for a in alerts]
    acc = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))

    benign_indices = [i for i, label in enumerate(y_true) if label == "BENIGN"]
    benign_fp = sum(1 for i in benign_indices if y_pred[i] != "BENIGN")
    fpr = benign_fp / len(benign_indices) if benign_indices else 0.0
    unknown_count = sum(1 for a in alerts if a.attack_class == "Unknown")

    return BaselineMetrics(
        split_name=split_name,
        total_flows=len(y_true),
        benign_ratio=len(benign_indices) / len(y_true),
        accuracy=round(acc, 4),
        macro_f1=round(macro_f1, 4),
        false_positive_rate=round(fpr, 4),
        unknown_flagged_count=unknown_count,
    )


def main() -> None:
    """Train detector and print balanced vs realistic imbalanced evaluation metrics."""
    detector = IntrusionDetector(unknown_confidence_threshold=0.60)
    detector.fit_default_baseline(seed=42)

    balanced = evaluate_split(
        detector,
        split_name="balanced_test",
        counts_by_class={
            "BENIGN": 100,
            "DDoS": 100,
            "SSH-Patator": 100,
            "PortScan": 100,
            "WebAttack": 100,
            "Remote-Scan": 100,
        },
        seed=101,
    )

    imbalanced = evaluate_split(
        detector,
        split_name="realistic_90pct_benign",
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

    for report in (balanced, imbalanced):
        print(f"[{report.split_name}] flows={report.total_flows} "
              f"benign={report.benign_ratio:.1%} acc={report.accuracy:.4f} "
              f"macro_f1={report.macro_f1:.4f} fpr={report.false_positive_rate:.4f} "
              f"unknown_flagged={report.unknown_flagged_count}")


if __name__ == "__main__":
    main()
