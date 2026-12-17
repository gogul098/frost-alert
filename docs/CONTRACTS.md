# Service contracts

Services talk only through these endpoints. All are Lambda function URLs, JSON over HTTPS, signed with IAM (SigV4, service name `lambda`), except the BFF, which is public. Sample bodies are in [`contracts/`](../contracts/). **Change a contract only with a PR that updates its sample and tells the team.**

## Farmers (`services/farmers`, Person 1)

| Method | Path | Called by | Request | Response |
| --- | --- | --- | --- | --- |
| POST | `/v1/farmers` | BFF | [farmers.create.request.json](../contracts/farmers.create.request.json) | [farmers.create.response.json](../contracts/farmers.create.response.json) |
| GET | `/v1/farmers?cell=31.25_75.50` | Advisory | none | [farmers.by-cell.response.json](../contracts/farmers.by-cell.response.json) |
| GET | `/v1/farmers/{farmerId}` | BFF, agent | none | one farmer, same shape as an item above |
| GET | `/v1/cells` | Forecast | none | [cells.response.json](../contracts/cells.response.json) |
| POST | `/v1/ask` | BFF | [ask.request.json](../contracts/ask.request.json) | [ask.response.json](../contracts/ask.response.json) |

## Forecast (`services/forecast`, Person 2)

| Method | Path | Called by | Request | Response |
| --- | --- | --- | --- | --- |
| GET | `/v1/risk?cell=&date=` | Advisory, BFF, agent | none | [risk.response.json](../contracts/risk.response.json) |
| POST | `/v1/replay` | BFF | `{"date": "2023-01-16"}` | `{"executionArn": "..."}` (starts the same pipeline on archived data) |
| GET | `/v1/accuracy` | BFF | none | reliability bins and per-station error for the accuracy page |

## Advisory (`services/advisory`, Person 3)

| Method | Path | Called by | Request | Response |
| --- | --- | --- | --- | --- |
| POST | `/v1/risk-ready` | Forecast | [risk-ready.request.json](../contracts/risk-ready.request.json) | `202 {"executionArn": "..."}` |
| GET | `/v1/alerts?farmerId=&date=` | BFF | none | [alerts.response.json](../contracts/alerts.response.json) |
| GET | `/v1/advice?crop=&stage=&band=` | agent | none | one row of the advice table |

## BFF (`web/bff`, Person 4): public, used by the browser only

| Method | Path | Forwards to |
| --- | --- | --- |
| POST | `/v1/signup` | Farmers `POST /v1/farmers`, then saves the push subscription |
| GET | `/v1/tonight?farmerId=` | Advisory alerts + Forecast 3-night outlook |
| POST | `/v1/ask` | Farmers `POST /v1/ask` |
| POST | `/v1/replay` | Forecast `POST /v1/replay` |
| POST | `/v1/damage` | own table; returns signed S3 upload links |
| GET | `/v1/extension-map?date=` | Forecast risk by cell + Advisory counts |
| POST | `/v1/push/alerts-ready` | internal: called by Advisory, sends Web Push |

## Shared values

- `cellId`: latitude and longitude rounded down to the 0.25° grid, then `"<lat>_<lon>"` with two decimals, for example `31.25_75.50`
- `date`: the evening the night starts, `YYYY-MM-DD`, India time
- `band`: `green` (< 20%), `amber` (20–50%), `red` (≥ 50%)
- `crop`: `potato`, `mustard`, `vegetables`, `gram`, `wheat`
- `stage`: `early`, `mid`, `late` (from sowing date, per crop)
- `language`: `hi`, `pa`, `en` (voice is always Hindi; `pa` and `en` change on-screen text)
- `actionCode`: `WATER_TONIGHT`, `COVER_AND_CHECK`, `SKIP_RAIN`, `NO_ACTION`
- Errors: `{"error": {"code": "BAD_REQUEST", "message": "..."}}` with a matching HTTP status
