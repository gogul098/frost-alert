# Claims register

Every number said in the video, the writeup or the app must appear here with the command that
prints it and the file it comes from. If it isn't in this file, don't say it.

## Model

Every model number is out of sample: the town, the winter, or both were left out of the fit that
made the call. To print one, run from `services/forecast/training`:
`.venv/bin/python report.py | grep '^<label> '`. The script reads only committed JSON under
`services/forecast/model/` and needs no network.

- **Cold night:** the station's official overnight minimum (the 08:30 IST SYNOP report, tenths of
  a degree, fetched from OGIMET) was **4.0 °C or below**. This is air about 1.5–2 m above
  ground, not frost on the crop.
- **Amber line:** 15%. It was chosen by the written cost/loss rule; red is 50%.
- **Today's forecasts:** nights from 20 Jan 2024 on, when the forecast archive matches the
  forecast source we use live.

| # | Sentence as it may be said | Number | Label (`report.py \| grep '^<label>'`) | Source file |
|---|---|---|---|---|
| M1 | "We checked it on 20 weather stations across North India over four winters: 6,780 evenings, 248 of them at 4 degrees or below, cold enough to risk frost." | 20 stations; 6,780 station-nights; 248 cold (3.7%): 122 / 27 / 37 / 62 by winter | `data.` | `model/accuracy.json` → `data` |
| M2 | "Every morning is checked against the official minimum the weather station reports at 8:30." | 6,694 of 6,780 nights use the SYNOP minimum; 86 fall back to Meteostat | `truth.sourceCounts` | `model/accuracy.json` → `truthCheck` |
| M3 | "We found that the free archive's 'minimum' often isn't the official one. On 115 nights the official reading was cold and the archive's wasn't, and 46 the other way. So we retrained on the official reading." | 6,554 pairs; archive − official: mean +0.33 °C, mean absolute 0.97 °C; 115 / 46 label disagreements | `truth.synop.` | `model/accuracy.json` → `truthCheck.synopComparison` |
| M4 | "Every evening, for 20 towns and four winters, each call was made by a model that had never seen that town or that winter. It caught 145 of 248 cold nights, with 480 alerts." | 145/248; 480 alerts; 335 false; the 5 °C rule caught 68 with 152 alerts | `strips.all.totals` | `model/season_index.json` → `totals` |
| M5 | "Here is every winter, the worst one included. In 2023-24 it caught 2 of 27." | 73/122, 2/27, 21/37, 49/62; worst winter 2023-24 | `strips.all.` | `model/season_index.json` → `byWinter` |
| M6 | "When it said red, the station went cold about half the time. Amber, about one night in four. Green, fewer than 2 in 100." | Unseen stations: red 44/81 (54%), amber 96/345 (28%), green 108/6,354 (1.7%). Today's forecasts: red 16/26, amber 53/180, green 50/4,214 | `loso.band.`, `current.loso.band.` | `model/accuracy.json` → `leaveOneStationOut.byBand`, `currentForecastSourceOnly` |
| M7 | "Around a quarter means about a quarter: said 25%, it happened 29% of the time in new towns and 20% in a new winter. Above 50% it runs high." | rel.loso 24.7% → 28.6% (119 nights); rel.lowo 24.5% → 20.3% (133); **50–60%: said 54%, happened 28% (new towns) / 32% (new winter)** | `rel.loso.`, `rel.lowo.` | `model/accuracy.json` → `reliabilityLeaveOneStationOut`, `reliabilityLeaveOneWinterOut` |
| M8 | "Its chance is a better guide than the long-run average. The usual 'below 5 degrees' rule is worse than the average." | Brier skill +0.22 (new towns), +0.24 (new winters), +0.24 on today's forecasts; the rule −0.10 / −0.09 / −0.18 | `loso.brierSkill`, `lowo.brierSkill`, `current.loso.brierSkill`, `*.ruleBrierSkill` | `model/accuracy.json` |
| M9 | "Given as many alerts as the 5-degree rule, it catches about the same nights. What it adds is a chance, and every chance is checked against the morning reading." | Today's forecasts, at 117 alerts: model 47 vs rule 49 (new towns), 55 vs 49 (new winters), 51 vs 49 (new town and winter) | `bandline.leaveOneStationOut.currentSourceOnly.equalAlerts`, `bandline.leaveOneWinterOut.currentSourceOnly.equalAlerts`, `bandline.leaveOneStationAndWinterOut.currentSourceOnly.equalAlerts` | `model/accuracy.json` → `bandLineEvidence` |
| M10 | "About two to three false alarms per town per winter on today's forecasts. Each one means covering and checking, no water." | Amber line 15%: 2.28 (new towns), 2.63 (new winters), 2.65 (new town and winter); all four winters 4.19 | `bandline.*.currentSourceOnly.amber15`, `bandline.leaveOneStationAndWinterOut.allNights.amber15` | `model/accuracy.json` → `bandLineEvidence` |
| M11 | "Evening of 10 January 2026, Amritsar: 87%, red. The next morning the station read 3.2 degrees." | 87.4% red; forecast minimum 2.9 °C; official minimum 3.2 °C; today's forecast source; town and winter unseen | `hero.amritsar.2026-01-10` | `model/season/amritsar.json` → `2025-26` row `2026-01-10` |
| M12 | (Alternate hero) "Evening of 9 January 2026, Amritsar: 73%, red. Next morning, 1.3 degrees." | 73.1% red; official minimum 1.3 °C | `hero.amritsar.2026-01-09` | same file, row `2026-01-09` |
| M13 | "Amritsar, the town it never saw: 10 of 11 cold nights last winter, 9 of 9 the winter before with 30 alerts, and 0 of 4 in 2023-24." | 2025-26: 10/11, 22 alerts; 2024-25: 9/9, 30 alerts (21 false); 2023-24: 0/4, 5 alerts | `strip.amritsar.` | `model/season/amritsar.json`; `model/season_index.json` |
| M14 | "We also checked this December, which the model has never seen: 320 town-evenings and 3 cold mornings. It caught 1. On those mornings the forecast ran about 4 degrees too warm." | 320 scored; 3 cold; base caught 1 (5 alerts, 4 false); forecast minus official minimum on cold mornings +4.07 °C | `retro.2026-12.scored`, `retro.2026-12.base`, `retro.2026-12.forecastMinusObservedColdC` | `model/retro/2026-12.json` |
| M15 | "Correcting each town with its own morning readings helped across four past winters. This December it didn't (0 of 3), so it is switched off for live nights." | Four-winter backtest on today's forecasts: Brier skill +0.24 → +0.37 (weight 0.1). December: corrected caught 0/3; rule C | `loop.current.base`, `loop.current.temperatureReports`, `retro.2026-12.corrected`, `retro.2026-12.rule` | `model/accuracy.json` → `loopBacktest`; `model/retro/2026-12.json` |
| M16 | "When we switched to the official morning reading, our score fell from 0.33 to 0.22 on new towns, and 0.31 to 0.24 in a new winter. We kept the official reading." | Brier skill: Meteostat-truth fit +0.33 (new towns) / +0.31 (new winters), 175 cold nights; official-truth fit +0.22 / +0.24, 248 cold nights. Each fit is scored against its own truth, so the two are **not strictly comparable** (say "score", never "accuracy dropped by a third") | `truthcmp.meteostat.loso.brierSkill`, `truthcmp.synop.loso.brierSkill`, `truthcmp.meteostat.lowo.brierSkill`, `truthcmp.synop.lowo.brierSkill` | `model/accuracy_meteostat_truth.json`, `model/accuracy_synop_truth.json` |

