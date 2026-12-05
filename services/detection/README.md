# Detection Service (`services/detection`)

This directory is reserved for the ML intrusion detection service (`NEXUS-IDS` / `soc-incident-response`).

## Integration Plan

Import upstream history without losing authorship:

```bash
git remote add nexus-ids https://github.com/Aahanaaa13/soc-incident-response.git
git subtree add --prefix=services/detection nexus-ids main
```

Required updates for copilot integration:
1. Expose prediction `confidence` (`0.0`–`1.0`) per alert in the API response.
2. Add an imbalanced (benign-heavy) test evaluation to establish a realistic false-positive baseline.
