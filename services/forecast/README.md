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
forecast/fieldtrain.py  farmers' morning answers -> one training row per area-night
forecast/fieldfrost.py  the field-frost model: fit, predict, and the monthly promote-or-keep rule
forecast/fieldmodel.py  its versions in S3, the monthly cycle, and the flagged number on a Risk
model/emos.py         pure-Python inference (no NumPy)
training/             offline fit, leave-one-station-out / leave-one-winter-out tests, report.py
MODEL_CARD.md
tests/
```

Model notes: frost-risk line = station air minimum ≤ 4 °C (the official 08:30 SYNOP minimum); bands green < 15%, amber 15–50%, red ≥ 50%. Open-Meteo rate-limits fast parallel downloads (HTTP 429): space the calls.

## Field-frost model (learning from farmers' morning answers)

Built and tested, **switched off, and so far fed only simulated answers**. Nothing below is a result about real farmers.

The station model answers "will the station read 4 °C or below?". A farmer's morning tap answers "was there frost on my crop?". The field-frost model is a small logistic regression on top of the station model (how far the predicted minimum is below 4 °C, night cloud, night wind, share of low-lying reporters) with one correction per area. An area's correction is held near zero by a prior, so a few frost nights cannot move it far.

- **Which answers count:** volunteer and relayed only; at least 3 yes/no answers and a majority for the area-night. Visitor, demo, simulated and "not sure" answers never become a label (`fieldtrain.py`).
- **The monthly cycle** (`fieldmodel.monthly`, Lambda `frost-field-retrain`, 13:00 IST on the 3rd): fit on every night before last month, back to 1 November two winters earlier; test on last month; write the record to `s3://$BUCKET/field/history/<month>.json` and the candidate to `field/models/<month>.json`.
- **The promotion rule, written before any real report existed** (`fieldfrost.retrain`): at least 200 earlier nights with 30 frost nights to fit on; at least 30 nights with 5 frost nights in the test month; a colder forecast must mean more frost; and the candidate's Brier score must be at least 2% below both the station model's own chance and the model in use. Otherwise the month is recorded as "keep" with the reason. If no candidate qualifies and the model in use did worse that month than the station model's chance, it is retired: taken out of use, and recorded.
- **In use** means `field/current.json` points at a version. It is written last. `scripts/field_model.py` shows it, rolls it back or switches it off; no version or record is ever deleted.
- **Two switches, both off by default:** `FROST_FIELD_RETRAIN=true scripts/deploy_stack.sh` arms the monthly schedule; `FROST_FIELD_MODEL=on` makes the nightly run store `fieldFrost` (`prob`, `chancePct`, the low-lying pair, `version`, `areaNights`) on each Risk from the version in use. `fieldFrost` never changes the band, the action or the message, and a missing or broken model never fails a night.
- **Alarm:** `frost-field-retrain-failed` when the monthly function errors.

Order to switch it on, once volunteers are answering: arm the monthly schedule and read each month's record for a winter; turn `FIELD_MODEL` on only after a month has been promoted; show the number in the app only after it is in `docs/claims.md`.