### Context numbers (show on the score page; say only with the note)

| # | Number | Label | Note that must go with it |
|---|---|---|---|
| X1 | Held-out winters: 2022-23 caught 75/122 (245 alerts); 2023-24 1/27; 2024-25 26/37; 2025-26 50/62 | `lowoTable.` | Leave-one-winter-out on all 20 towns. 2023-24 is the failure, and the archive is missing its main cold spell (29 Dec 2023 – 19 Jan 2024). |
| X2 | Temperature error on today's forecasts: raw 1.35 °C, model 1.27 °C; all winters 2.06 → 1.37 °C | `current.loso.mae`, `loso.mae` | Most of the all-winters gain is from correcting older GFS-era forecasts that ran warm. Never present it as "a better temperature forecast". |
| X3 | Amber-line table, 10 / 15 / 20% vs the rule | `bandline.` | Red is fixed at 50%. The rule: amber when the chance is at least cost ÷ loss (cover-and-check costed at a tenth of the loss), provided false alarms stay at or under 4 per town per winter. 10% failed that test (3.98 / 4.12); 15% passed. |
| X5 | Winter 2023-24: the wall says 2 of 27, the held-out-winter table says 1 of 27 | `strips.all.2023-24` (wall); `lowoTable.2023-24` (table) | Two different tests. The wall's strips hold out the town **and** the winter (each strip has its own fit). The table holds out only the winter (one fit for all 20 towns). They give different calls on a few nights. Quote each with its own test, and never mix them. |
| X4 | December: 5 mornings within ±0.5 °C of the line (2 cold) | `retro.2026-12.nearLine` | Three cold mornings are too few to judge the model either way. |

