# Detection Service (`services/detection`)

ML-based network intrusion detection service emitting canonical `AlertEvent` payloads with calibrated prediction `confidence` (`predict_proba`) and MITRE ATT&CK mappings.

## Capabilities
- **Flow Feature Vectorizer (`features.py`):** Converts network flow telemetry into model-ready feature vectors.
- **Imbalanced Baseline Evaluation (`eval_baseline.py`):** Evaluates precision, recall, F1, and false-positive rate under realistic benign-heavy traffic (~90% benign) rather than only balanced datasets.
- **FastAPI Scoring & Replay (`main.py`):** Exposes `/predict` and `/replay` endpoints that produce `AlertEvent` contracts and optionally forward alerts to `services/agent`.
