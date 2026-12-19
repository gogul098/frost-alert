# Contracts

Final set, matching `WINNING_STRATEGY.md` (round 2) and `BUILD_PLAN.md` section 3. One SAM stack: the browser
reads static files from the web host and talks to one public HTTP API; the four packages talk to each other
through Python functions; Step Functions passes JSON between pipeline steps. Sample bodies are in
[`contracts/`](../contracts/); they are also the test fixtures and what the fakes return.
**Numbers in the samples are placeholders. Never quote them.**

Change a contract only through the lead, who updates the sample and tells every builder. Fields may be added,
never renamed or removed.

## Static files on the web host (no Lambda)

Written by `scripts/export_static.py` before each web deployment. The account allows only 10 concurrent Lambda
executions, so everything that does not change per request is a file.

| Path | Sample | Content |
| --- | --- | --- |
| `/data/config.json` | [config.response.json](../contracts/config.response.json) | brand, API address, demo and season settings, town list, feature flags |
| `/data/accuracy.json` | `services/forecast/model/accuracy.json` | the fit script's score data, unchanged |
| `/data/season/<town>_<winter>.json` | [season.response.json](../contracts/season.response.json) | the winter strip: our call, the station's morning minimum and the outcome for every evening; all 80 town-winters |
| `/data/season_index.json` | `services/forecast/model/season_index.json` | unchanged: 80 town-winters, `byWinter`, `worstWinterOverall`, `totals` |
| `/data/wall.json` | [wall.response.json](../contracts/wall.response.json) | every strip as one character per evening (`g G a A r R -`), with totals; one fetch, under 60 KB |
| `/data/december.json` | [december.response.json](../contracts/december.response.json) | "this winter so far", retro part, from `model/retro/` |
| `/data/cards/<town>_<winter>/<crop>/<date>.json` | [tonight.response.json](../contracts/tonight.response.json) | the demo farmer's card for that evening (chosen town and winter) |
| `/audio/v1/hi/<crop>/<stage>/<ACTION>/n<pct>.mp3` | | the voice clips those cards play |

## Public HTTP API (`web/api`, function `frost-api`, behind API Gateway)

| Tier | Method and path | Request | Response |
| --- | --- | --- | --- |
| MUST | `GET /v1/ping` | none | `{"ok": true, "version": "<git sha>"}` |
| MUST | `POST /v1/signup` | [farmers.create.request.json](../contracts/farmers.create.request.json) | 201 [farmers.create.response.json](../contracts/farmers.create.response.json) (a Farmer) |
| MUST | `GET /v1/farmers/{farmerId}` | none | a Farmer |
| MUST | `GET /v1/tonight?farmerId=&date=&runId=` | none | [tonight.response.json](../contracts/tonight.response.json); the Alert inside is [alerts.response.json](../contracts/alerts.response.json) |
| MUST | `POST /v1/frost-report` | `{"farmerId", "date", "frostSeen"}` | 201 [frost-report.response.json](../contracts/frost-report.response.json) |
| MUST | `GET /v1/live` | none | [live.response.json](../contracts/live.response.json) |
| MUST | `POST /v1/replay` | `{"date": "2023-01-16"}` | 202 [replay.response.json](../contracts/replay.response.json); 429 `RATE_LIMITED` |
| MUST | `GET /v1/runs?date=&runId=` | none | [run.response.json](../contracts/run.response.json) |
| SHOULD 1 | `POST /v1/push/subscribe` | `{"farmerId", "subscription"}` | `{"ok": true}` |
| Built 19 Dec, off by default (as built; the row above is the first plan) | `GET /v1/push/key` · `POST /v1/push/subscribe` · `POST /v1/push/unsubscribe` | `{"farmerId", "subscription": {"endpoint"}, "lang"?}` (subscribe); `{"farmerId"}` (unsubscribe) | key: `{"enabled", "publicKey"}`; subscribe: 201 `{"farmerId", "subscribed": true}`. Only addresses at known push services are accepted. The push itself is sent by `pickAction` (live, amber or red), not by a separate Lambda |
| SHOULD 3 | `GET /v1/map?date=` | none | areas with band, farmers and reports; points as in [reports.by-date.response.json](../contracts/reports.by-date.response.json) |
| SHOULD 6 | `POST /v1/ask` | [ask.request.json](../contracts/ask.request.json) | [ask.response.json](../contracts/ask.response.json) |