### Ground check (second check against the ground; see `services/forecast/GROUND_CHECK.md`)

Numbers come from `services/forecast/training/groundcheck/ground_check_summary.json` and `imd_check.json`.
Print them with: `python3 -c "import json;t=json.load(open('services/forecast/training/groundcheck/ground_check_summary.json'));print(t['T3_clearView'],t['T1_byBand'],t['T2_byAirMin'],t['T5_gap'])"`

| # | Sentence as it may be said | Number | Source |
|---|---|---|---|
| G1 | "Free satellite night temperatures of the ground cover all 20 stations, but the passes are around 10 pm and 2 to 3 am, and they see the ground clearly on only about one night in four." | Clear view on 1,752 of 6,780 station-nights; 47 of 248 cold nights | `T3_clearView` |
| G2 | "On the 1,752 nights the satellite saw clearly, the ground was never at or below 0 °C at those hours, on red nights or any other. So this check can neither confirm nor rule out frost." | Ground at or below 0 °C: red 0 of 31, amber 0 of 102, green 0 of 1,619; lowest good reading 1.6 °C; satellite read 1.55 °C warmer than the station's dawn air minimum at the median (2.11 °C on cold nights) | `T1_byBand`, `T2_byAirMin`, `T5_gap` |
| G3 | "IMD reported observed ground frost on 52 mornings for regions that contain our stations, almost all in Uttarakhand's hills. On the four that named plains regions, none of our stations there was at 4 °C or below." | 52 mornings: 48 name only Uttarakhand, 4 name plains subdivisions, none in 2022-23; station minima on those four mornings 4.7 to 7.4 °C; our calls 2 amber, 6 green | `imd_check.json` |

Do not say: that the satellite observed, confirmed or ruled out frost; that any of this validates the 4 °C
line; and never quote the looser-quality ordering (red 5 of 76, amber 9 of 256, green 15 of 4,716) as a
result: 26 of its 29 hits are at one station.

### Published work (other people's results; say them only as theirs)

Read on 18 Dec 2026; the reading notes are `services/forecast/FROST_LITERATURE.md` and `services/forecast/RESEARCH.md`.
Shown on the app's How it works page ("What published work says") and in the README.

| # | Sentence as it may be said | Where it was read | Source |
|---|---|---|---|
| L1 | "The method is a standard one: forecasters call it EMOS." | `RESEARCH.md`, related work 1 (method read from the abstract record) | Gneiting, Raftery, Westveld, Goldman (2005), *Monthly Weather Review* 133, 1098-1118 |
| L2 | "In South Korea, an evening forecast scored against frost seen at staffed stations caught 84% of frost mornings, and 63% of its alerts were false." | `FROST_LITERATURE.md`, paper 1 (full text), held-out season March-April 2020 | Noh and others (2021), *Atmosphere* 12(7), 846 |
| L3 | "Australia's weather bureau reads 2.2 °C at the station's height as ground close to 0 °C." | `FROST_LITERATURE.md`, definition sources | Bureau of Meteorology, "About frost" |
| L4 | "At Hisar, the agricultural university's observatory recorded frost at grass level on about 27 days a winter between 1982 and 2002." | `FROST_LITERATURE.md`, paper 14 (full text, a scan): mean 26.9 days, winters 1982-83 to 2001-02 | Satyawan, Ram Niwas, Khichar (2008), *Annals of Arid Zone* 47(2), 117-120 |
| L5 | "Punjab Agricultural University advises light irrigation to protect crops from frost, and the weather office advises covering young plants." | `services/advisory/advisory/advice_table.csv`, columns `source_name` and `source_quote` | PAU advisory reported by The Tribune (15 Dec 2024); IMD press release, 5 Jan 2026 |

