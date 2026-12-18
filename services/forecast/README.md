# Forecast service · Person 2

Weather fetch, the EMOS frost model, the nightly orchestration and the demo replay.

- **Stack:** none of its own. The `forecast` package and the model files run inside the one `frost-alert` stack ([template.yaml](../../template.yaml)); Lambda `frost-forecast-steps` runs `plan`, `closeNight`, `scoreCell` and `fetchTruth`
- **AWS:** EventBridge Scheduler (16:30 run, 07:30 close, 09:30 and 11:00 station reading, Asia/Kolkata), Step Functions `frost-nightly` (Map over areas, at most 3 at once), S3 (model files), DynamoDB `frost-risk`, `frost-reports`, `frost-areas`
- **Endpoints:** none of its own; the public API in [`web/api`](../../web/api) serves its data (see [CONTRACTS](../../docs/CONTRACTS.md))
- **Tasks:** [WORK_SPLIT · Person 2](../../docs/WORK_SPLIT.md#person-2-forecast-service--frost-model)

Layout:

```
forecast/steps.py     pipeline steps: plan, closeNight, scoreCell, fetchTruth
forecast/sources.py   Open-Meteo forecast (live) or the model files (archived nights)
forecast/truth.py     the station's 08:30 IST SYNOP minimum via OGIMET
model/emos.py         pure-Python inference (no NumPy)
training/             offline fit, leave-one-station-out / leave-one-winter-out tests, report.py
MODEL_CARD.md
tests/
```

Model notes: frost-risk line = station air minimum ≤ 4 °C (the official 08:30 SYNOP minimum); bands green < 15%, amber 15–50%, red ≥ 50%. Open-Meteo rate-limits fast parallel downloads (HTTP 429): space the calls.
