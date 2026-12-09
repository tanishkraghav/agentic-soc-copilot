# Agentic SOC Copilot

An open-source AI Security Operations Center (SOC) Copilot that pairs ML network intrusion detection with a LangGraph investigation workflow, SQLite persistence, and a Next.js analyst workbench — **designed to run cleanly without Docker**.

## Live Deployment

- **SOC Analyst Console (Vercel):** https://agentic-soc-copilot-beta.vercel.app
- **Agent + LangGraph API (Render):** https://soc-copilot-agent.onrender.com/docs
- **Detection ML Service (Render):** https://soc-copilot-detection.onrender.com/docs

*(Note: Backend services run on Render's free tier and may take ~50s to wake on the first request after inactivity.)*

## Architecture

```mermaid
flowchart LR
    D["Detection Service (:8001)<br/>RandomForest + Confidence"] -->|AlertEvent JSON| I["Agent Service (:8000)<br/>Correlator + SQLite"]
    I -->|Grouped Incident| A["LangGraph Triage Agent<br/>(Threat Intel + MITRE + Groq/Heuristic)"]
    A -->|InvestigationReport + Trace| H["Human Approval Gate"]
    H -->|Approve / Dismiss| UI["Analyst Dashboard (:3000)<br/>(Next.js)"]
```

## Repository Structure

```text
agentic-soc-copilot/
├── contracts/               # Shared Pydantic + JSON schemas (single source of truth)
├── services/
│   ├── agent/               # FastAPI + LangGraph triage + SQLite persistence (:8000)
│   └── detection/           # ML intrusion detector + imbalanced evals (:8001)
├── apps/
│   └── dashboard/           # Next.js analyst console (:3000)
├── evals/                   # Labeled attack scenarios & agent triage benchmarks
├── scripts/
│   └── dev.ps1              # One-command local launcher (no Docker needed)
├── docs/
│   ├── adr/                 # Architecture Decision Records
│   └── architecture.md      # System design and data flow
└── .github/                 # CI workflows & PR templates
```

## Quickstart (Local — No Docker Required)

### 1. Python Backend (`agent` + `detection`)

```powershell
cd D:\remotion\agentic-soc-copilot
python -m venv .venv
.\.venv\Scripts\pip.exe install -e . -e "./services/agent[dev]" -e "./services/detection[dev]"

# Run checks & evaluations
.\.venv\Scripts\ruff.exe check contracts services/agent services/detection evals
.\.venv\Scripts\pytest.exe services/agent/tests services/detection/tests -v
.\.venv\Scripts\python.exe -m detection_service.eval_baseline
.\.venv\Scripts\python.exe evals/run_evals.py
.\.venv\Scripts\python.exe evals/benchmark_e2e.py
```

See [docs/benchmarks.md](docs/benchmarks.md) for observed accuracy, imbalanced FPR, and alert compression results.

### 2. Next.js Dashboard

```powershell
cd D:\remotion\agentic-soc-copilot\apps\dashboard
npm install
```

### 3. Launch Full Stack in One Command

```powershell
cd D:\remotion\agentic-soc-copilot
.\scripts\dev.ps1
```

Then open **`http://localhost:3000`** (and click **Replay ML Stream & Triage**).
To enable live Groq LLM synthesis instead of the offline heuristic mode, copy `.env.example` to `.env` and set `GROQ_API_KEY`.
