"""FastAPI entrypoint for the ML detection service."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from contracts.schemas import AlertEvent
from detection_service.dataset import generate_labeled_flows
from detection_service.features import FlowRecord
from detection_service.model import IntrusionDetector

logger = logging.getLogger(__name__)

AGENT_API_URL = os.getenv("AGENT_API_URL", "http://localhost:8000").rstrip("/")
CONFIDENCE_THRESHOLD = float(os.getenv("AGENT_CONFIDENCE_THRESHOLD", "0.60"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]

detector = IntrusionDetector(unknown_confidence_threshold=CONFIDENCE_THRESHOLD)
detector.fit_default_baseline(seed=42)

app = FastAPI(
    title="Agentic SOC Copilot — Detection Service",
    version="0.1.0",
    description="ML flow scoring service emitting normalized AlertEvent payloads.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictBatchRequest(BaseModel):
    """Batch prediction payload with optional forwarding to the Agent service."""

    flows: list[FlowRecord] = Field(..., min_length=1)
    forward_to_agent: bool = False


class PredictBatchResponse(BaseModel):
    """Response summarizing scored flows and optional agent forwarding results."""

    scored_flows: int
    forwarded_count: int
    alerts: list[AlertEvent]
    forwarding_errors: list[str] = Field(default_factory=list)


def _forward_alerts_to_agent(alerts: list[AlertEvent], agent_url: str) -> tuple[int, list[str]]:
    forwarded = 0
    errors: list[str] = []
    with httpx.Client(timeout=4.0) as client:
        for alert in alerts:
            try:
                resp = client.post(
                    f"{agent_url}/alerts",
                    json=alert.model_dump(mode="json"),
                )
                resp.raise_for_status()
                forwarded += 1
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed forwarding alert %s: %s", alert.alert_id, exc)
                errors.append(f"{alert.alert_id}: {exc}")
    return forwarded, errors


@app.get("/", include_in_schema=False)
def root_redirect() -> RedirectResponse:
    """Redirect root URL to interactive Swagger documentation."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict[str, Any]:
    """Liveness and model readiness endpoint."""
    return {
        "status": "ok",
        "service": "detection",
        "model_trained": detector.is_trained,
        "unknown_threshold": detector.unknown_confidence_threshold,
    }


@app.post("/predict", response_model=AlertEvent)
def predict_single(flow: FlowRecord, forward_to_agent: bool = False) -> AlertEvent:
    """Score a single FlowRecord and optionally forward the AlertEvent to the Agent."""
    alert = detector.predict_flows([flow])[0]
    if forward_to_agent:
        _forward_alerts_to_agent([alert], AGENT_API_URL)
    return alert


@app.post("/predict/batch", response_model=PredictBatchResponse)
def predict_batch(payload: PredictBatchRequest) -> PredictBatchResponse:
    """Score a batch of FlowRecord objects and optionally forward to the Agent service."""
    alerts = detector.predict_flows(payload.flows)
    forwarded = 0
    errors: list[str] = []
    if payload.forward_to_agent:
        forwarded, errors = _forward_alerts_to_agent(alerts, AGENT_API_URL)

    return PredictBatchResponse(
        scored_flows=len(alerts),
        forwarded_count=forwarded,
        alerts=alerts,
        forwarding_errors=errors,
    )


@app.post("/replay", response_model=PredictBatchResponse)
def replay_realistic_traffic(forward_to_agent: bool = False) -> PredictBatchResponse:
    """Generate a realistic benign-heavy flow stream, score it, and optionally forward."""
    flows, _ = generate_labeled_flows(
        counts_by_class={
            "BENIGN": 12,
            "DDoS": 5,
            "SSH-Patator": 3,
            "PortScan": 2,
            "Remote-Scan": 2,
        },
        seed=303,
        base_time=datetime.now(UTC),
    )
    alerts = detector.predict_flows(flows)
    forwarded = 0
    errors: list[str] = []
    if forward_to_agent:
        forwarded, errors = _forward_alerts_to_agent(alerts, AGENT_API_URL)

    return PredictBatchResponse(
        scored_flows=len(alerts),
        forwarded_count=forwarded,
        alerts=alerts,
        forwarding_errors=errors,
    )
