# Build plan

> The build specification, kept as written on 17 and 18 Dec. Code comments cite it as "BUILD_PLAN n.n". The strategy
> notes it names (`WINNING_STRATEGY.md`, `strategy/`) were working files and were never part of this repository. What
> was built is in the [README](../../README.md).

Written Thu 17 Dec 2026, 23:08 IST, for the coding agents and the lead who integrates and deploys.
Submission is sent by Sun 20 Dec, 22:00 IST (deadline midnight).

**Update, Fri 18 Dec 09:30 IST.** The strategy is now at round 3.1 and the model was re-fitted on the official station reading. Everything decided after this plan was written is in `strategy/BUILDER_DELTAS.md` (it wins where the two differ); the only source for numbers is `claims.md`; what is deployed is described in the `README.md`. The stack shape, contracts approach and deploy path below still hold.

**Which document wins.** `WINNING_STRATEGY.md` (final, round 2) decides *what* we build, the proof moment and the
video. This file decides *how*. `CONTRACTS.md` and `contracts/` were rewritten with this file and agree with it.
`ARCHITECTURE.md`, `TECH_STACK.md`, `WORK_SPLIT.md`, `BUILD_STEPS.md` and `PLAN.md` are out of date wherever they
mention four stacks, signed calls between services, a separate BFF, Guardrails, Strands, the damage log, the scale
test, Punjabi or the 82-member ensemble.

**The organisers' rule:** "If the video does not show it, it does not count." Every MUST below names its shot and
works with no Bedrock at all. Nothing in SHOULD reaches the main branch until MUST is green on the public link.
A service that is not running by Sat 22:00 leaves the diagram, the README and the script.

---

## 0. Facts measured in the AWS project tonight

| Check | Result | Consequence |
| --- | --- | --- |
| Plan | FREE, about $120 of credits, Region ap-southeast-2 | Cost is not a constraint |
| **Deploying (proven Fri 00:50)** | CloudFormation **cannot use the `aws login` session token** to create resources or read templates from S3 ("The security token included in the request is invalid" / "S3 error: Access Denied"). `sam deploy --resolve-s3` therefore fails | Always deploy as: `sam build` → `sam package --s3-bucket frost-sam-artifacts-<account-id> --s3-prefix frost-alert --output-template-file .aws-sam/packaged.yaml` → `aws cloudformation deploy --stack-name frost-alert --template-file .aws-sam/packaged.yaml --role-arn arn:aws:iam::<account-id>:role/frost-cfn-exec --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM`. The packaged template must stay under 51,200 bytes (sent inline). `frost-cfn-exec` = PowerUserAccess + IAM role management limited to `role/frost-*`, so **every IAM role in the template must be named `frost-...`** (or left unnamed: CloudFormation then names it `frost-alert-...`, which matches) |
| Smoke test (Fri 00:50) | A throwaway SAM stack with a public function URL, a disabled Asia/Kolkata ScheduleV2 and Polly Kajal from inside Lambda deployed and answered; then deleted | Function URL + Scheduler + Polly-in-Lambda proven |
| **Lambda concurrency** | **10 for the whole account** (quota L-B99A9384). An increase is requested; assume it does not arrive before Sunday | This shapes the design: see "Living inside 10" below |
| **Bedrock** | **Every Converse call fails: `ValidationException: Operation not allowed`** (Claude through `au.` and `global.` profiles, and Amazon Nova). This is account-level model access: the Anthropic use-case form has not been submitted. The service itself is allowed (`bedrock:*`, including `CreateGuardrail`) | No MUST depends on Bedrock. Wording comes from hand-checked templates (M8). A person must fix access |
| Polly | Kajal, neural, `hi-IN` works | Voice is safe; fallback Aditi standard |
| Step Functions, Scheduler, Amplify, Location API keys | Reachable | No surprises expected; Gate 0 still proves the exact resource types once |
| Laptop | SAM CLI, cfn-lint, ruff in `~/.local/bin`; Python 3.12, uv, Node 26, Docker; arm64 | All functions `arm64`; `sam build --use-container` runs natively |
| Model | `services/forecast/model/` holds `emos.py`, `coefficients.json`, `accuracy.json`, `replay/2023-01-16.json` (50 areas, nights 15–18 Jan 2023), `season/<town>.json` for six towns × four winters | Runtime code imports `emos` and reads these files; it never re-implements or re-fits |

### Living inside 10 concurrent executions

1. **No `ReservedConcurrentExecutions` anywhere.** The deploy fails if unreserved capacity would fall below the minimum. The sample template in `BUILD_STEPS.md` has that line; do not copy it.
2. **Static first.** Everything that does not change per request is a file on the web host, not a Lambda call: the winter strip, the score numbers, the app settings, the demo farmers' cards for every night of the chosen winter, and their voice clips. The hero of the video (the winter test, click a night, hear the note) therefore runs with zero Lambda executions and keeps working if the API is throttled or down.
3. **One Lambda per request.** The API function imports the packages; nothing calls a second Lambda synchronously.
4. **The pipeline never fans out.** One Map with `MaxConcurrency: 3`, steps in sequence inside each iteration, so a run holds at most 3 executions. No Lambda invokes another. Where a step is only a table write, the state machine does it itself (a direct DynamoDB integration), not through a Lambda.
5. **The public API is throttled and cache-friendly.** API Gateway throttling at 5 requests a second (burst 10); `Cache-Control` on every GET that can take it; the app polls a running pipeline every 3 seconds, not faster; "Run this evening" is limited to one start a minute.
6. Every Step Functions task retries on Lambda throttling, and the app retries a 429 quietly.

### Gate 0 (lead and one person; about 45 minutes; builders start in parallel)

1. **Bedrock form (a person, console).** Amazon Bedrock → Model catalog → Claude Haiku 4.5 → submit the use-case
   form. Re-test with `aws bedrock-runtime converse --model-id au.anthropic.claude-haiku-4-5-20251001-v1:0 ...`.
   If "Operation not allowed" remains (Nova fails too and needs no form), open a support case (Account and
   billing) and ask AWS staff in the hackathon chat. Do not wait for it.
2. **Concurrency increase** approved by the account owner in Service Quotas (already requested).
3. **Throwaway stack `frost-hello`**, then delete it. It proves the exact resource types once, so a refusal can
   never roll back the real stack: Lambda behind an **API Gateway HTTP API** with throttling and CORS; a DynamoDB
   table; an S3 bucket; a Standard state machine with one Lambda task and one direct `dynamodb:updateItem` task;
   two Scheduler schedules in `Asia/Kolkata`; a CloudWatch alarm; an `AWS::Amplify::App` with branch `main` and
   one manual zip deployment; Polly called from inside the Lambda.
4. **Budget alert** ($20) in the Billing and Cost Management console.
5. **Ask the training agent** for the two additions in 4.2 "Inputs".

Results go in `.context`. Fallbacks for anything refused are in section 2.

---

## 1. Deployment topology: one stack, four modules

**Decision: one SAM stack, `frost-alert`, deployed by the lead with one script.** I agree with the strategy. The
four folders stay as four Python packages, each with one owner. Step Functions invokes the Lambdas directly; one
public API is the only HTTP entry; there are no signed calls between services and no separate BFF.

Reasons, by weight:

1. **Ten concurrent Lambda executions.** With four stacks one page load is BFF → service → service: three or four
   executions held at once while the pipeline holds more. One function importing the other packages holds one.
2. **Four stacks cannot be wired cleanly.** Farmers needs Forecast's address and Forecast needs Farmers'; that is a
   circular reference however the templates are split.
3. **The clock.** The schedule must be armed by Fri 16:00 so real runs exist on 18, 19 and 20 December. One deploy,
   one rollback, one set of logs.
4. **Nothing is lost on screen.** The Step Functions graph shows the modules as named steps; the video line is
   "fully serverless on AWS, one SAM stack".

