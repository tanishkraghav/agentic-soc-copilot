# Benchmarks & Evaluations

All metrics below are reproducible directly from the repository without external API keys.

## 1. Golden SOC Triage Suite (`evals/run_evals.py`)

Evaluates 12 labeled SOC scenarios covering DDoS bursts, SSH brute force, low-confidence unknown routing, malicious file hash IOCs, sensitive-port escalation (`22`, `445`, `3389`), and benign false positives.

- **Severity Accuracy:** `12/12`
- **False-Positive Accuracy:** `12/12`
- **Unknown-Triage Accuracy:** `12/12`
- **Average Investigation Latency (offline heuristic mode):** `8.09 ms`

Run locally (or pass `--live-llm` with `GROQ_API_KEY` configured in `.env`):

```powershell
.\.venv\Scripts\python.exe evals/run_evals.py
```

## 2. Detection Balanced vs. Imbalanced Baseline (`detection_service.eval_baseline`)

Evaluates the `RandomForestClassifier` flow detector on both a balanced split (`16.7%` benign) and a realistic benign-heavy split (`90.0%` benign, `1,000` flows):

- **Balanced Test (`600` flows, `16.7%` benign):** `acc = 0.9867`, `macro_f1 = 0.9867`, `fpr = 0.0200`, `unknown_flagged = 9`
- **Realistic Imbalanced Test (`1,000` flows, `90.0%` benign):** `acc = 0.9960`, `macro_f1 = 0.9788`, `fpr = 0.0033`, `unknown_flagged = 11`

## 3. End-to-End Pipeline Benchmark (`evals/benchmark_e2e.py`)

Runs `1,000` realistic flows (`900` benign + `100` attack flows) through `IntrusionDetector` -> `AlertCorrelator` -> `IncidentInvestigator`:

- **Total Flows Scored:** `1,000`
- **Flagged Non-Benign / Uncertain Alerts:** `111`
- **Correlated Incident Clusters:** `12` (**`89.2%` alert compression**)
- **End-to-End Runtime:** `411.6 ms`