Throttling: 5 requests a second (burst 5, so the API cannot take the pipeline's share of the account's 10 Lambda executions) at API Gateway; `POST /v1/replay` once a minute. GET responses carry
`Cache-Control` (archived nights 5 minutes, live card and `/v1/live` 30 seconds, `/v1/runs` and anything
`pending` none). Replies that hold a farmer's profile (`GET /v1/farmers/{farmerId}`, `GET /v1/tonight`) say
`private`, so only that person's browser keeps them, never a shared cache (20 Dec, security review).

## Pipeline steps (state machine `frost-nightly`)

Execution input: `{"mode": "replay" | "live", "date"?, "runId"?, "trigger": "button" | "schedule" | "manual"}`.
The Map runs at most 3 areas at once.

| State | Kind | Output |
| --- | --- | --- |
| `LoadAreas` | Lambda `frost-forecast-steps`, `plan` | [step.loadareas.output.json](../contracts/step.loadareas.output.json) |
| `CloseLastNight` | Lambda `frost-forecast-steps`, `closeNight` | `{"closedDate", "reports": {"yes", "no", "unsure"}, "areaAdjust": "off"}` |
| `EachArea` → `ScoreArea` | Lambda `frost-forecast-steps`, `scoreCell` | [step.scorearea.output.json](../contracts/step.scorearea.output.json), carrying a Risk ([risk.response.json](../contracts/risk.response.json)) |
| `EachArea` → `PickAction` | Lambda `frost-advisory-steps`, `pickAction` | [step.pickaction.output.json](../contracts/step.pickaction.output.json) |
| `EachArea` → `VoiceNote` | Lambda `frost-advisory-steps`, `voiceNote`; skipped when `messagesToSpeak` is empty | [step.voicenote.output.json](../contracts/step.voicenote.output.json) |
| `MarkRunDone` | direct `dynamodb:updateItem` on `frost-runs` | run status `DONE` ([run.response.json](../contracts/run.response.json)) |
| `Notify` (SHOULD 1) | Lambda `frost-push` | ignored |

## Package interfaces

Signatures are in `BUILD_PLAN.md` section 3.5. Their return values are these samples:

| Package | Returns |
| --- | --- |
| `farmers.api` | Farmer ([farmers.create.response.json](../contracts/farmers.create.response.json)); [farmers.by-cell.response.json](../contracts/farmers.by-cell.response.json); [cells.response.json](../contracts/cells.response.json) |
| `forecast.api` | Risk ([risk.response.json](../contracts/risk.response.json)); stored report ([frost-report.request.json](../contracts/frost-report.request.json)); [reports.by-date.response.json](../contracts/reports.by-date.response.json); [season.response.json](../contracts/season.response.json); `accuracy.json` unchanged |
| `advisory.api` | Alert ([alerts.response.json](../contracts/alerts.response.json)) |

Demo settings chosen at the Fri 10:00 evidence gate live in [demo.json](../contracts/demo.json).

## Shared values

- `cellId` ("area" on screen): latitude and longitude floored to the 0.25° grid, `"31.00_75.50"`. Only `emos.cell_id` computes it.
- `date`: the evening the night starts, `YYYY-MM-DD`, India time.
- `band`: `green`, `amber`, `red`, only from `emos.band_for` (lines at 20% and 50% unless the model card records a change made by Fri 10:00).
- `chancePct`: `round(frostProb * 100)`; the one number on the card, in the text and in the voice note.
- `crop`: `potato`, `mustard`. `stage`: `early`, `mid`, `late` (from the sowing date).
- `language`: `hi`, `en` (the voice is always Hindi).
- `frostSeen`: `yes`, `no`, `unsure` (`unsure` is stored and never used for adjustment).
- `lowLying`: `true` if the farmer switched on "my field is low-lying"; the frost line is then 5 °C instead of 4 °C (a stated assumption, not a fitted value).
- `actionCode`: `WATER_TONIGHT`, `COVER_AND_CHECK`, `SKIP_RAIN`, `NO_ACTION`.
- `mode`: `live`, `replay`. `runId`: `r_<yyyymmdd>_<hhmmss>_<4 hex>`.
- `outcome`: `hit`, `miss`, `falseAlarm`, `quiet` (amber or red counts as an alert; a frost-risk morning is station air at 2 m at 4 °C or below).
- `areaCorrectionC`: added to the forecast minimum for an area; negative means colder than the model; `0.0` while the area adjustment is switched off.
- `wording`: `template` or `bedrock`. `numbersChecked`: the code check passed on the text.
- Errors: `{"error": {"code": "BAD_REQUEST", "message": "..."}}` with a matching HTTP status. Codes: `BAD_REQUEST`, `NOT_FOUND`, `RATE_LIMITED` (with `retryAfterSec`), `INTERNAL`.

