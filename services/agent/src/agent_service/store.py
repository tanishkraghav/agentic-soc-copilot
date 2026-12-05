"""In-memory incident and approval store (replaceable with SQLite/Postgres)."""

from __future__ import annotations

from agent_service.correlator import AlertCorrelator
from contracts.schemas import AlertEvent, ApprovalDecision, Incident, IncidentStatus


class IncidentStore:
    """Stores correlated incidents and analyst approval decisions."""

    def __init__(self, correlator: AlertCorrelator | None = None) -> None:
        self.correlator = correlator or AlertCorrelator()
        self._incidents: dict[str, Incident] = {}
        self._approvals: list[ApprovalDecision] = []

    def ingest_alert(self, alert: AlertEvent) -> Incident:
        """Correlate an alert into an existing incident or open a new one."""
        for inc_id, incident in self._incidents.items():
            if self.correlator.matches_incident(incident, alert):
                updated = self.correlator.build_incident(
                    alerts=[*incident.alerts, alert],
                    existing=incident,
                )
                self._incidents[inc_id] = updated
                return updated

        created = self.correlator.build_incident(alerts=[alert])
        self._incidents[created.incident_id] = created
        return created

    def list_incidents(self, status: IncidentStatus | None = None) -> list[Incident]:
        """Return incidents newest-first, optionally filtered by status."""
        items = list(self._incidents.values())
        if status is not None:
            items = [item for item in items if item.status == status]
        return sorted(items, key=lambda item: item.updated_at, reverse=True)

    def get_incident(self, incident_id: str) -> Incident | None:
        """Return a single incident by ID."""
        return self._incidents.get(incident_id)

    def record_decision(self, decision: ApprovalDecision) -> Incident | None:
        """Apply an analyst approval/rejection to an incident."""
        incident = self._incidents.get(decision.incident_id)
        if incident is None:
            return None

        new_status: IncidentStatus = (
            "resolved" if decision.decision == "approve" else "dismissed"
        )
        updated = incident.model_copy(
            update={"status": new_status, "updated_at": decision.decided_at}
        )
        self._incidents[decision.incident_id] = updated
        self._approvals.append(decision)
        return updated
