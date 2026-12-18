# Farmers service · Person 1

Sign-up, farmer profiles, growth stage, and the demo farmers.

- **Stack:** none of its own. The `farmers` package runs inside the one `frost-alert` stack ([template.yaml](../../template.yaml)); other packages call `farmers.api`
- **AWS:** DynamoDB `frost-farmers` (indexes `byCell` and `byKind`), reached through the public API function `frost-api`
- **Endpoints** (served by [`web/api`](../../web/api)): `POST /v1/signup`, `GET /v1/farmers/{farmerId}` (see [CONTRACTS](../../docs/CONTRACTS.md))
- **Tasks:** [WORK_SPLIT · Person 1](../../docs/WORK_SPLIT.md#person-1-farmers-service--farm-assistant-agent)
- **Not built:** the Farm Assistant voice assistant (Strands Agents on Bedrock) from the first plan. Bedrock inference is switched off for this AWS project.

Layout:

```
farmers/api.py        the interface other packages use
farmers/stage.py      growth stage from sowing date
farmers/validate.py   sign-up checks
farmers/store.py      the frost-farmers table
farmers/seed.py       demo farmers: python -m farmers.seed --per-cell N
tests/
```