## What changed from the first version

- Removed: every service-to-service HTTP route (`/v1/farmers?cell=`, `/v1/cells`, `/v1/risk`, `/v1/risk-ready`, `/v1/alerts`, `/v1/advice`, `/v1/reports` on Forecast, `/v1/push/alerts-ready`); they are Python calls or pipeline steps now. `/v1/damage` and `/v1/extension-map` are cut (`/v1/map` is SHOULD 3). `risk-ready.request.json` is deleted.
- Added: static `/data` and `/audio` files; `/v1/live`, `/v1/runs`; `truth` on the card; `chancePct`, `why`, `wording`, `numbersChecked`, `next3Nights` on the Alert; low-lying and model-only chances on the Risk.
- `farmers.create.request.json` no longer carries `pushSubscription`; the create response is the full Farmer.
- `frost-report.request.json` is the stored item (the fields a teammate added, `frostSeen` and `simulated`, are kept); the browser sends only `farmerId`, `date` and `frostSeen`.
- `reports.by-date.response.json` keeps its per-area counts and gains `totals`, area positions and `points`.
- `ask.response.json`: `guardrail` replaced by `numbersChecked` and `engine` (Guardrails are cut).

## Round 3 (Fri 18 Dec, `docs/strategy/BUILDER_DELTAS.md` section 0)

