# Agentic SOC Copilot

An open-source AI Security Operations Center (SOC) Copilot that pairs ML network intrusion detection with an agentic investigation and triage workflow.

## Architecture

```mermaid
flowchart LR
    D["Detection Service<br/>(NEXUS-IDS / Mock Stream)"] -->|AlertEvent JSON| I["Ingestion & Correlator<br/>(FastAPI)"]
    I -->|Grouped Incident| A["LangGraph Triage Agent"]
    A -->|Lookup IPs / Hashes| TI["Threat Intel Tool"]
    A -->|Map Tactics| MITRE["MITRE ATT&CK Context"]
    A -->|Report + Severity| H["Human Approval Gate"]
    H -->|Analyst Decision| UI["Analyst Dashboard<br/>(Next.js)"]
```

## Repository Structure

```text
agentic-soc-copilot/
├── contracts/               # Shared Pydantic + JSON schemas (single source of truth)
├── services/
│   ├── agent/               # FastAPI + LangGraph triage service (active development)
│   └── detection/           # Reserved for NEXUS-IDS detection service (git subtree)
├── apps/
│   └── dashboard/           # Reserved for Next.js analyst console
├── evals/                   # Labeled attack scenarios & agent triage benchmarks
├── docs/
│   ├── adr/                 # Architecture Decision Records
│   └── architecture.md      # System design and data flow
└── .github/                 # CI workflows & PR templates
```

## Quickstart (Agent Service + Mock Alert Stream)

```bash
cd services/agent
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest

# Start the API server
uvicorn agent_service.main:app --reload --port 8000
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for branching, commit conventions, and how `services/detection` is integrated.
