# Work split

Each person owns one service end to end (code, SAM stack, tests, README) plus one team-wide job. Replace "Person N" with names in the first sync.

| | Person 1 | Person 2 | Person 3 | Person 4 |
| --- | --- | --- | --- | --- |
| **Service** | `services/farmers` | `services/forecast` | `services/advisory` | `web/` |
| **Owns** | Farmers, Farm Assistant agent | Weather data, EMOS model, nightly orchestration | Advice table, Bedrock, Guardrails, Polly, alert fan-out | React PWA, BFF, maps, damage log, push |
| **AWS** | Lambda, DynamoDB, Strands Agents, Bedrock | EventBridge Scheduler, Step Functions, Lambda, S3, DynamoDB | Step Functions, Lambda, Bedrock, Guardrails, Polly, S3, DynamoDB | Amplify, Lambda, Location Service, S3, DynamoDB |
| **Team job** | CI, end-to-end test, CloudWatch/X-Ray dashboard, Builder Center blog | Accuracy page data, model card, scale test | Writeup, advice sources, safety test questions | Demo video lead, architecture slide, submission |
| **Skills that fit** | Backend + AI agents | Data / ML | Backend + AI | Frontend + design |

## Person 1: Farmers service + Farm Assistant agent

**Thursday**
- [ ] Create the repo structure, `services/farmers/template.yaml`, `/v1/ping`
- [ ] GitHub Actions: ruff + pytest for `services/*`, eslint + vitest for `web/`
- [ ] Deploy the `frost-farmers` stack; share its function URL in the team chat
- [ ] Stub responses matching `contracts/farmers.*.json`

**Friday**
- [ ] `POST /v1/farmers`: validate, compute `cellId` (0.25° grid), save
- [ ] `GET /v1/farmers?cell=`: query the `byCell` index; add growth stage from sowing date (early / mid / late per crop)
- [ ] `GET /v1/cells`: unique cells with farmers
- [ ] Seed 200 demo farmers around Jalandhar, Ludhiana, Bathinda and Sri Ganganagar (`scripts/seed_farmers.py`)

**Saturday**
- [ ] Farm Assistant: Strands agent with 3 tools (`get_tonight_risk`, `get_crop_advice`, `get_farmer`), behind `POST /v1/ask`, using the same Guardrail as Advisory
- [ ] 20 test questions (in `services/farmers/agent/test_questions.md`): answers must cite tool results; unsafe questions get the refusal line
- [ ] `scripts/e2e.sh`: replay → alerts → card, run after every merge
- [ ] CloudWatch dashboard + X-Ray tracing on all functions

**Sunday**
- [ ] README for the service; blog post on AWS Builder Center

## Person 2: Forecast service + frost model

**Thursday**
- [ ] `services/forecast/template.yaml`, `/v1/ping`, signed test call to Advisory's `/v1/ping`
- [ ] Fetch the Open-Meteo ensemble for one cell; parse to tonight's summary (18:00–08:00)
- [ ] Re-download the training data (Meteostat stations + Open-Meteo previous-day forecasts), spaced to avoid HTTP 429; keep raw data out of git

**Friday**
- [ ] `training/fit_emos.py`: fit EMOS by minimum CRPS; leave-one-station-out and leave-one-winter-out tests; save `coefficients.json` to S3
- [ ] Inference in pure Python (no NumPy) in the Lambda; `GET /v1/risk?cell=&date=`
- [ ] Step Functions: Scheduler 16:30 IST → GetCells → Map(cell: fetch + EMOS + save) → POST Advisory `/v1/risk-ready`

**Saturday**
- [ ] `POST /v1/replay {date}` using archived forecasts for 16 Jan 2023 (cached in S3)
- [ ] 3-night outlook in the risk record
- [ ] Accuracy page data: reliability bins, per-station error, as JSON for the web app
- [ ] Scale test: 50,000 synthetic farmers over about 300 cells; record the run time and cost

**Sunday**
- [ ] Model card (`services/forecast/MODEL_CARD.md`): data, method, results, limits (station air ≠ ground frost)

## Person 3: Advisory service + voice

**Thursday**
- [ ] `services/advisory/template.yaml`, `/v1/ping`
- [ ] Advice table `services/advisory/advice_table.csv`: crop × stage × band → action code, English text, source link (potato, mustard, vegetables, gram, wheat)
- [ ] Turn on Bedrock model access; create the Guardrail (deny pesticides and doses, off-topic, medical; PII filter)

**Friday**
- [ ] `POST /v1/risk-ready` → Step Functions: Map over amber/red cells → farmers → alert per farmer
- [ ] Message types: `(crop, stage, band, language)`; Bedrock rewords into simple Hindi with a strict prompt ("reword only, keep the action"); check the action code survives
- [ ] Polly (Aditi or Kajal, `hi-IN`) → S3 audio cache keyed by message type and rounded percentage
- [ ] Water-saving rules: red = move the next watering; amber = cover and check; skip if rain or a cloudy night is forecast

**Saturday**
- [ ] `GET /v1/alerts?farmerId=&date=` with a signed audio link
- [ ] Emit "alerts ready" to the BFF's push endpoint
- [ ] Template fallback if Bedrock fails (pre-written Hindi)
- [ ] Safety test: 20 prompts trying to get pesticide doses or off-topic answers; all blocked

**Sunday**
- [ ] Writeup (problem, build, AWS table, model, responsible AI, AI tools used)

## Person 4: Web app, BFF, damage log, video

**Thursday**
- [ ] `web/`: React + Vite + TypeScript PWA, connected to Amplify Hosting from GitHub
- [ ] BFF Lambda (public function URL, CORS from the Amplify domain only), signing calls to the other three
- [ ] Sign-up screens with the Amazon Location map village picker; Hindi / Punjabi / English UI strings

**Friday**
- [ ] Tonight's card: band colour, frost chance, one action, audio player, 3-night strip
- [ ] Web Push: subscribe on sign-up, VAPID keys in SSM Parameter Store, sender Lambda
- [ ] "Replay 16 Jan 2023" demo button

**Saturday**
- [ ] Damage log: camera upload with signed S3 links, time and place, one-page PDF record
- [ ] Extension worker map: villages by band tonight, farmers reached
- [ ] Accuracy page from Person 2's JSON
- [ ] Mic button: Web Speech API (`hi-IN`) → `POST /v1/ask` → answer text + audio
- [ ] First full video cut (Saturday night)

**Sunday**
- [ ] Final video (≤ 2:55), YouTube upload, signed-out link check
- [ ] Make the repo public; send the submission form by 22:00

## Handoffs that block others

| Needed by | From | What | When |
| --- | --- | --- | --- |
| Everyone | Person 1 | Repo skeleton, CI | Thu 15:00 |
| Persons 2, 3, 4 | Person 1 | Farmers stub URL | Thu 18:00 |
| Persons 3, 4 | Person 2 | Risk stub URL + sample JSON | Thu 18:00 |
| Person 4 | Person 3 | Alerts stub URL + sample audio | Thu 22:00 |
| Person 1 (agent) | Person 3 | Guardrail ID + advice table | Fri 12:00 |
| Everyone | Person 2 | Replay of 16 Jan 2023 working | Sat 10:00 |