| # | Shape | Change |
| --- | --- | --- |
| C1 | [demo.json](../contracts/demo.json) | Hero night `2026-01-10`, strip Amritsar `2025-26`, replay dates 9–11 Jan 2026 (16 Jan 2023 stays replayable), `retroSince: "2026-12-01"`, `scoreTowns` = the 20 station towns |
| C2 | [frost-report.request.json](../contracts/frost-report.request.json) | `source`: `volunteer`, `relayed`, `visitor` (never called a farmer), `demo` (`simulated: true`). Station readings are not reports |
| C3 | [risk.response.json](../contracts/risk.response.json), card `truth` | `observedTminC`, `observedSource` (`synop`, `metar`, `typed`, `archive`), `observedStation` (WMO id), `observedAt`, `metarMinC` (cross-check only) |
| C4 | `POST /v1/frost-report` | Optional `volunteerCode` in the request; [frost-report.response.json](../contracts/frost-report.response.json) gains `source` |
| C5 | [live.response.json](../contracts/live.response.json) | Rows gain `station`, `observedSource`, `observedAt`, `outcome` (or `null` / `unscored`), `frostProbModel`, `areaCorrectionC`, `reportsBySource`; rows cover all 20 station towns plus volunteer areas; top-level `totals`; `recentReports[].source` |
| C6–C9 | static files | `season_index.json`, `wall.json`, all 80 strips, `december.json` (table above) |
| C10 | [tonight.response.json](../contracts/tonight.response.json) | `status` gains `failed` (tonight's run failed or had not started by 17:30 IST); `why` gains `correctionFrom` (`station`, `reports` or `null`) and `truthNightsUsed` |
| C11 | [config.response.json](../contracts/config.response.json) | `features` gains `wall`, `learn`, `hindiFirst`, `assistant`, `ruleComparison`; new `assistantUrl`, `amberLine`, `redLine`, `truthSourceLabel`, `retroSince` |
| C12 | [alerts.response.json](../contracts/alerts.response.json) | Alert `text` gains `share` (message plus the app link from `APP_URL`) and top-level `shareAudioName` (`frost-alert-TEST-<date>-<town>.mp3`) on live alerts; both `null` on replayed or archived alerts. The Alert also carries `audioKey` (the S3 key of its clip) after the contract fields |
| C13 | [live.response.json](../contracts/live.response.json), `GET /v1/tonight` | Each live night gains `issuedAt` (when its run finished; `null` until DONE) and `trigger` (`schedule`, `manual`, ...). Today's night is listed as soon as its run exists, at any hour, and `?date=<today>` is accepted once a live run for today exists. Reports from `f_e2e_` farmers (scripts/e2e.py) are never in `totals`, rows, `recentReports` or the by-date map |

## Abuse limits (Fri 18 Dec, security review)

The API is public and unauthenticated, and the account allows 10 Lambda executions at once, so these caps protect the 16:30 run and the public record. Shapes are unchanged: a cap answers `429 RATE_LIMITED` with `retryAfterSec` and a `Retry-After` header, or `400 BAD_REQUEST`, both in the usual error body. "Per address" means the caller's IP as API Gateway sees it (`requestContext.http.sourceIp`); limit items live in `frost-runs` under `LIMIT#...` and expire after a day.

| Limit | Value | When hit | Enforced in |
| --- | --- | --- | --- |
| Sign-ups | 20 an hour per address; 1,000 a day for everyone | 429 | `web/api/frostapi/routes_farmer.py` (`SIGNUPS_PER_ADDRESS`, `SIGNUPS_PER_DAY`) |
| Sign-up text | `name` and `village`: no control characters, text-direction overrides or lone surrogates (Hindi joiners allowed); `lat`/`lon` must be ordinary numbers | 400 | `services/farmers/farmers/validate.py` (`_HIDDEN`, `_finite`) |
| Replays ("Run this evening") | one at a time whatever the night; none from 16:15 to 17:00 IST or while a live run is in progress (at most 30 minutes); one start a minute for everyone; 6 an hour per address; 150 a day for everyone; never a night on or after `liveSince` | 429 (400 for a live-period night) | `web/api/frostapi/routes_runs.py` (`_require_pipeline_free`, `REPLAYS_PER_ADDRESS`, `REPLAYS_PER_DAY`, `_require_replayable`) |
| Volunteer-code checks | 20 an hour per address; past that a code is not looked at and the answer counts as `visitor` (no error) | `source: "visitor"` | `web/api/frostapi/routes_reports.py` (`CODE_TRIES_PER_HOUR`) |
| Morning answers | a live night takes answers for two mornings (`date` from today minus 2) and never before `liveSince`; archived nights as before | 400 | `web/api/frostapi/routes_reports.py` (`LIVE_ANSWER_NIGHTS`) |
| Areas in a run | at most 150 (every station area, then the areas with most farmers) and 5 place names per area | trimmed, logged `areas_capped` | `services/forecast/forecast/steps.py` (`MAX_AREAS`, `MAX_TOWNS_PER_AREA`) |
| Place names in public | only curated names from the model files (`sources.area_names`, station towns first); an area without one is "Area near <closest named place>" (`sources.area_label`). Villages typed at sign-up appear only on that farmer's own card | — | `services/forecast/forecast/sources.py`, used by `live.py`, `reports.py`, `season.py`, `steps.py` |
| Throttled pipeline steps | `Lambda.TooManyRequestsException` retried up to 10 times, 2 s doubling to at most 60 s, full jitter; other errors unchanged | the area fails only after that | `statemachine/nightly.asl.json` |
| API | 5 requests a second, bursts of 5, for everyone together | 429 from API Gateway | `template.yaml` (`HttpApi`) |
| Farmer IDs | always made by the server (`f_` and 12 random letters and digits); a `farmerId` in the sign-up body is ignored. `"e2e": true` (only a JSON `true`) asks for an `f_e2e_` ID, made the same way, for scripts/e2e.py: such a farmer's reports are never counted and are swept. No caller can choose, predict or squat an ID (20 Dec) | ignored | `web/api/frostapi/routes_farmer.py`, `shared/frostkit/ids.py` |
