# ADR 0001: Monorepo Structure & Contract-First Service Integration

- **Status:** Accepted
- **Date:** 2026-12-02

## Context

The Agentic SOC Copilot combines three distinct components:
1. An ML intrusion detection layer (`NEXUS-IDS`) producing network/log alerts.
2. An agentic triage service (`services/agent`) that correlates alerts into incidents, investigates uncertain or high-risk cases, generates reports, and pauses for human approval.
3. A Next.js analyst console (`apps/dashboard`) for incident review and approval.

Contributors work on these components asynchronously. Without an explicit boundary, changes in one component frequently break downstream consumers or block parallel work.

## Decision

1. **Monorepo with clear service boundaries:**
   - `contracts/` holds canonical Pydantic schemas and JSON Schema definitions.
   - `services/detection/` holds the ML detection service (to be imported from `soc-incident-response` via `git subtree` to preserve commit history).
   - `services/agent/` holds the FastAPI + LangGraph triage service.
   - `apps/dashboard/` holds the Next.js frontend.
   - `evals/` holds labeled scenarios and evaluation runners.

2. **Contract-First Development:**
   - `services/agent` consumes `AlertEvent` payloads defined in `contracts/`.
   - Until `services/detection` exposes the live endpoint with `confidence`, `services/agent` runs against a deterministic mock alert generator and an adapter layer that enforces the exact `AlertEvent` contract.

## Consequences

- Agent development, testing, and evaluation proceed immediately without blocking on upstream detection changes.
- Integrating `NEXUS-IDS` later only requires mapping its detector payload into `AlertEvent` (adding `confidence` from `predict_proba()`).
- Both contributors maintain clear ownership per directory and commit history.
