# Contributing & Engineering Workflow

This repository follows standard multi-service engineering practices so contributors can work in parallel without blocking each other.

## Repository Ownership

| Directory | Owner | Purpose |
|---|---|---|
| `contracts/` | Shared (PR review by both) | Canonical schemas (`AlertEvent`, `Incident`, `InvestigationReport`) |
| `services/detection/` | Detection Lead | ML detection pipeline (NEXUS-IDS), confidence scoring, baseline evals |
| `services/agent/` | AI Engineering Lead | Alert correlation, LangGraph triage agent, HITL approval, API |
| `apps/dashboard/` | Frontend Lead | Next.js analyst console |
| `evals/` | Shared | Labeled attack scenarios & triage accuracy benchmarks |
| `docs/` | Shared | Architecture Decision Records (ADRs) & system design docs |

## Branching & Commit Rules

1. **Never commit directly to `main`** once remote protection is enabled.
2. Create a short-lived branch from `main`:
   - `feat/<scope>-<short-description>` (e.g. `feat/agent-langgraph-triage`)
   - `fix/<scope>-<short-description>` (e.g. `fix/correlator-window-edge`)
   - `docs/<short-description>`
3. Use **Conventional Commits**:
   - `feat(agent): add confidence threshold routing`
   - `fix(contracts): enforce confidence bounds [0, 1]`
   - `test(agent): add incident grouping regression tests`
   - `docs(adr): document monorepo contract-first architecture`

## Changing a Shared Contract

Any change to `contracts/` requires:
1. Updating the Pydantic model and regenerating/updating the JSON schema.
2. Running tests in all consuming services (`pytest`).
3. Calling out the schema diff in the PR description.

## Importing `services/detection` with Full History

When merging the upstream `soc-incident-response` repository into `services/detection/`, use `git subtree` so existing commit history and authorship stay intact:

```bash
git remote add nexus-ids https://github.com/Aahanaaa13/soc-incident-response.git
git subtree add --prefix=services/detection nexus-ids main
```