Do not say: that any of these validates the 4 °C line or confirms our calls; that our results match or beat a
paper's (the places, the labels and how often frost happens all differ).

### Never say

- That it **beats the 5 °C rule at catching cold nights**. At equal alerts it catches about the same (M9).
- That it gives **a better temperature forecast**, or any accuracy in °C as a selling point (X2).
- **"Ground frost"** or "frost measured". We predict station air at 4 °C or below; frost on leaves
  is likely on such nights but is not measured. Don't say IMD declared a cold wave.
- **"Your field"**, per-field, village-level or low-lying accuracy. The forecast grid is about 25 km.
- That it **self-corrects or learns live**. The correction is off (rule C, M15).
- Any **old number**: 89% / 2.0 °C for 10 Jan 2026; 13 of 13 for Amritsar; 175 cold nights; 6,640
  evenings; +0.33 skill; anything from 16 Jan 2023 as the hero.
- Any **Meteostat-only station value at or below 0 °C**. SYNOP values are official and may be
  quoted. Example: Churu read 0.0 in Meteostat where SYNOP says −2.5 (`truth.row.`).

## App, pipeline and platform

Commands run from the repo root after `source scripts/env.sh` (AWS rows) or with `.venv/bin/python` (file rows).
"Measured" values were read on the date shown; re-run the command before recording and update the row.

