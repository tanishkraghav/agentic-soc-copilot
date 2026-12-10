"""Alert-to-incident correlation and contextual severity calculation."""

from __future__ import annotations

from datetime import timedelta

from contracts.schemas import AlertEvent, Incident, Severity

_SEVERITY_ORDER: tuple[Severity, ...] = ("low", "medium", "high", "critical")
_SENSITIVE_PORTS: frozenset[int] = frozenset({22, 23, 3389, 445, 1433, 5432})


def _max_severity(severities: list[Severity]) -> Severity:
    """Return the highest severity level present in a list."""
    best_idx = max(_SEVERITY_ORDER.index(sev) for sev in severities)
    return _SEVERITY_ORDER[best_idx]


def _bump_severity(severity: Severity, steps: int = 1) -> Severity:
    """Escalate severity by N steps, capped at critical."""
    idx = min(len(_SEVERITY_ORDER) - 1, _SEVERITY_ORDER.index(severity) + steps)
    return _SEVERITY_ORDER[idx]


def compute_contextual_severity(alerts: list[AlertEvent]) -> Severity:
    """Adjust base severity using burst volume and sensitive target ports."""
    base = _max_severity([a.severity for a in alerts])
    bump = 0

    if len(alerts) >= 5:
        bump += 2
    elif len(alerts) >= 3:
        bump += 1

    if any(a.dst_port in _SENSITIVE_PORTS and a.attack_class.upper() != "BENIGN" for a in alerts):
        bump = max(bump, 1)

    return _bump_severity(base, steps=bump)


class AlertCorrelator:
    """Groups incoming alerts into incidents by source IP within a time window."""

    def __init__(
        self,
        confidence_threshold: float = 0.60,
        window_seconds: int = 300,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.window = timedelta(seconds=window_seconds)

    def _is_low_confidence_or_unknown(self, alert: AlertEvent) -> bool:
        return (
            alert.confidence < self.confidence_threshold
            or alert.attack_class.strip().lower() == "unknown"
        )

    def matches_incident(self, incident: Incident, alert: AlertEvent) -> bool:
        """Return True if the alert belongs to an existing active incident."""
        if incident.status in {"resolved", "dismissed"}:
            return False
        if incident.src_ip != alert.src_ip:
            return False
        latest_alert_ts = (
            max(a.timestamp for a in incident.alerts)
            if incident.alerts
            else incident.updated_at
        )
        delta = abs(alert.timestamp - latest_alert_ts)
        return delta <= self.window

    def build_incident(
        self, alerts: list[AlertEvent], existing: Incident | None = None
    ) -> Incident:
        """Create or recompute an Incident from its correlated alerts."""
        sorted_alerts = sorted(alerts, key=lambda a: a.timestamp)
        target_ips = sorted({a.dst_ip for a in sorted_alerts})
        attack_classes = sorted({a.attack_class for a in sorted_alerts})
        mitre_techniques = sorted(
            {a.mitre_technique for a in sorted_alerts if a.mitre_technique}
        )
        confidences = [a.confidence for a in sorted_alerts]
        base_severity = _max_severity([a.severity for a in sorted_alerts])
        contextual_severity = compute_contextual_severity(sorted_alerts)
        requires_unknown = any(self._is_low_confidence_or_unknown(a) for a in sorted_alerts)

        if existing is None:
            return Incident(
                created_at=sorted_alerts[0].timestamp,
                updated_at=sorted_alerts[-1].timestamp,
                src_ip=sorted_alerts[0].src_ip,
                target_ips=target_ips,
                attack_classes=attack_classes,
                mitre_techniques=mitre_techniques,
                alert_count=len(sorted_alerts),
                min_confidence=min(confidences),
                avg_confidence=round(sum(confidences) / len(confidences), 4),
                requires_unknown_triage=requires_unknown,
                base_severity=base_severity,
                contextual_severity=contextual_severity,
                status="open",
                alerts=sorted_alerts,
            )

        return existing.model_copy(
            update={
                "updated_at": sorted_alerts[-1].timestamp,
                "target_ips": target_ips,
                "attack_classes": attack_classes,
                "mitre_techniques": mitre_techniques,
                "alert_count": len(sorted_alerts),
                "min_confidence": min(confidences),
                "avg_confidence": round(sum(confidences) / len(confidences), 4),
                "requires_unknown_triage": requires_unknown,
                "base_severity": base_severity,
                "contextual_severity": contextual_severity,
                "alerts": sorted_alerts,
            }
        )