What keeps the modules separate (and four agents out of each other's way):

- A package is used by others **only through its `api.py`**. Only the owning package touches its tables.
- Shapes crossing a boundary are the samples in `contracts/`.
- Builders never edit `template.yaml`, `statemachine/`, `shared/`, `scripts/`, `contracts/` or `.github/`. The lead does.

### Layout (fixed)

```
template.yaml                    lead   the only stack
statemachine/nightly.asl.json    lead   the nightly pipeline
shared/frostkit/                 lead   request/reply, DynamoDB helpers, clock, runs, limits, fakes, local mode
contracts/                       lead   one sample per shape; also the test fixtures and the fakes' answers
scripts/                         lead   build, deploy, seed, export static data, e2e, local run, reset, add truth
.github/workflows/ci.yml         lead   ruff, pytest, sam validate --lint, web tests and build
docs/claims.md                   lead + training agent   every number said in the video -> script and file
docs/design-system.md            P4     written before the first screen
services/farmers/farmers/        P1     profiles, growth stage, areas, demo farmers
services/forecast/forecast/      P2     runtime: archives, scoring, risk, morning reports, season and live score data
services/forecast/model/         training agent (read-only for everyone else)
services/forecast/training/      training agent
services/advisory/advisory/      P3     advice table, decision, templates, number check, voice, alerts
web/api/frostapi/                P4     the public API function
web/app/                         P4     React app; web/app/public/data and public/audio are generated, not hand-written
web/push/                        P5     SHOULD 1, isolated from Friday
```

Tests sit beside each package: `services/farmers/tests/`, `web/api/tests/`, and so on.

### What is in the stack

| Resource | Name | Notes |
| --- | --- | --- |
| HTTP API (API Gateway) | `frost-alert-api` | default route → `frost-api`; throttling 5 requests/s, burst 10; CORS for the Amplify domain and `http://localhost:5173` set on the API (the code adds no CORS headers) |
| Functions | `frost-api`, `frost-forecast-steps`, `frost-advisory-steps` | handlers `frostapi.handler.handler`, `forecast.steps.handler`, `advisory.steps.handler`; one shared code bundle; `python3.12`, `arm64`, 1024 MB, tracing on, **no reserved concurrency**; timeouts 29 s and 120 s |
| State machine (Standard) | `frost-nightly` | section 3.3; Map `MaxConcurrency: 3` |
| Schedules | `frost-nightly-1630-ist`, `frost-close-night-0730-ist` | `cron(30 16 * * ? *)` starts the state machine with `{"mode":"live","trigger":"schedule"}`; `cron(30 7 * * ? *)` invokes `frost-forecast-steps` with `{"op":"closeNight"}`; both `Asia/Kolkata` |
| Tables (on-demand) | `frost-farmers`, `frost-risk`, `frost-reports`, `frost-alerts`, `frost-runs`, `frost-areas`, `frost-messages`, `frost-push-subs` | keys in 3.4; the last three stay empty until their feature is switched on |
| Bucket (private) | `frost-alert-<account-id>-data` | `model/` (coefficients, accuracy, replay, season), `audio/` (voice cache) |
| Alarm | `frost-nightly-failed` | `ExecutionsFailed >= 1` on the state machine |
| Hosting | `AWS::Amplify::App` `frost-alert`, branch `main` | the app **and** the static data and audio; manual zip deployments from the CLI |
| Role | `FrostAppRole` (shared by the three functions) | tables, bucket, `polly:SynthesizeSpeech`, `states:StartExecution`, `states:DescribeExecution`, `bedrock:InvokeModel`, `ssm:GetParameter` on `/frost/*`, X-Ray |

Template traps: give the state machine the fixed name `frost-nightly` and build its ARN with `!Sub` in the role
policy and in the API's `STATE_MACHINE_ARN` (a `!Ref` there is a circular dependency); the web origin for CORS is
`!Sub https://main.${AmplifyApp.DefaultDomain}`; the state machine's role needs `dynamodb:UpdateItem` on
`frost-runs` for its direct step.

**Added to the template only after they are proven** (so they cannot roll back the demo): the `frost-push`
function (SHOULD 1) and the `AWS::Location::APIKey` (SHOULD 3). **Deploy order:** one stack, so none; the API
address passes to the web build as a stack output (section 5).

---

## 2. Technology calls and fallbacks

| Topic | Decision | Fallback |
| --- | --- | --- |
| Static data (new, because of the limit of 10) | `scripts/export_static.py` writes into `web/app/public/`: `data/config.json`, `data/accuracy.json`, `data/season/<town>_<winter>.json` for all six towns and four winters, `data/cards/<town>_<winter>/<crop>/<date>.json` (the demo farmers' real cards for every night of the chosen town and winter, made by the same package code the pipeline runs), and `audio/...mp3` for those cards. Amplify serves them from its CDN | The API can build any archived night's card on request (`GET /v1/tonight`), used for other towns and for signed-up farmers |
| Public API | API Gateway HTTP API in front of one Lambda: throttling, CORS, same event shape as a function URL. GET responses carry `Cache-Control` (archived nights 5 minutes, live card and live score 30 seconds, run status none) | Lambda function URL (`AuthType: NONE`); the handler does not change |
| Wording (M8) | Hand-written English and Hindi templates per (crop, stage, action), filled from the advice table. `advisory/check.py` verifies **every** composed text: each number in it is one of the facts (chance, "do it by" hour), the action words match the action code and no opposite action appears, no chemical name or dose pattern, short enough for 15 seconds of speech. A text that fails is never spoken | None needed; this is the floor |
| Bedrock wording (SHOULD 2, last call Sat 10:00) | `scripts/pregenerate_messages.py` asks Claude Haiku 4.5 (`au.` profile, Converse) once per message type for simpler spoken Hindi, runs the same number check, stores passes in `frost-messages` marked `bedrock`. **The pipeline never calls Bedrock**; it reads that table, then the templates. On screen: "Worded by Amazon Bedrock · numbers checked by code" | Templates; Bedrock leaves the diagram |
| Farm Assistant (SHOULD 6; only if Bedrock works by Fri 22:00 and MUST is green) | Plain Bedrock Converse tool-use loop inside `frost-api` (boto3 only, three tools bound to the farmer, at most four turns, every answer through the number check), 30 questions an hour. Three tap-to-ask buttons so the demo never depends on the microphone. **No Strands**: it is cut as a headline and would add a second, heavy function | A `rules` engine answering the three buttons from tonight's alert and the advice table; then it is "quick answers" on screen, not an assistant |
| Guardrails | **Cut by the strategy.** For the record, creating one is allowed in this project; the code number check is the stronger story and needs no model access. If the assistant ships, a Guardrail may be added in a 30-minute box as its own tiny stack (`frost-alert-guardrail`), never inside `frost-alert` | The number check alone |
| Voice | Polly Kajal neural, `hi-IN`, SSML at 90% rate, mp3, cached in S3 under readable keys `audio/v1/hi/<crop>/<stage>/<ACTION>/n<pct>.mp3` (`NO_ACTION` has one clip per crop and stage, no number). Made by the pipeline only on a cache miss. Live cards get a one-hour signed link (S3 client pinned to the Region endpoint); season cards use the copies on the web host | Aditi standard → `audioUrl: null` and the play button is hidden. Never browser speech in the video |
| Step Functions integrations | Lambda tasks for anything with logic; a direct `dynamodb:updateItem` marks the run done; a Choice skips the voice step when every clip is already cached. Polly stays in Lambda: the direct integration cannot return audio, and the asynchronous one writes keys we cannot name | n/a |
| Web Push (SHOULD 1) | Folder `web/push/`, built from Friday in isolation: service worker and subscribe call in the app behind `features.push`, and a function `frost-push` (the shared bundle plus `pywebpush`, built with `sam build --use-container` for the arm64 `cryptography` wheel), run as the last state with a Catch so it can never fail a run. VAPID keys in SSM. **Merged only if it works on a real Android phone by Sat 12:00** | A Node.js 22 function with the `web-push` package (no compiled parts) → not shipped. Never a staged notification |
| Set-up (M7) | Town from a list (`config.towns`) or "use my location" (browser geolocation). **No map in MUST** | Town list only |
| Reports map (SHOULD 3) | MapLibre GL JS with an Amazon Location style URL and API key, on its own page, never in the first 30 seconds of the video | OpenStreetMap raster tiles with attribution; then Amazon Location leaves the diagram |
| Frontend | React + Vite + TypeScript, Tailwind, HashRouter (no hosting rewrite rules), hand-drawn SVG for the strip and the reliability chart, a `fetch` wrapper with a mock mode, a web manifest | n/a |
| Hosting | Amplify Hosting, manual zip deployment from the CLI: no GitHub authorisation, works while the repo is private, still an Amplify app with a live link | S3 + CloudFront with origin access control |
| Area adjustment from morning reports (part of M5) | Built behind `AREA_ADJUST=off`. Switched on **only if** the Fri 10:00 evidence gate reads a gain for the yes/no variant in `accuracy.json` (`loopBacktest`, `seasonStripSummary`). The strip's "morning reports" switch shows the fit script's corrected calls, labelled "station readings standing in for farmers" | Flag stays off; the switch is not built; the morning tap still lands on the public score |
| Low-lying field | Stated assumption, not fitted: frost line 5 °C instead of 4 °C. Forecast computes both chances; Advisory picks per farmer; "Why this number?" says so | n/a |
| Live input | One deterministic Open-Meteo forecast per area (`emos.features_from_forecast`), the kind of run the model was tested on. Never the ensemble | n/a |
| Tracing | `Tracing: Active` on functions and state machine. X-Ray SDK only on Saturday, 30-minute box, if the trace map is worth two seconds | Skip; X-Ray leaves the diagram |
| Damage PDF, Strands, scale test, dashboard | Cut | n/a |

---

## 3. Contracts

The exact shapes are the files in `contracts/` (rewritten tonight; plain JSON, used as fixtures and by the fakes).
`docs/CONTRACTS.md` indexes them. Fields may be added, never renamed or removed without the lead. Numbers in the
samples are placeholders; never quote them.

### 3.1 Shared values

- `cellId` ("area" on screen): only `emos.cell_id(lat, lon)` computes it. The web app never does.
- `date`: the evening the night starts, `YYYY-MM-DD`, India time. `frostkit.clock.night_date()` gives yesterday before 12:00 IST, today after.
- `band`: only `emos.band_for(prob)`, from the unrounded chance. Lines are 20% and 50% unless the Fri 10:00 gate changes them by a rule written in the model card.
- `chancePct`: `round(frostProb * 100)`. Card, text and voice use this one number.
- `crop`: `potato`, `mustard`. Nothing else is offered.
- `stage`: `early`, `mid`, `late` from days since sowing: potato under 30 / 30–75 / over 75; mustard under 35 / 35–90 / over 90 (working values; P3 checks them against the PAU package of practices). If the sowing date is after the run date (an older season is being replayed), move it back whole years until it is not.
- `language`: `hi`, `en`. The voice is always Hindi.
- `frostSeen`: `yes`, `no`, `unsure`. `lowLying`: boolean.
- `actionCode`: `WATER_TONIGHT`, `COVER_AND_CHECK`, `SKIP_RAIN`, `NO_ACTION`.
- `mode`: `live`, `replay`. `runId`: `r_<yyyymmdd>_<hhmmss>_<4 hex>` (the `yyyymmdd` is the night's date).
- `outcome` of a scored night: `hit` (amber or red, frost-risk morning), `miss` (green, frost-risk morning), `falseAlarm` (amber or red, no frost risk), `quiet`.
- `areaCorrectionC`: added to the forecast minimum for an area; negative means colder than the model. `0.0` while `AREA_ADJUST` is off.
- Errors: `{"error": {"code": "...", "message": "..."}}` with the matching status. Codes: `BAD_REQUEST`, `NOT_FOUND`, `RATE_LIMITED` (429, with `retryAfterSec`), `INTERNAL`.

### 3.2 What the browser reads

**Static files on the web host (no Lambda).** Written by `scripts/export_static.py` before each web deployment.

| Path | Sample | Content |
| --- | --- | --- |
| `/data/config.json` | `config.response.json` | brand, API address, demo and season settings, town list, feature flags |
| `/data/accuracy.json` | (the model file) | `services/forecast/model/accuracy.json`, unchanged |
| `/data/season/<town>_<winter>.json` | `season.response.json` | the winter strip: one row per evening with our call, the station's morning minimum and the outcome, plus the summary counts |
| `/data/cards/<town>_<winter>/<crop>/<date>.json` | `tonight.response.json` | the demo farmer's card for that evening (chosen town and winter only), `audioUrl` pointing at `/audio/...` |
| `/audio/v1/hi/<crop>/<stage>/<ACTION>/n<pct>.mp3` | | the clips those cards play |

**HTTP API (`frost-api`).**

| Tier | Method and path | Sample | Notes |
| --- | --- | --- | --- |
| MUST | `GET /v1/ping` | `{"ok": true, "version": "<git sha>"}` | |
| MUST | `POST /v1/signup` | `farmers.create.request.json` → 201 `farmers.create.response.json` | no password |
| MUST | `GET /v1/farmers/{farmerId}` | `farmers.create.response.json` | |
| MUST | `GET /v1/tonight?farmerId=&date=&runId=` | `tonight.response.json` | the card. `status`: `ready`, `pending`, `no_run`. No `date` = tonight, live. With `runId`, an alert from another run counts as `pending`. `truth` is the station's morning reading where known, else `null` |
| MUST | `POST /v1/frost-report` | `{"farmerId", "date", "frostSeen"}` → 201 `frost-report.response.json` | the API adds area, rounded position, low-lying, time. A second report for the same night replaces the first |
| MUST | `GET /v1/live` | `live.response.json` | `liveNights` (each scheduled night since 18 Dec), `recentReports` (latest 50 morning taps with what we said), `lastRun`. Cached 30 s |
| MUST | `POST /v1/replay` | `{"date"}` → 202 `replay.response.json` | "Run this evening": starts the real state machine for an archived date. 429 if a run started in the last 60 s or one is still running |
| MUST | `GET /v1/runs?date=&runId=` | `run.response.json` | progress; no `runId` = the latest run for that date |
| SHOULD 1 | `POST /v1/push/subscribe` | `{"farmerId", "subscription"}` → `{"ok": true}` | |
| SHOULD 3 | `GET /v1/map?date=` | areas with band, farmers and report counts, plus `reports.by-date.response.json` points | |
| SHOULD 6 | `POST /v1/ask` | `ask.request.json` → `ask.response.json` | 30 per hour |

The fields that carry meaning (the rest is in the samples):

```jsonc
// Alert, inside the card
{
  "band": "red", "frostProb": 0.71, "chancePct": 71,      // this farmer's chance (5 C line if lowLying)
  "actionCode": "WATER_TONIGHT", "doBy": "20:00",
  "text": {"en": "...", "hi": "..."},                      // what Polly speaks is text.hi
  "audioUrl": "https://<signed>.mp3",                      // or "/audio/..." on static cards, or null
  "wording": "template",                                   // "template" | "bedrock"
  "numbersChecked": true,                                  // the code check passed on this text
  "why": {"tminC": 3.4, "sdC": 1.4, "thresholdC": 5.0, "lowLyingApplied": true,
          "frostProbModel": 0.71,                          // same chance with no area correction
          "areaCorrectionC": 0.0, "reportsUsed": 0, "rainOrCloudyNight": false,
          "inputs": {"tmin_fc": 3.4, "dew20": 1.2, "rh20": 86, "cloud_night": 8, "wind_night": 4.1},
          "modelVersion": "emos-v1", "source": "replay"},
  "next3Nights": [{"date": "...", "frostProb": 0.48, "chancePct": 48, "band": "amber"}]
}

// One night in a season file (field names are the fit script's; the export adds chancePct and outcome)
{"date": "2023-01-16", "forecastTminC": 4.1, "predictedTminC": 3.2, "sdC": 1.5,
 "frostProb": 0.71, "chancePct": 71, "band": "red",
 "observedTminC": 1.4, "frostObserved": true, "outcome": "hit",
 "simpleRuleAlert": true,
 "frostProbCorrectedYesNoReports": 0.74, "bandCorrectedYesNoReports": "red"}   // used only by the reports switch
```

### 3.3 The state machine `frost-nightly`

Input: `{"mode": "replay", "date": "2023-01-16", "runId": "r_...", "trigger": "button"}`. The schedule sends
`{"mode": "live", "trigger": "schedule"}` and `LoadAreas` fills in tonight's date and a new run ID.

| State (name on the graph) | Kind | Output |
| --- | --- | --- |
| `LoadAreas` | Lambda forecast-steps, `plan` | `step.loadareas.output.json`; creates the run record |
| `CloseLastNight` | Lambda forecast-steps, `closeNight` | `{closedDate, reports: {yes, no, unsure}, areaAdjust: "off"}` under `$.lastNight` |
| `EachArea` | Map over `$.cells`, **`MaxConcurrency: 3`**, item `{runId, date, mode, cell}` | list of per-area results |
| → `ScoreArea` | Lambda forecast-steps, `scoreCell` | `step.scorearea.output.json` (carries the Risk) |
| → `PickAction` | Lambda advisory-steps, `pickAction` | `step.pickaction.output.json`: alerts written, and `messagesToSpeak` (only the clips not yet in S3) |
| → `NeedsVoice?` | Choice | `messagesToSpeak` empty → skip to the end of the iteration |
| → `VoiceNote` | Lambda advisory-steps, `voiceNote` | `step.voicenote.output.json` |
| `MarkRunDone` | direct `dynamodb:updateItem` on `frost-runs` | sets `status = DONE`, `finishedAt` from the state's entry time |
| `Notify` (SHOULD 1) | Lambda frost-push | Catch everything → end |

Every Lambda task retries three times with backoff on Lambda throttling and `RetryableError`. Inside the Map a
Catch turns a failed area into `{cellId, failed: true}`, so one bad area never fails the run; a top-level Catch
marks the run `FAILED` with the same direct DynamoDB step. Progress counters (`cellsScored`, `cellsDone`,
`alertsWritten`) are atomic adds made by the steps as they go, so no step has to total anything.
In replay mode `LoadAreas` returns the areas that have farmers **and** archived data for that date.
The 07:30 schedule calls the same `closeNight` (it is idempotent), so late morning reports are picked up by the
evening run. A run over 50 areas makes about 100–150 short Lambda calls, never more than 3 at once.

### 3.4 Tables

| Table | Owner | Key | Index | Holds |
| --- | --- | --- | --- | --- |
| `frost-farmers` | farmers | `farmerId` | `byCell` (`cellId`, `farmerId`); `byKind` (`kind`, `farmerId`) | Farmers; one counter item per area (`farmerId = "CELL#<cellId>"`, `kind = "cell"`, `farmers`, `lat`, `lon`, `towns`; no `cellId` attribute) |
| `frost-risk` | forecast | `cellId`, `date` | `byDate` (`date`, `cellId`) | Risk (`risk.response.json`); live nights may gain `observedTminC`, `observedSource` typed by hand |
| `frost-reports` | forecast | `cellDate` (`"<cellId>#<date>"`), `farmerId` | `byDate` (`date`, `cellFarmer`); `byRecent` (`kind = "report"`, `reportedAt`) | one report per farmer per night (`frost-report.request.json`) |
| `frost-alerts` | advisory | `farmerId`, `date` | none | Alert with `audioKey` (the link is signed on read) |
| `frost-runs` | frostkit | `date`, `runId` | none | run progress; rate-limit items under `date = "LIMIT#<name>"` |
| `frost-areas` | forecast | `cellId` | none | area correction state (only when `AREA_ADJUST=on`) |
| `frost-messages` | advisory | `messageKey` | none | Bedrock-worded action sentences (SHOULD 2) |
| `frost-push-subs` | push | `farmerId` | none | push subscriptions (SHOULD 1) |

Never scan in a request path. `frostkit.db` converts floats and `Decimal` both ways.

### 3.5 Python interfaces (each package's `api.py`)

```
farmers.api    create_farmer(data) -> Farmer            get_farmer(farmer_id) -> Farmer | None
               list_by_cell(cell_id, on_date=None, limit=500, start=None) -> {"cellId", "farmers", "next"}
               list_cells() -> {"cells": [{"cellId", "lat", "lon", "towns", "farmers"}]}
               stage_for(crop, sowing_date, on_date) -> "early" | "mid" | "late"

forecast.api   get_risk(cell_id, date) -> Risk | None   risk_for_date(date) -> [Risk]
               score_now(cell_id, date) -> Risk | None  (archived dates only; scores and saves one area without a run)
               archive_dates() -> {"replayDates": [...], "seasonTowns": [...]}      towns() -> [{"name", "lat", "lon", "cellId"}]
               save_report(report) -> {"reportId", "area"}       report_status(cell_id, date, farmer_id) -> {"frostSeen", "area"}
               reports_for_date(date) -> reports.by-date shape   recent_reports(limit=50) -> [...]
               truth(cell_id, date) -> {"observedTminC", "frostRisk", "station", "source", "typedByHand"} | None
               season(town, winter) -> season.response shape     accuracy() -> dict     live_nights(since) -> [...]

advisory.api   get_alert(farmer_id, date) -> Alert | None        (signs audioUrl)
               make_alert(risk, farmer, run_id=None) -> Alert    (decide + compose + check + voice + save, for one farmer)
               get_advice(crop, stage, band, rain_or_cloudy) -> {"actionCode", "doBy", "text", "source"}
               pregenerate(use_bedrock) -> counts
```

---

## 4. Build briefs

### Rules for every builder

1. Edit only your own folder (P4 also writes `docs/design-system.md`). Do not `git commit`, `sam deploy` or run any AWS command that creates or changes resources. Do not edit `.context`. Put needs and open points in your final message.
2. Python 3.12, standard library plus `boto3`. No NumPy. No new dependency without the lead.
3. Import shared helpers from `frostkit` and model functions from `emos`. Never copy either. If `frostkit` is not there yet, start with your pure logic and tests; it arrives within the first hour (spec in 5.1).
4. The core of every handler is a **pure function over contract-shaped dictionaries**; the handler only loads and saves. Test with the files in `contracts/`.
5. Reach other packages through `frostkit.deps.farmers()`, `.forecast()`, `.advisory()`. With `FROST_FAKES=farmers,forecast` (any subset) those are fakes answering from `contracts/`, so your package runs before the others exist.
6. No AWS locally: tests and the local server use `moto` (in-memory DynamoDB and S3) through `frostkit.local`. Run `.venv/bin/pytest <your tests folder> -q` and `ruff check <your folder>`.
7. **Never invoke a Lambda from a Lambda, never start threads that call AWS in parallel inside a request, never add reserved concurrency.** The account allows 10 executions in total.
8. No secrets. No Hindi words in English prose, comments or English UI strings.
9. One JSON log line per meaningful event (`frostkit.log.event("alerts_written", cell=..., n=...)`).
10. Label anything replayed or simulated wherever it is shown. Never print a number the scripts did not produce.
11. MUST before SHOULD. SHOULD code sits behind a flag that defaults to off.

### 4.1 `services/farmers` (P1)

**Purpose:** who the farmers are and where; growth stage; the demo farmers.

**Files:** `farmers/__init__.py`, `api.py`, `store.py`, `stage.py`, `validate.py`, `seed.py`; tests in `services/farmers/tests/`.

**MUST**
- `create_farmer`: validate (`village` 1–80 characters, the town name or "My location"; `lat` 6–38, `lon` 68–98; `crop` potato or mustard; `sowingDate` a real date; `lowLying` boolean, default false; `language` default `hi`; optional `name`). `cellId` from `emos.cell_id`. ID `f_` + 12 random lowercase letters and digits unless the caller passes `farmerId` (seeding). Conditional write; only a new farmer adds 1 to the area counter item. Returns the Farmer with today's `stage` and `inReplayArea` (the area is among `forecast.api.towns()`).
- `get_farmer`; `list_by_cell` (query `byCell`, paged; each Farmer carries the stage for `on_date`); `list_cells` (query `byKind`).
- `stage_for` with the day counts and year shift in 3.1.
- `seed.py` (`python -m farmers.seed --per-cell 4`): deterministic farmers `f_demo_0001...` in every town from `forecast.api.towns()`; alternating potato and mustard; a quarter low-lying; sowing dates spread from 10 October to 10 December. `f_demo_0001` (potato, low-lying) and `f_demo_0002` (mustard) sit at the season town from `contracts/demo.json`. Safe to run twice.

**Tests:** stage boundaries and the year shift; every validation error; area counter on create and on re-seed; paging; seed idempotent and the two demo farmers land in the season town's area.

**Local:** `FROST_FAKES=forecast,advisory`.

**Done:** tests and ruff pass; the interface in 3.5 matches exactly; seeding the local tables puts farmers in every town.

**If SHOULD 6 is opened (lead's call, Fri 22:00):** `farmers/assistant/` with `ask(farmer_id, question, language, date)` returning `ask.response.json`; tools `get_farmer()`, `get_tonight_risk()`, `get_crop_advice()`, all bound to the farmer on the server; `rules` engine for the three buttons (water tonight? cover the crop? what is the chance?) and a fixed line for everything else; `converse` engine as in section 2; every answer through `advisory.check`; 20 test questions (12 answerable, 8 that must get the fixed line: chemical names, doses, medical, off-topic, prompt injection).

### 4.2 `services/forecast` runtime (P2)

**Purpose:** turn an evening's forecast for an area into a Risk; produce the season and live score data; keep the morning reports. The training agent owns `model/` and `training/`; do not edit them, and do not touch `tests/test_emos.py`.

**Inputs (read the real files; they win over this description)**
- `model/coefficients.json`; `model/accuracy.json` (`leaveOneStationOut.byBand`, `reliabilityLeaveOneStationOut`, `perStationLeaveOneStationOut` with `lat` and `lon`, `loopBacktest`, `seasonStripSummary`, `headlines`, ...).
- `model/replay/2023-01-16.json`: 50 areas × nights 15–18 Jan 2023, each night with `features` and the stored prediction; `stationTruth`.
- `model/season/<town>.json`: per winter a summary (`byBand`, `amberOrRed`, `rule`, `withYesNoReports`, ...) and `nightsDetail` rows (`date`, `forecastTminC`, `predictedTminC`, `sdC`, `frostProb`, `band`, `observedTminC`, `frostObserved`, `simpleRuleAlert`, corrected variants). Each winter was predicted by a model fitted without that station and without that winter.
- **Two additions asked of the training agent** (the lead relays; until they land use the stated fallback):
  1. each `nightsDetail` row gains `features`, and each winter gains the `coefficients` of its held-out fit, so the Lambda re-scores a season night with `emos.predict` and reproduces the strip. Fallback: use the row's stored `predictedTminC` and `sdC` as the mean and spread and mark `why.source = "replay (stored prediction)"`;
  2. archives for a held-out winter say which coefficients to use (top-level `coefficients`), so the 50-area replay of the hero night agrees with the strip. Fallback: the final coefficients, and the page says the hero-night areas were scored by the final model.

**Files:** `forecast/__init__.py`, `api.py`, `steps.py` (dispatch on `event["op"]`: `plan`, `closeNight`, `scoreCell`), `sources.py`, `score.py` (pure), `store.py`, `reports.py`, `season.py`, `live.py`, `learn.py`; tests in `services/forecast/tests/`.

**MUST**
- `sources`: load model files from `s3://$BUCKET/model/...` when `MODEL_SOURCE=s3`, else from the bundled `model_data/`; cache in memory. `archive(cell_id, date)` returns features (or a stored prediction) and the coefficients to use, looking first in the replay file, then in the season file of the town whose station falls in that area. `fetch_live(lat, lon)`: one GET to `https://api.open-meteo.com/v1/forecast` at the area centre, `hourly=` `emos.HOURLY_VARS`, `timezone=Asia/Kolkata`, `forecast_days=4`, 10 s timeout; 429 or 5xx raises `RetryableError`.
- `score.make_risk(features_or_prediction, coeffs, area_correction, meta) -> Risk`: `emos.predict` for the 4 °C line with and without the correction; the 5 °C line from the same mean and spread (`emos.normal_cdf((5.0 - mean) / sd)`); `emos.rain_or_cloudy_night`; `inputs`; `next3Nights` when the following nights are available.
- `plan`: areas from `farmers.list_cells()`; replay keeps those with archived data and rejects unknown dates; live uses `clock.night_date()`. Creates the run (`frostkit.runs.create`).
- `scoreCell`: archive or live fetch → `make_risk` → save → add 1 to the run's `cellsScored` → return `{runId, date, mode, risk}`.
- `score_now(cell_id, date)`: the same scoring for one archived area and date with no run.
- Reports: `save_report` (replace, not duplicate; returns area counts); `report_status`; `reports_for_date`; `recent_reports` (query `byRecent`, newest first, joined with what we said from the Risk).
- `closeNight`: for last night, count each area's reports, log one line, return the totals. With `AREA_ADJUST=on` also run `learn.apply` (below). Idempotent.
- `season(town, winter)`: the trimmed strip from the season file, adding `chancePct`, `outcome`, `cellId` and the demo farmer IDs (called by the export script, not by the API). `truth(cell_id, date)`: the station's morning minimum for season and replay nights; for live nights, `observedTminC` typed onto the Risk by `scripts/add_truth.py`.
- `live_nights(since)`: for each date from `since` to last night, the run status, counts of areas by band, and one row per town in `demo.json` `scoreTowns` with our call, the typed truth if any and that night's report counts.
- `accuracy()`: `accuracy.json` unchanged.

**Behind `AREA_ADJUST` (built last; switched on only by the Fri 10:00 gate):** `learn.apply(date)`: for each area and each night later than its `lastAppliedDate`, if it has at least 3 yes/no reports and no tie, one call to `emos.update_bias_from_report(prev, majority_is_yes, mean_without_correction, sd, alpha)` with the fit script's `alpha` (0.1); write `frost-areas`. `scoreCell` passes the stored correction to `make_risk` only when the flag is on.

**Tests:** replay parity (scoring the replay file's features through `make_risk` reproduces its stored `tminC`, `sdC`, `frostProb` to 0.01); a season night scored through `score_now` equals the strip's `frostProb` and `band`; live path on a recorded Open-Meteo response saved under `tests/data/`; 4 °C and 5 °C numbers on fixed inputs; report replace; `recent_reports` order; `closeNight` idempotent; `outcome` for all four cases; `live_nights` with and without typed truth; `learn.apply` (needs 3, skips ties, idempotent, moves the next chance the right way, does nothing when the flag is off).

**Local:** `FROST_FAKES=farmers`; replay and season need no network; one optional test marked `network` calls Open-Meteo.

**Done:** tests and ruff pass; `steps.handler({"op": "scoreCell", ...})` on a replay area returns the sample shape; `season()` for every town and winter returns 85–92 nights whose outcome counts equal the file's summary.

### 4.3 `services/advisory` (P3)

**Purpose:** one action per farmer, worded simply, checked by code, spoken in Hindi, saved as an Alert.

**Files:** `advisory/__init__.py`, `api.py`, `steps.py` (`pickAction`, `voiceNote`), `advice_table.csv`, `decide.py` (pure), `templates.json`, `wording.py`, `check.py`, `voice.py`, `store.py`, `pregenerate.py`; tests in `services/advisory/tests/`.

**MUST**
- `advice_table.csv`: `crop, stage, actionCode, doBy, text_en, source_name, source_url` for potato and mustard × 3 stages × 4 action codes (24 rows). Only what the PAU and IMD sources in `PLAN.md` section 9 say. No chemical, no dose, no water depth.
- `decide(risk, farmer)`: low-lying farmers use `frostProbLowLying`, `bandLowLying`, `frostProbModelLowLying` and `thresholdC = 5.0`, others the plain fields and 4.0. Green → `NO_ACTION` ("Nothing to do tonight"). Amber → `COVER_AND_CHECK` (never asks for water). Red → `SKIP_RAIN` if `rainOrCloudyNight`, else `WATER_TONIGHT` (always "move your planned watering to this evening and keep it light", never an extra watering).
- `templates.json`: hand-written `en` and `hi` action sentences for the 24 rows, and the chance sentence in both languages. `NO_ACTION` text carries no number.
- `wording.compose(crop, stage, actionCode, chancePct, doBy) -> {"en", "hi", "wording"}`: chance sentence + action sentence + "before <hour>" where the row has one. Action sentence from `frost-messages` when present (SHOULD 2), else the template.
- `check.check_message(text, facts) -> (ok, reasons)`, where `facts = {chancePct, doBy, actionCode, crop}`: every number found in the text (ASCII or Devanagari digits) is the chance or the "do it by" hour; the text has the required action words for its code and none of the opposite code's (a watering text never says "do not water", an amber text never asks for water); no entry from the chemical and brand name list, no dose pattern (number + ml, g, kg, litre, per acre); at most about 220 Hindi characters. Used on every composed text in both languages; `numbersChecked` on the Alert records the result; a failing text falls back to the plain template and is logged.
- `voice.exists(audio_key) -> bool` (`HeadObject`) and `voice.create(text_hi, audio_key) -> "created" | "failed"`: Polly (`VOICE_ID`, `VOICE_ENGINE`, `hi-IN`, SSML at 90% rate) then `PutObject` (`audio/mpeg`). Kajal failing → Aditi standard → `failed`. `VOICE_MODE=off` reports every clip as existing and creates nothing.
- `pickAction` (per area): all farmers of the area for that date; group by (crop, stage, lowLying); decide, compose and check once per group; batch-write one Alert per farmer (green too) with `why` and `next3Nights` from the Risk; add to the run's `alertsWritten`; check which clips exist and return only the missing ones as `messagesToSpeak`; if none are missing, add 1 to `cellsDone` here.
- `voiceNote`: `voice.create` for each message; add 1 to the run's `cellsDone`; return counts.
- `get_alert` (signs the link for one hour only if the audio object exists, else `audioUrl: null`); `make_alert(risk, farmer)` for a single farmer (creates the clip in the same call); `get_advice`.

**SHOULD 2:** `pregenerate(use_bedrock=True)`: for each of the 24 rows ask Claude Haiku 4.5 (Converse, `MODEL_ID`, temperature 0.2) to reword the English action into one or two short sentences of simple spoken Hindi (strict prompt: reword only, same action, no numbers, no chemicals); run `check_message`; store passes in `frost-messages` with `wording: "bedrock"` and the model ID; log one line per call. Errors and failed checks leave the template in place and are counted, never raised. **SHOULD 4:** `text.share` (message plus the app link).

**Tests:** every (band, rain, low-lying) case of `decide`; all 24 × 2 templates compose with no unfilled placeholder and pass the check; 20 bad texts fail it (wrong number, extra number, opposite action, chemical name, dose, too long, Devanagari digits that do not match); voice exists, created and failed with a fake Polly; `pickAction` on the sample Risk and farmers writes one Alert per farmer equal to `alerts.response.json` field for field and lists only missing clips; `pregenerate` with a fake Bedrock that returns a good answer, a wrong number, a chemical name and an exception.

**Local:** `FROST_FAKES=farmers,forecast VOICE_MODE=off`.

**Done:** tests and ruff pass. Open point for a person: a Hindi speaker reads `templates.json` and later listens to every cached clip.

### 4.4a `web/api` (P4): the public API function

**Purpose:** the only HTTP entry: routing, validation, run control, the card. No business rules of its own. One Lambda execution per request, no parallel AWS calls.

**Files:** `frostapi/__init__.py`, `handler.py` (router over the HTTP API v2 event), `routes_farmer.py`, `routes_tonight.py`, `routes_reports.py`, `routes_live.py`, `routes_runs.py`, `pipeline.py`, `local.py`; tests in `web/api/tests/`.

**MUST**
- Routes and shapes of 3.2. Unknown route → 404; uncaught exception → 500 `INTERNAL`, logged, no stack trace in the body; bodies over 20 KB rejected. `Cache-Control` per section 2 (`no-store` on anything `pending` and on `/v1/runs`).
- `GET /v1/tonight`: farmer → `advisory.get_alert`. If there is none and the date is archived, build it on the spot: `forecast.get_risk` or `forecast.score_now` → `advisory.make_alert`. If there is none and the date is live: `pending` when a run for that date is `RUNNING`, else `no_run`. Add `truth` (`forecast.truth`), `report` (`forecast.report_status`) and the latest run.
- `POST /v1/frost-report`: look up the farmer; add `cellId`, position rounded to 2 decimals, `lowLying`, `reportedAt`, `mode` (replay if the date is archived); reject future dates; return area counts and what we said.
- `GET /v1/live`: `forecast.live_nights(since=demo.liveSince)`, `forecast.recent_reports`, the latest live run.
- `pipeline.start(date, mode, trigger)`: `PIPELINE_MODE=sfn` → `StartExecution` on `STATE_MACHINE_ARN`, execution name = run ID; `PIPELINE_MODE=inline` (local only) → run the same step handlers in the same order in a background thread so progress shows. `POST /v1/replay`: the date must be archived; `frostkit.limits.allow("replay", 60)`; no run for that date `RUNNING` in the last 5 minutes; else 429.
- `local.py`: `python -m frostapi.local` serves the handler on `http://localhost:8100` over in-memory tables (`frostkit.local.start()`), seeds the demo farmers, sets `PIPELINE_MODE=inline` and `VOICE_MODE=off`, and adds permissive CORS (only here).

**SHOULD:** `POST /v1/push/subscribe` (1); `GET /v1/map` (3); `POST /v1/ask` (6).

**Tests:** every route against fakes returns its sample shape; the full local chain with the real packages: sign up → open a season night (card built on the spot, band equals the strip's) → replay the hero date → poll runs to `DONE` → tonight `ready` → frost report → it is first in `/v1/live` `recentReports`; rate limit returns 429 with `retryAfterSec`; cache headers present.

**Done:** `python -m frostapi.local` plus the web app in real mode plays the whole demo on a laptop with no AWS.

### 4.4b `web/app` (P4): the React app

**Purpose:** what the judges see. One column, phone width (about 420 px, centred on desktop so recordings read as a phone), usable at 360 px, first paint under 3 seconds on a phone. English on screen; the voice is Hindi.

**First:** `docs/design-system.md`: three band colours plus one accent, one typeface, spacing scale, touch targets at least 48 px, and the rule that colour is never the only signal (every band has an icon and a word; hits, misses and false alarms differ by shape: solid, ringed, hollow). One brand everywhere: "Frost Alert", "One call at dusk. Scored every morning."

**Stack:** React + Vite + TypeScript, Tailwind, `react-router` HashRouter, Vitest. `src/api.ts` is the only place that fetches. Two sources: **static files** under `/data` and `/audio` (same origin; in development they are whatever `scripts/export_static.py --local` wrote into `public/`), and the **API** at `config.apiUrl`. `VITE_API_MODE=mock` answers both from copies of `contracts/*.json` (with a fake run that goes from `pending` to `ready`), so the app is built before anything else exists.

**Rule:** a season night for a demo farmer is read from `/data/cards/...` first and from the API only if the file is missing. The score page must render fully from static files when the API is unreachable; only "live nights", "recent reports" and "Run this evening" need the API, and each shows a quiet retry line if it fails.

**MUST screens**

| Screen | Content | Video beat |
| --- | --- | --- |
| Tonight card (home) | Opens with no sign-up on the demo farmer's real card for tonight. Band colour, icon and word; chance ("71%"); one action in large type with "before 8 PM"; play button for the Hindi note; green nights say "Nothing to do tonight"; "Why this number?" (forecast minimum and spread, frost line 4 or 5 °C and why, inputs, data source, model version, "for your area, adjusted for your field", the limits: air at 2 m, 25 km grid); "Replay · real forecast of <date>" on archived nights; the "last run" line | 0:00–0:08, 0:30–0:44 |
| Morning state | "Did frost hit your field?" Yes / No / Not sure; then the station line where known ("Station: 1.4 °C. We said 71%.") and "your answer is on the public score" with a link | 0:08–0:16, 0:44–1:14 |
| Set-up | Town from a list or "use my location", crop (two tiles), sowing date, low-lying switch, optional name; no password, no map; `farmerId` kept in `localStorage` | 0:30–0:44 |
| Score page with the winter test | The strip: about 90 squares in date order, coloured and marked by band, frost mark on frost-risk mornings, hits solid, misses ringed, false alarms hollow; "play" animates it while counters run (evenings, frost-risk mornings, caught, missed, false alarms); town and winter pickers; the line "This winter and this station were not used to fit the model that made these calls". Click a square → that evening's card (potato or mustard demo farmer) with "Run this evening" (calls `/v1/replay`, shows run progress, then the card from the API). Below: by-band table for all stations ("when it said red, it froze N of M mornings"), misses in plain words, the simple-rule comparison and the "morning reports" switch **only if** `config` enables them, reliability chart, per-station table, live nights since 18 Dec, recent morning reports, method in three lines, the definition of a frost-risk night | 0:08–0:16, 1:14–1:54 |

Behaviour: poll `/v1/runs` every 3 s while a run is `RUNNING` and refetch the card when it changes; on 429 wait and show the stored card with a short note; a failed fetch shows a retry line, never a blank screen. The strip and the architecture animation are HTML and CSS (they are captured for the video).

**SHOULD:** push opt-in and service worker (1, with P5); "Worded by Amazon Bedrock · numbers checked by code" tag from `alert.wording` (2); reports map page (3); WhatsApp share (`navigator.share` with the mp3 and text where supported, else a `wa.me` link) (4); Ask screen with three buttons and a mic (6).

**Tests (Vitest):** outcome → mark mapping; counters over a season sample; the card in each state (red, amber, green, `pending`, `no_run`, morning asked, morning answered, no audio); static-first fallback to the API; API client in mock mode. `npm run build` has no type errors.

**Done:** in mock mode the whole video path can be clicked through; with exported static files and no API the winter test still works end to end; against the local API the rest works with real data.

### 4.5 `web/push` (P5; SHOULD 1; isolated from Friday)

**Purpose:** a real phone buzzes when the pipeline finishes. Nothing here may touch the MUST path until the lead merges it.

**Files:** `web/push/README.md` (how to test on an Android phone), `push/handler.py` (state `Notify`: read `frost-push-subs`, `advisory.get_alert` per subscriber, send one after another; a failed or expired subscription is deleted, never raised), `requirements.txt` (`pywebpush`), `gen_vapid.py`; in the app, behind `features.push`: `sw.js` (shows the notification; a tap opens the card), the opt-in button, the subscribe call.

**Done:** on a real Android phone with the installed web app closed, "Run this evening" ends with a notification that opens the card. Proven on a branch deploy by Sat 12:00, or it is not merged.

---

## 5. Integration and deploy (the lead)

### 5.1 First hour

- `shared/frostkit/`: `http.py` (parse an HTTP API v2 event, base64 bodies, `reply` with cache headers, `ApiError`), `db.py` (tables from `TABLE_*` variables, float/Decimal, paged query, batch write), `tables.py` (the 3.4 definitions, used to create tables under `moto`), `clock.py`, `ids.py`, `runs.py` (create, add progress, finish, latest), `limits.py`, `deps.py` (real package or fake from `contracts/`), `local.py`, `log.py`, `errors.py` (`RetryableError`).
- `pyproject.toml` (pytest `pythonpath`: `shared`, `services/farmers`, `services/forecast`, `services/forecast/model`, `services/advisory`, `web/api`; ruff), root `.venv` (`uv venv && uv pip install boto3 "moto[dynamodb,s3]" pytest ruff`).
- `template.yaml` and `statemachine/nightly.asl.json` per sections 1 and 3.3 with placeholder handlers, `cfn-lint` clean, deployed (Gate A).
- `.github/workflows/ci.yml`: ruff, pytest, `sam validate --lint`, `npm ci && npm test && npm run build` in `web/app`. Badge in the README.
- `docs/claims.md` started with the training agent: one row per number that may be spoken or shown, with the command that prints it.

Variables set by the template: `TABLE_FARMERS`, `TABLE_RISK`, `TABLE_REPORTS`, `TABLE_ALERTS`, `TABLE_RUNS`, `TABLE_AREAS`, `TABLE_MESSAGES`, `TABLE_PUSH_SUBS`, `BUCKET`, `STATE_MACHINE_ARN`, `PIPELINE_MODE=sfn`, `MODEL_SOURCE=s3`, `VOICE_MODE=polly`, `VOICE_ID=Kajal`, `VOICE_ENGINE=neural`, `AREA_ADJUST=off`, `MODEL_ID`, `GIT_SHA`. Feature flags for the app live in `/data/config.json`, written by the export script.

### 5.2 Scripts

| Script | Does |
| --- | --- |
| `scripts/build.sh` | Assembles `.build/app/`: `shared/frostkit`, the four packages, `emos.py` at the top level, `model_data/` (coefficients, accuracy, replay, season), `contracts/demo.json`, an empty `requirements.txt`. SAM is never pointed at a source folder (`services/forecast/training/.venv` must not be packaged) |
| `scripts/deploy_all.sh` | `build.sh` → `sam build` → `sam package` + `aws cloudformation deploy --role-arn ...frost-cfn-exec` (section 0, "Deploying") → sync `model_data/` to `s3://<bucket>/model/` → `seed.sh` → `export_static.py` → `deploy_web.sh` → `e2e.sh aws` |
| `scripts/env.sh` | Exports stack outputs for scripts that run package code from the laptop |
| `scripts/seed.sh` | `python -m farmers.seed` on the deployed tables |
| `scripts/export_static.py` | Runs package code from the laptop (no Lambda): writes `web/app/public/data/config.json` (API address, demo and season settings, towns, flags), `accuracy.json`, every `season/<town>_<winter>.json`; for each night of the chosen town and winter scores the area, builds the two demo farmers' alerts, makes any missing voice clip in S3, and writes the card file plus a copy of the clip under `public/audio/`. `--local` does the same with in-memory tables and no voice |
| `scripts/deploy_web.sh` | Build `web/app` → zip `dist/` → `aws amplify create-deployment` → upload → `start-deployment` → print the live link |
| `scripts/run_local.sh` | `export_static.py --local`, `python -m frostapi.local`, `npm run dev` |
| `scripts/e2e.sh local\|aws` | The checks in 5.3; non-zero exit on the first failure. **Run after every merge** |
| `scripts/pick_evidence.py` | Prints, from `accuracy.json` and the season files: frost-risk nights, hits, misses and false alarms per town and winter; candidate hero nights (highest honest chance with a station-confirmed cold morning); the yes/no loop gain; the rule comparison. Input to the Fri 10:00 gate |
| `scripts/add_truth.py` | Writes a station's morning minimum, typed by a person from the IMD daily bulletin, onto a live night's Risk with `observedSource` (SHOULD 5) |
| `scripts/demo_reset.sh` | Deletes reports, alerts, risk and runs for archived dates (needs AWS credentials; not a public route) |
| `scripts/pregenerate_messages.py` | `advisory.api.pregenerate(use_bedrock=True)`; prints counts (SHOULD 2). Re-run `export_static.py` afterwards so the static cards carry the new wording and clips |
| `scripts/gate0.sh` | The `frost-hello` checks |

### 5.3 The order to verify (`e2e.sh`)

1. **Static:** the web link returns 200 signed out; `/data/config.json` has the season town, replay dates and towns; the chosen `/data/season/...json` has 85–92 nights whose outcome counts equal its summary; the hero night's `/data/cards/...json` is `ready` with `numbersChecked: true`, and its `/audio/...mp3` downloads as `audio/mpeg` over 5 KB.
2. `GET /v1/ping` answers.
3. `POST /v1/signup` in the season town returns a Farmer with the expected `cellId` and `inReplayArea: true`.
4. **Replay:** `POST /v1/replay` with the hero date returns a run ID; `GET /v1/runs` (every 3 s) reaches `DONE` within 4 minutes with `cellsDone == cellsTotal`.
5. **Risk:** the hero area's `frostProb` in the card's `why` equals `emos.predict` on the archived features (computed in the script) to 0.01, and its band equals the strip's square for that date.
6. **Alert:** `GET /v1/tonight` for the new farmer on the hero date is `ready`; the band follows the low-lying rule; `text.hi` is not empty; `numbersChecked` is true; `truth` is present.
7. **Hindi audio:** the card's signed `audioUrl` downloads with status 200, `audio/mpeg`, over 5 KB. (A person listens; the script cannot.)
8. **Any square:** `GET /v1/tonight` for the new farmer on another season date with no run returns `ready`.
9. **Morning tap:** `POST /v1/frost-report` returns 201; the report is first in `GET /v1/live` `recentReports`.
10. After the first scheduled run: `GET /v1/live` has a `liveNights` row and `lastRun`.
11. On AWS only: the execution for step 4 succeeded with no more than 3 Lambda executions at once (CloudWatch `ConcurrentExecutions`); both schedules exist and are enabled; a burst of 30 quick GETs gets some 429s and no 5xx.

Before the first 16:30 run, start one live run by hand (`aws stepfunctions start-execution` with
`{"mode":"live","trigger":"manual"}`) and read tonight's card with no `date`.

### 5.4 What each MUST looks like on camera

| Item | App shot | Console shot | If it is not ready |
| --- | --- | --- | --- |
| M1 winter test | Strip playing with counters; click a square → card with voice; "Run this evening" | S3 `model/season/` | The strip and cards are static files; they play regardless |
| M2 engine | "Why this number?" open | none (repo, model card, `claims.md`) | n/a |
| M3 card | Phone playing the Hindi note, English subtitles | S3 `audio/` listing | Card without the play button |
| M4 pipeline | One take: press run, card turns red | Step Functions graph going green with the Map fanning out; Scheduler entry (Asia/Kolkata) beside real runs on 18, 19, 20 Dec; the CloudFormation stack | Stored card from an earlier run |
| M5 morning tap | One tap; row appears on the score page | DynamoDB "Explore items" on `frost-reports` right after the tap | n/a |
| M6 score | By-band table, misses, reliability chart, live nights | none | n/a |
| M7 set-up | Town, crop, date, switch, done in 20 seconds | DynamoDB `frost-farmers` item | The demo farmer needs no set-up |
| M8 wording | Advice table beside the spoken text with the checked numbers highlighted | none | n/a |

Before each take: `demo_reset.sh`, one warm-up replay, reset again, then record. Nobody else uses the link during a
take (10 executions). Real clock; blur the account number.

---

## 6. Schedule and checkpoints (IST)

| When | Who | Must be true |
| --- | --- | --- |
| Fri 00:45 – 01:45 | Lead, a person | Gate 0 under way (Bedrock form, concurrency approval, `frost-hello` proven and deleted). `frostkit`, `.venv`, `template.yaml` skeleton, CI. Builders P1–P4 launched with section 3, the rules and their brief; P5 may start |
| Fri 02:00 | Lead, training agent | **Gate A (strategy).** `frost-alert` deployed with placeholder handlers and `/v1/ping` answering on the HTTP API. Fit script prints its numbers; season strips and score data written; model files in S3 |
| Fri 09:00 | Builders | Every package: MUST code, unit tests and ruff green, running alone against fakes. Web app clickable in mock mode. `docs/design-system.md` written |
| Fri 10:00 | Lead, team | **Evidence gate.** From `pick_evidence.py`, written into `contracts/demo.json`, the model card and `docs/claims.md`: replay town, winter and hero night; band lines; loop gain yes or no (sets `AREA_ADJUST` and the reports switch); rule comparison yes or no |
| Fri 12:00 | Lead | `e2e.sh local` green with all real packages, no AWS |
| Fri 14:00 | Lead | **Gate B: thin slice public.** On the Amplify link: the winter strip from real data and the hero night's card with voice (`e2e.sh aws` steps 1–8) |
| Fri 16:00 | Lead | **Schedule armed**, one manual live run checked. The 16:30 run is the first real night; watch it and fix by 17:30 if it fails |
| Fri 22:00 | All | **Gate C.** M4, M5, M6 on the public link (`e2e.sh aws` all steps). Bedrock re-tested: Farm Assistant is in or out. Commit and push |
| Sat 07:30 | Lead | First `closeNight` run checked; a person types the first truth reading |
| Sat 10:00 | Lead | Last call for Bedrock wording: if Converse works, run pre-generation, re-export, switch the flag; if not, Bedrock leaves the diagram |
| Sat 12:00 | All | **Gate D: MUST frozen.** `e2e.sh aws` green three times from a reset; the whole path done signed out on a real Android phone on mobile data; a Hindi speaker has heard every clip under `public/audio/`. Web Push merged only if proven on that phone. Tag `must-freeze` |
| Sat 12:00 – 18:00 | Builders | SHOULD in the strategy's order: Web Push (if proven) → Bedrock wording → reports map → WhatsApp share → truth column → Farm Assistant. Each merges only if `e2e.sh aws` stays green; anything not green by 18:00 is switched off by its flag |
| Sat 16:30 | Lead | Second scheduled night checked |
| Sat 18:00 – 22:00 | People, lead | Record every shot in 5.4, several takes, from a reset. Fixes only |
| Sat 22:00 | All | **Feature freeze.** Services not running leave the diagram, README and script. First full video cut. `claims.md` matches what the scripts print |
| Sun 08:00 | People | Submissions open. README final. Repo public (history untouched), secret scan, CI badge green |
| Sun 08:00 – 16:00 | People | Video polish, voice-over, captions; model card; AI-tools list; data credits |
| Sun 16:00 | People | Final video uploaded and checked signed out |
| Sun 16:30 | Lead | Third scheduled night; do not deploy between 16:15 and 16:45 on any day |
| Sun 20:00 | Lead | `e2e.sh aws` green on the public link; budget alert on |
| Sun 21:00 – 22:00 | One person | Submission sent. Two hours of slack |

**If a gate slips:** past Gate B by 3 hours → ship the static winter test and the demo farmer's card first, set-up
later. Past Gate C → the live nights table and recent reports list go last; never the strip, the card, the voice
or the pipeline run. After Gate D the MUST path changes only for bug fixes.

**Housekeeping:** the lead commits each folder's work at every checkpoint with a plain message (history must match
the event; never rewrite it) and alone updates `.context`. After the event: empty the bucket, then
`sam delete --stack-name frost-alert`.