| # | Claim as said or shown | Number | Command | Source |
|---|---|---|---|---|
| P1 | "Fully serverless on AWS, one SAM stack." | 1 stack, 37 resources (measured Sat 19 Dec 23:57 IST in the second project, after the field-frost Lambda, its schedule, alarm, role and log group were added; it was 32 on Fri 18 Dec 02:20 IST) | `aws cloudformation describe-stack-resources --stack-name frost-alert --query 'length(StackResources)'` | `template.yaml` |
| P2 | "Step Functions scores each area, at most three at once." | Map `MaxConcurrency` 3 | `python -c "import json; d=json.load(open('statemachine/nightly.asl.json')); print([s['MaxConcurrency'] for s in d['States'].values() if s['Type']=='Map'])"` | `statemachine/nightly.asl.json` |
| P3 | "The whole account allows ten Lambda executions at once; a run never holds more than three." | limit 10, none reserved (re-read Fri 18 Dec 02:55 IST); the 63-area live run of 18 Dec peaked at 3 (CloudWatch, 1-minute maximum, 02:07–02:08 IST); each of three e2e replays 02:48–02:52 IST peaked at 3 | `aws lambda get-account-settings --query AccountLimit.ConcurrentExecutions`; `scripts/e2e.sh aws` (check 11 prints the peak) | account settings; CloudWatch `ConcurrentExecutions` |
| P4 | "Run this evening" on the hero night: "N areas scored in M seconds." | 19 areas in 4 s (three e2e runs in a row from a reset, Fri 18 Dec 02:48–02:52 IST; 4–11 s earlier the same night); re-measure on the recording day | `scripts/e2e.sh aws --upto 4` (check 4 prints areas and seconds) | `frost-runs` item of that run |
| P5 | "It has run every evening at 4:30 since Friday; every morning it checks itself." | none yet: the four schedules were switched on Fri 18 Dec 02:26 IST (`scripts/schedules.sh status` shows ENABLED); first scheduled run Fri 18 Dec 16:30 IST, first morning check Sat 19 Dec 09:30 IST; fill daily after that, and do not say "every evening since Friday" before at least two scheduled runs have succeeded | `scripts/schedules.sh status`; `aws stepfunctions list-executions --state-machine-arn "$STATE_MACHINE_ARN" --query "executions[?status=='SUCCEEDED'].[name,startDate]" --output text` (scheduled runs have generated names) | Step Functions history; Scheduler `frost-nightly-1630-ist`, `frost-truth-0930-ist`, `frost-truth-1100-ist` |
| P6 | "The public API is throttled: 5 requests a second, bursts of 5." | 5 / 5 (burst lowered from 10 on Fri 18 Dec: 30 simultaneous requests had pushed Lambda past the account's 10 and returned 503s). API Gateway throttling is approximate. e2e check 11 sends 30 requests at 15 a second: 20–22 through, 8–10 × 429, no 5xx (three runs, 02:48–02:52 IST). 30 in the same instant on cold functions got 1–2 × 503 (02:42, 02:47 IST; see Do not say) | `grep -A2 DefaultRouteSettings template.yaml`; `scripts/e2e.sh aws` (check 11 prints the burst) | `template.yaml` (`HttpApi`) |
| P7 | The hero strip's length ("ninety evenings") | Amritsar 2025-26 has 90 evenings (1 Dec to 28 Feb); every 2023-24 strip has 69 (forecast archive gap) | `python -c "import json; d=json.load(open('services/forecast/model/season_index.json')); print([(t['town'], w['winter'], w['nights']) for t in d['towns'] for w in t['winters'] if t['town']=='Amritsar'])"` | `model/season_index.json` → `towns[].winters[].nights` |
| P8 | "Hindi voice notes cached in S3" (count, if said) | 124 clips (measured Fri 18 Dec 02:20 IST; grows as nights are scored) | `aws s3 ls "s3://$BUCKET/audio/" --recursive \| wc -l` | data bucket `audio/` |
| P9 | Demo farmers ("N demo farmers", if said; always labelled demo) | 252 farmers in 64 towns (63 areas: the two New Delhi stations share one) with `--per-cell 4` | `scripts/seed.sh` (prints `demo_farmers_seeded`) | `frost-farmers` |
| P10 | "N automated tests" (README, video end card) | 922 Python (Fri 18 Dec 02:59 IST) + 55 web (web builder's count, Fri 18 Dec 02:38 IST); re-count at freeze | `.venv/bin/pytest -q \| tail -1`; `(cd web/app && npm test)` | CI run on `main` |
| P11 | "Twenty seconds to set up" | only if timed on the recorded take | stopwatch on the raw clip | the clip |
| P12 | The wall: "every evening of 20 stations over four winters, each call checked" | 80 town-winters, 6,780 evenings, 248 cold nights: 145 caught at amber or red (15% line), 103 missed on green, 335 false alarms in 480 alerts (re-read Fri 18 Dec 02:10 IST; the export refuses a wall that disagrees) | `python -c "import json; print(json.load(open('services/forecast/model/season_index.json'))['totals'])"` | `model/season_index.json` → `totals`; `/data/wall.json` |
| P13 | "Every evening it scores every station area" (first live night) | 18 Dec manual live run (started 02:07:38, done 02:08:19 IST): 63 areas, 0 failed; 59 green, 4 amber, highest 26%. `/v1/live` lists the night as soon as its run exists, with `issuedAt` 02:08:19 and `trigger` `manual` (so never call it the scheduled 4:30 run) | `aws stepfunctions describe-execution --execution-arn <arn> --query output` (fields `cellsTotal`, `cellsFailed`); `GET /v1/live` (`liveNights[].issuedAt`, `trigger`) | `frost-runs`, `frost-risk` (date 2026-12-18) |
| P14 | "Every morning it checks itself against the station's own 08:30 report" | From Lambda, one `fetchTruth` read 20 stations (19 areas) from OGIMET in 55 s, none missing; all 19 equal the training data's SYNOP minimum for 16 Dec (test items removed afterwards) | `aws lambda invoke --function-name frost-forecast-steps --payload '{"op":"fetchTruth"}' ...` (prints `written`, `missing`, `remaining`) | `frost-risk` `observed*` fields |
| P15 | "Our own tests never show up on the record page." (Do not say every answer is a real farmer's: anyone on the public link can answer, and those answers are labelled visitor) | e2e signs up an `f_e2e_` farmer; its reports are left out of `totals`, area rows, `recentReports` and the by-date map, and on AWS the check deletes its farmer, reports and alerts when it ends, pass or fail; `scripts/demo_reset.sh` sweeps any left by a killed run. Swept Fri 18 Dec 02:40 IST (4 old test farmers, 3 reports, 8 alerts); `/v1/live` then showed 0 answers and no recent reports | `scripts/demo_reset.sh --dry-run` (prints `e2e check data found: 0 farmers ...`); `curl -s "$API_URL/v1/live" \| python -c "import json,sys; d=json.load(sys.stdin); print(d['totals'], len(d['recentReports']))"` | `frost-farmers`, `frost-reports`; `forecast/store.py` (`_public`) |
| P16 | "A stranger on the public link cannot change a call, a station reading or a closed night; anything they add is labelled visitor." | From the API nobody can start a live run or replay a live night, write a station reading, set `source` to `volunteer` without a code (code checks: 20 an hour per address) or `relayed` at all, or answer a live night after two mornings. Place names shown are only the repo's curated ones. Sign-ups 20/hour per address and 1,000/day; replays one at a time, 6/hour per address, 150/day (docs/CONTRACTS.md "Abuse limits"). Tests added Fri 18 Dec 08:20–09:51 IST | `.venv/bin/pytest -q web/api/tests/test_abuse.py services/forecast/tests/test_public_names.py` | `web/api/frostapi/routes_*.py`, `forecast/sources.py` |
| P17 | "For 17 to 19 Dec, AWS billed the project the app runs in $0.47 before credits; $0.28 of that is for services this app uses (Amazon Polly $0.27, DynamoDB $0.01)." Do not say "it costs $X a day to run": the stack moved into this project on the evening of 18 Dec, the period is three days, and Polly's share is mostly the voice clips made once | Read Sun 20 Dec 15:44 IST: `cost.period 2026-12-17 to 2026-12-20 (end day not included), 3 days`; `cost.total 0.47`; `cost.perDay 0.16`; by service: Amazon Polly 0.27, Amazon Elastic Compute Cloud - Compute 0.14, Amazon Virtual Private Cloud 0.03, EC2 - Other 0.02, Amazon DynamoDB 0.01. EC2 and VPC (0.19) are not in the `frost-alert` stack | `scripts/cost.sh` → `cost.total`, `cost.perDay`, `cost.service` | AWS Cost Explorer, unblended cost before credits |

**Moved AWS project, Fri 18 Dec 17:10–17:30 IST.** The stack now runs in a second team project (same template, same Region). Measured rows above marked 02:20 or earlier were read in the first project; re-measure P1, P3, P4, P8 and P14 in the new one before recording. For the night of 18 Dec: the first project's scheduled run succeeded at 16:30:21 IST (its schedules are now off); the call on the live record was made by hand at 17:25 IST in the new project (63 areas, none failed, `trigger: manual`). The first scheduled run in the new project is Sat 19 Dec 16:30 IST, so "it has run on schedule since Friday" may be said only with this note, or from Saturday.

### Do not say (platform)

- That fake answers are impossible or that every visitor answer is a real farmer's: anyone can sign up and answer as a `visitor` (capped, labelled, never counted as volunteer or relayed). Say "labelled visitor" and quote volunteer and relayed counts for people.
- That the app cannot be slowed by one person: the API throttle (5 a second) is shared by everyone.

- Any run time, area count or concurrency peak that e2e did not print on the deployed stack.
- That the API never errors under load: 30 requests in the same instant on cold functions got 1 to 2 × 503 (Fri 18 Dec 02:42 and 02:47 IST); API Gateway's throttle is approximate and the account allows 10 Lambda executions. Say "throttled at 5 a second, the app retries quietly".
- "Real-time" or "every hour": one scheduled run at 16:30 IST and one morning close at 07:30 IST.
- That Bedrock, Amazon Location or Web Push are used, unless switched on and on screen by Sat 22:00.

## The demo video

The video (https://www.youtube.com/watch?v=Z2is14Vl9NU, [docs/VIDEO.md](VIDEO.md)) says these figures aloud or on
screen. The model's figures in it use the rows above (M11 for Amritsar on 10 Jan 2026).

| Row | Sentence as said | Value | Source |
| --- | --- | --- | --- |
| V1 | "In January 2023, frost hit Punjab's potato belt from the 16th." | ground frost between 16 and 21 Jan 2023 | Down To Earth, [Ground frost causes damage to potato, vegetable crops in North India](https://www.downtoearth.org.in/agriculture/ground-frost-causes-damage-to-potato-vegetable-crops-in-north-india-87298) |
| V2 | "The university's caution came on the 19th." | Punjab Agricultural University cautioned farmers on Thu 19 Jan 2023 | PTI via LatestLY, [PAU cautions farmers about ground frost conditions](https://www.latestly.com/agency-news/latest-news-punjab-pau-cautions-farmers-about-ground-frost-conditions-4734206.html) |
| V3 | "Farmers reported losing up to 80% of late-sown crops." | damage as high as 80% in late varieties sown in late November or early December | Down To Earth (V1) |
| V4 | "At 4:30 in the afternoon, his phone shows tonight's chance of frost." | the 16:30 IST schedule `frost-nightly-1630-ist` | [template.yaml](../template.yaml) |
