"""SQLite-backed incident, investigation report, and approval store."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import Lock

from agent_service.correlator import AlertCorrelator
from contracts.schemas import (
    AlertEvent,
    ApprovalDecision,
    Incident,
    IncidentStatus,
    InvestigationReport,
)


class IncidentStore:
    """Persists correlated incidents, investigation reports, and analyst decisions in SQLite."""

    def __init__(
        self,
        correlator: AlertCorrelator | None = None,
        db_path: str | Path = ":memory:",
    ) -> None:
        self.correlator = correlator or AlertCorrelator()
        self.db_path = str(db_path)
        self._lock = Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    incident_id TEXT PRIMARY KEY,
                    generated_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id TEXT NOT NULL,
                    decided_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )

    def reset(self) -> None:
        """Delete all stored incidents, reports, and approvals (used in tests/dev)."""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM approvals")
            self._conn.execute("DELETE FROM reports")
            self._conn.execute("DELETE FROM incidents")

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        with self._lock:
            self._conn.close()

    def _load_all_incidents_unlocked(self) -> list[Incident]:
        rows = self._conn.execute("SELECT payload FROM incidents").fetchall()
        return [Incident.model_validate_json(row[0]) for row in rows]

    def _upsert_incident_unlocked(self, incident: Incident) -> None:
        self._conn.execute(
            """
            INSERT INTO incidents (incident_id, updated_at, status, payload)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(incident_id) DO UPDATE SET
                updated_at = excluded.updated_at,
                status = excluded.status,
                payload = excluded.payload
            """,
            (
                incident.incident_id,
                incident.updated_at.isoformat(),
                incident.status,
                incident.model_dump_json(),
            ),
        )

    def ingest_alert(self, alert: AlertEvent) -> Incident:
        """Correlate an alert into an existing incident or open a new one."""
        with self._lock, self._conn:
            for incident in self._load_all_incidents_unlocked():
                if self.correlator.matches_incident(incident, alert):
                    updated = self.correlator.build_incident(
                        alerts=[*incident.alerts, alert],
                        existing=incident,
                    )
                    self._upsert_incident_unlocked(updated)
                    return updated

            created = self.correlator.build_incident(alerts=[alert])
            self._upsert_incident_unlocked(created)
            return created

    def list_incidents(self, status: IncidentStatus | None = None) -> list[Incident]:
        """Return incidents prioritized by active status and severity, newest-first."""
        status_rank: dict[str, int] = {
            "awaiting_approval": 0,
            "open": 1,
            "investigating": 2,
            "resolved": 3,
            "dismissed": 4,
        }
        severity_rank: dict[str, int] = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
        }
        with self._lock:
            if status is None:
                rows = self._conn.execute("SELECT payload FROM incidents").fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT payload FROM incidents WHERE status = ?",
                    (status,),
                ).fetchall()
        items = [Incident.model_validate_json(row[0]) for row in rows]
        return sorted(
            items,
            key=lambda item: (
                status_rank.get(item.status, 9),
                severity_rank.get(item.contextual_severity, 9),
                -item.updated_at.timestamp(),
            ),
        )

    def get_incident(self, incident_id: str) -> Incident | None:
        """Return a single incident by ID."""
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM incidents WHERE incident_id = ?",
                (incident_id,),
            ).fetchone()
        return Incident.model_validate_json(row[0]) if row else None

    def save_report(self, report: InvestigationReport) -> Incident | None:
        """Persist a report; auto-dismiss likely false positives or queue for approval."""
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT payload FROM incidents WHERE incident_id = ?",
                (report.incident_id,),
            ).fetchone()
            if row is None:
                return None

            incident = Incident.model_validate_json(row[0])
            next_status: IncidentStatus = (
                "dismissed" if report.is_likely_false_positive else "awaiting_approval"
            )
            updated = incident.model_copy(
                update={
                    "contextual_severity": report.contextual_severity,
                    "status": next_status,
                    "updated_at": report.generated_at,
                }
            )
            self._conn.execute(
                """
                INSERT INTO reports (incident_id, generated_at, payload)
                VALUES (?, ?, ?)
                ON CONFLICT(incident_id) DO UPDATE SET
                    generated_at = excluded.generated_at,
                    payload = excluded.payload
                """,
                (
                    report.incident_id,
                    report.generated_at.isoformat(),
                    report.model_dump_json(),
                ),
            )
            self._upsert_incident_unlocked(updated)
            return updated

    def get_report(self, incident_id: str) -> InvestigationReport | None:
        """Return the investigation report for an incident if available."""
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM reports WHERE incident_id = ?",
                (incident_id,),
            ).fetchone()
        return InvestigationReport.model_validate_json(row[0]) if row else None

    def list_reports(self) -> list[InvestigationReport]:
        """Return all stored investigation reports."""
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM reports").fetchall()
        return [InvestigationReport.model_validate_json(row[0]) for row in rows]

    def list_decisions(self) -> list[ApprovalDecision]:
        """Return all recorded analyst approval decisions newest-first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM approvals ORDER BY id DESC"
            ).fetchall()
        return [ApprovalDecision.model_validate_json(row[0]) for row in rows]

    def record_decision(self, decision: ApprovalDecision) -> Incident | None:
        """Apply an analyst approval/rejection to an incident."""
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT payload FROM incidents WHERE incident_id = ?",
                (decision.incident_id,),
            ).fetchone()
            if row is None:
                return None

            incident = Incident.model_validate_json(row[0])
            new_status: IncidentStatus = (
                "resolved" if decision.decision == "approve" else "dismissed"
            )
            updated = incident.model_copy(
                update={"status": new_status, "updated_at": decision.decided_at}
            )
            self._upsert_incident_unlocked(updated)
            self._conn.execute(
                """
                INSERT INTO approvals (incident_id, decided_at, payload)
                VALUES (?, ?, ?)
                """,
                (
                    decision.incident_id,
                    decision.decided_at.isoformat(),
                    decision.model_dump_json(),
                ),
            )
            return updated
