# System Architecture

## Overview

Agentic SOC Copilot separates **detection** (high-throughput ML scoring) from **investigation** (context-aware reasoning, correlation, and human-in-the-loop response).

## End-to-End Data Flow

1. **Detection (`services/detection` or Mock Stream)**
   - Ingests CICIDS2017 replay or live packet captures.
   - Emits normalized `AlertEvent` JSON containing network metadata (`src_ip`, `dst_ip`, `dst_port`), classification (`attack_class`), `mitre_technique`, baseline `severity`, and model `confidence` (`0.0` to `1.0`).

2. **Ingestion & Correlation (`services/agent`)**
   - Validates incoming payloads against `contracts.schemas.AlertEvent`.
   - Groups related alerts within a configurable time window (default: 300s) by `src_ip` / target context into a single `Incident` to eliminate alert fatigue.
   - Routes low-confidence predictions (`confidence < AGENT_CONFIDENCE_THRESHOLD`) as `requires_investigation = True` (`unknown` / uncertain) rather than forcing a closed-set label.

3. **Agentic Investigation (`services/agent` — LangGraph)**
   - Pulls correlated alerts and session context.
   - Queries threat intelligence tools for `src_ip` / hashes.
   - Re-evaluates contextual severity (e.g., repeated bursts or high-value port targeting).
   - Produces a structured `InvestigationReport` with recommended remediation steps.

4. **Human-in-the-Loop Gate & Dashboard (`apps/dashboard`)**
   - No containment action runs automatically without an explicit `ApprovalDecision` from a human analyst.

## Environments & Deployment

- Local development uses `.env` (copied from `.env.example`) and SQLite/in-memory stores.
- Production packaging uses per-service `Dockerfile`s and GitHub Actions CI for linting and automated tests.
