# Forecast service · Person 2

Weather fetch, the EMOS frost model, the nightly orchestration and the demo replay.

- **Stack:** `frost-forecast` (AWS SAM, Python 3.12)
- **AWS:** EventBridge Scheduler (16:30 Asia/Kolkata), Step Functions (Map over cells), Lambda function URL (IAM), S3 (coefficients, replay data), DynamoDB `risk`
- **Endpoints:** `GET /v1/risk`, `POST /v1/replay`, `GET /v1/accuracy` (see [CONTRACTS](../../docs/CONTRACTS.md))
- **Tasks:** [WORK_SPLIT · Person 2](../../docs/WORK_SPLIT.md#person-2-forecast-service--frost-model)

Planned layout:

```
template.yaml
statemachine/nightly.asl.json
src/fetch.py          Open-Meteo ensemble → tonight's summary
src/emos.py           pure-Python inference (no NumPy)
training/fit_emos.py  offline fit + leave-one-station-out / leave-one-winter-out tests
MODEL_CARD.md
tests/
```

Model notes: frost-risk line = station air minimum ≤ 4 °C; bands green < 20%, amber 20–50%, red ≥ 50%. Open-Meteo rate-limits fast parallel downloads (HTTP 429): space the calls.
