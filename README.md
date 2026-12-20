# Frost Alert

[![ci](https://github.com/gogul098/frost-alert/actions/workflows/ci.yml/badge.svg)](https://github.com/gogul098/frost-alert/actions/workflows/ci.yml)

**One call at dusk. Scored every morning.**

At dusk, a potato or mustard farmer in Punjab, Haryana or north Rajasthan gets tonight's frost risk as a chance, and one action, in a short Hindi voice note (Amazon Polly). The next morning, code fetches the weather station's official 08:30 minimum and writes it beside the call, in public. The wall shows every call the model would have made on 6,780 evenings at 20 weather stations over four winters, misses included. <!-- M1 -->

**Demo video:** [watch on YouTube](https://www.youtube.com/watch?v=Z2is14Vl9NU) · **Live app, no login:** https://main.dub4s7atuds5q.amplifyapp.com · **The wall:** [every call it would have made](https://main.dub4s7atuds5q.amplifyapp.com/#/wall)

The video follows a made-up farmer through one evening, taps through the real app (a labelled replay), then walks through the AWS flowchart one step at a time. The chapters are in the [writeup](docs/WRITEUP.md#the-demo-video).

[![The wall: 6,780 evenings at 20 stations over four winters. Each mark is one evening's call: solid when a cold night was caught, a dark tick when it was missed, hollow for a false alarm.](docs/img/wall.png)](https://main.dub4s7atuds5q.amplifyapp.com/#/wall)

### Try it in 60 seconds

1. **One night, call and check.** [Amritsar, evening of 10 Jan 2026](https://main.dub4s7atuds5q.amplifyapp.com/#/night/2026-01-10?town=amritsar&winter=2025-26&crop=potato&view=morning): the call was 87%, red; the station read 3.2 °C the next morning. <!-- M11 --> Scroll down for the Hindi card and its voice note. "Run this evening" runs the real AWS pipeline again for that date.
2. **Every call.** [The wall](https://main.dub4s7atuds5q.amplifyapp.com/#/wall): all 80 town-winters, one mark per evening. <!-- P12 --> Press "Show the worst winter".
3. **The score.** [Past days](https://main.dub4s7atuds5q.amplifyapp.com/#/score): the same record on a phone, what each colour meant, this December, and the live nights.
4. **How it works.** [How it works](https://main.dub4s7atuds5q.amplifyapp.com/#/about), with the AWS pipeline and the limits, and a [wide architecture view](https://main.dub4s7atuds5q.amplifyapp.com/#/diagram).
5. **Tonight.** [Tonight](https://main.dub4s7atuds5q.amplifyapp.com/#/tonight): a demo farmer's card from the latest evening run. No sign-up needed.

## Three things you can check

- **Every call, not the best one.** Each of the 6,780 evenings was called by a model that had never seen that town or that winter. <!-- M1, M4 --> Worst winter first: in 2023-24 it caught 2 of 27 cold nights. <!-- M5 --> Over all four winters it caught 145 of 248, with 480 alerts, 335 of them false. <!-- M4 -->
- **A chance you can check.** When it said red, the station went cold about half the time (44 of 81). Amber: about one night in four (96 of 345). Green: fewer than 2 in 100 (108 of 6,354). <!-- M6 --> Given as many alerts as the usual rule (alert when the forecast minimum is 5 °C or lower), it catches about the same nights. What it adds is the chance, and every chance is checked against the morning reading. <!-- M9 -->
- **Still checking itself.** Live calls began on 18 Dec 2026. Every morning a scheduled Lambda reads each station's official 08:30 report and writes it beside the call. The running record of live calls and their checks is public: the live nights on the [Past days page](https://main.dub4s7atuds5q.amplifyapp.com/#/score?tab=now) and the API's [`/v1/live`](https://kt1xfpxpd5.execute-api.ap-southeast-2.amazonaws.com/v1/live). Before that we scored this December after the fact, on evenings the model never saw: 320 town-evenings, 3 cold mornings, 1 caught. <!-- M14 --> The misses are on the score page.

A cold night means the station's official overnight minimum was 4.0 °C or below. Amber starts at a 15% chance, red at 50%. <!-- claims.md: Model definitions -->

<p>
  <img src="docs/img/hero-evening.png" width="270" alt="Evening card for Amritsar, 10 Jan 2026, in Hindi: 87% frost risk, red, and the action to move the next potato watering to this evening and keep it light, with the Hindi voice note below.">
  <img src="docs/img/hero-morning.png" width="270" alt="The next morning: the Amritsar weather station's official night minimum, 3.2 °C, from the 08:30 report, shown above the evening's call of 87%, red.">
</p>

## What we found against ourselves

**The archive's minimum was not the official reading.** We first trained on the daily minimum from a free station archive (Meteostat). When we checked it against each weather station's own 08:30 report (the SYNOP message, read via OGIMET), the two disagreed on which nights were cold: on 115 nights the official reading was cold and the archive's was not, and on 46 nights the other way. <!-- M3 --> The live service is scored against the official report, so we re-fitted the model on it. Our score fell from 0.33 to 0.22 on towns the model never saw, and from 0.31 to 0.24 in a winter it never saw. <!-- M16 --> (The score is a Brier skill score against the long-run average. Each fit is scored against its own truth, so the two pairs are not strictly comparable.) We kept the official reading.

**Our own feature failed its test, so it is off.** We built a step that corrects each town's forecast with that town's own morning readings. Across four past winters it helped. <!-- M15 --> We then tested it on this December, which the model had never seen, with the switch-off rule written down before the test. It caught 0 of the 3 cold mornings, where the model without it caught 1. <!-- M14, M15 --> So it is switched off for live nights, and the December result is on the score page.

## What published work says

Other people's results, each with the source we read. None of it proves our own calls; those are checked on the [Past days page](https://main.dub4s7atuds5q.amplifyapp.com/#/score). <!-- claims.md: Published work, L1 to L5 -->

- **The method is a standard one.** We correct a weather forecast with past station readings and give a chance, not a yes or no. Forecasters call this EMOS ([Gneiting and others, 2005](https://sites.stat.washington.edu/raftery/Research/PDF/gneiting2005.pdf)).
- **Frost forecasts with real frost records look like ours.** In South Korea, an evening forecast scored against frost seen at staffed stations caught 84% of frost mornings, and 63% of its alerts were false ([Noh and others, 2021](https://www.mdpi.com/2073-4433/12/7/846)).
- **A line above 0 °C at the station is normal.** Australia's weather bureau reads 2.2 °C at the station's height as ground close to 0 °C ([Bureau of Meteorology](https://www.bom.gov.au/climate/map/frost/what-is-frost.shtml)).
- **Frost is common in this region.** At Hisar, the agricultural university's observatory recorded frost at grass level on about 27 days a winter between 1982 and 2002 ([Satyawan, Ram Niwas and Khichar, 2008](https://epubs.icar.org.in/index.php/AAZ/article/download/64849/27197/163178)).

The full reading notes, with what each paper measured and which headline numbers shrink under a fair test, are in [FROST_LITERATURE.md](services/forecast/FROST_LITERATURE.md) and [RESEARCH.md](services/forecast/RESEARCH.md). We also checked our calls against the ground a second way, with satellite night temperatures and IMD's frost reports: [GROUND_CHECK.md](services/forecast/GROUND_CHECK.md). It could neither confirm nor rule out frost.

## How it works

![The deployed architecture: every evening EventBridge Scheduler starts Step Functions, which runs two Lambda functions, Amazon Polly, S3 and DynamoDB; the app is served by Amplify Hosting and API Gateway; every morning a scheduled Lambda writes the station's reading to DynamoDB.](docs/img/architecture.png)

```mermaid
flowchart LR
  subgraph EVENING["Every evening, 16:30 India time"]
    SCHED1["EventBridge Scheduler"]
    subgraph SFN["Step Functions: frost-nightly"]
      PLAN["plan"]
      CLOSE["closeNight"]
      subgraph MAP["Map over areas, at most 3 at a time"]
        SCORE["scoreCell"]
        PICK["pickAction"]
        VOICE["voiceNote, only for a new clip"]
      end
      DONE["mark the run done"]
    end
  end
  subgraph MORNING["Next morning, India time"]
    SCHED2["EventBridge Scheduler: 07:30, 09:30, 11:00"]
    TRUTH["Lambda: closeNight, fetchTruth"]
  end
  subgraph VISIT["When someone opens the app"]
    PHONE["Phone browser"]
    AMP["Amplify Hosting: app, wall data, voice clips"]
    APIGW["API Gateway HTTP API"]
    API["Lambda: frost-api"]
  end
  OM["Open-Meteo forecast"]
  OG["OGIMET: the station's 08:30 SYNOP report"]
  POLLY["Amazon Polly, Hindi"]
  S3[("S3: model files, voice clips")]
  DDB[("DynamoDB")]
  CW["CloudWatch alarm"]

  SCHED1 --> PLAN
  PLAN --> CLOSE
  CLOSE --> MAP
  SCORE --> PICK
  PICK --> VOICE
  MAP --> DONE
  OM --> SCORE
  SCORE --> DDB
  PICK --> DDB
  VOICE --> POLLY
  VOICE --> S3
  DONE --> DDB
  SFN -->|"failed run"| CW
  SCHED2 --> TRUTH
  OG --> TRUTH
  TRUTH --> DDB
  PHONE --> AMP
  PHONE --> APIGW
  APIGW --> API
  API --> DDB
  API -->|"Run this evening"| SFN
```

`plan`, `closeNight`, `scoreCell` and `fetchTruth` run in Lambda `frost-forecast-steps`; `pickAction` and `voiceNote` in `frost-advisory-steps`. One failed area never fails the run. A live run on 18 Dec scored 63 areas with none failed. <!-- P13 --> The morning step reads each station's 08:30 report from OGIMET; in a test from Lambda it read all 20 stations, and every minimum matched the official reading in our training data for that morning. <!-- P14 --> The AWS project allows ten Lambda executions at once: a run never holds more than three, and the public API is throttled to 5 requests a second (burst 5). <!-- P2, P3, P6 -->

| AWS service | Its job | Where |
| --- | --- | --- |
| CloudFormation (AWS SAM) | The whole app is one stack, `frost-alert`, of 37 resources <!-- P1 --> | [template.yaml](template.yaml) |
| EventBridge Scheduler | Four schedules on India time: the 16:30 run, 07:30 close of last night, 09:30 and 11:00 station reading | [template.yaml](template.yaml) |
| Step Functions | `frost-nightly`: plan, close last night, then score, pick the action and voice each area | [statemachine/nightly.asl.json](statemachine/nightly.asl.json) |
| Lambda | `frost-forecast-steps` scores each area and reads the station in the morning; `frost-advisory-steps` picks the action and makes the voice note; `frost-api` serves the public API | [forecast/steps.py](services/forecast/forecast/steps.py), [advisory/steps.py](services/advisory/advisory/steps.py), [frostapi/handler.py](web/api/frostapi/handler.py) |
| DynamoDB | Each evening's call and next morning's reading, farmers, morning answers, run records | [shared/frostkit/tables.py](shared/frostkit/tables.py) |
| Amazon Polly | Speaks the note in Hindi (Kajal, neural) | [advisory/voice.py](services/advisory/advisory/voice.py) |
| S3 | Model files and the cached Hindi voice clips | [advisory/voice.py](services/advisory/advisory/voice.py) |
| API Gateway | The one public HTTP API, throttled | [template.yaml](template.yaml) |
| Amplify Hosting | The web app, the static wall and score files, the voice clips | [scripts/deploy_web.sh](scripts/deploy_web.sh) |
| CloudWatch | An alarm when a nightly run fails; two weeks of logs for each function | [template.yaml](template.yaml) |

**Built, tested, and switched off until proven on real phones and real answers** (each has its own switch in [template.yaml](template.yaml); none changes an evening's call):

- **The card with no signal.** A service worker ([sw.js](web/app/public/sw.js)) keeps the last card, its voice note and the app on the phone. The network is always asked first; the saved copy is only used when it does not answer, and the card then says so.
- **A push at dusk** ([frostkit/push.py](shared/frostkit/push.py), `PushAlerts`). On an amber or red live night, each farmer who asked gets one push. It carries no content: the phone wakes, fetches its card from our API and shows the chance and the action. Each push is authorised by a token signed in AWS KMS, so the signing key never leaves KMS. Only addresses at the known browser push services are ever stored or called. Not yet tried on a real phone.
- **Learning from farmers' morning answers** ([forecast README](services/forecast/README.md#field-frost-model-learning-from-farmers-morning-answers), `FieldRetrainEnabled`, `FieldModel`). A monthly job fits a small model on the answers, tests it on the month just ended, and puts it in use, keeps or retires it by a rule written beforehand. Fed only simulated answers so far: there is no result about real farmers.
- **After the morning tap**, the card shows how the rest of the area answered.
- **An Android app, built by GitHub Actions** ([android/README.md](android/README.md)). A thin shell opens this web app full screen in the phone's Chrome, so the offline card and the push work the same way. The APK is built by the [`apk` workflow](.github/workflows/apk.yml); it is signed with a test key, and has not been installed on a phone by us.
- **A new look** ([docs/design/app](docs/design/app)): thick ink outlines, hard shadows, mustard, leaf and frost-blue, a loading screen with sprouts, and a farming transition between screens. The sign-in, field-map and season screens in that folder are designs, not built.

**Running cost.** For 17 to 19 Dec, AWS billed the project the app runs in $0.47 before credits. $0.28 of that is for services this app uses: Amazon Polly $0.27 and DynamoDB $0.01. The other $0.19 is EC2 and VPC, which this app does not use. <!-- P17 --> [`scripts/cost.sh`](scripts/cost.sh) prints these figures from AWS Cost Explorer.

Everything runs in ap-southeast-2, the Region assigned to our AWS project. The schedules use India time whatever the Region.

## The code decides, not a language model

- **The chance** is statistics: a regression model (EMOS) fitted offline on station readings and tested on towns and winters it never saw. Inference is plain Python in [`emos.py`](services/forecast/model/emos.py).
- **The action** comes from a fixed rule ([`decide.py`](services/advisory/advisory/decide.py)) and a fixed table ([`advice_table.csv`](services/advisory/advisory/advice_table.csv)). Green: nothing to do. Amber: cover and check, never water. Red: move the next planned watering to this evening and keep it light, never an extra one. Red on a cloudy or rainy night: do not water. Every row of the table names its source and quotes it.
- **The words** come from hand-written English and Hindi templates ([`templates.json`](services/advisory/advisory/templates.json)).
- **Every number in a message is checked by code** ([`check.py`](services/advisory/advisory/check.py)) before it is voiced, along with action words and their opposites, chemicals and doses. A message that fails gets no audio.
- **Bedrock is not used.** Model inference is switched off for this AWS project, so no language model writes or decides anything.

## Run it yourself

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js 24, and for a deploy the AWS CLI v2 and the AWS SAM CLI.

```bash
uv venv -p 3.12 .venv
uv pip install --python .venv boto3 "botocore[crt]" "moto[dynamodb,s3]" pytest ruff
(cd web/app && npm ci)

scripts/run_local.sh        # no AWS: static data, API on 127.0.0.1:8100 over in-memory tables, web app on localhost:5173

.venv/bin/pytest -q         # Python tests, no network
.venv/bin/ruff check .
(cd web/app && npm test)    # web app tests
scripts/e2e.sh local        # end-to-end checks against the local API
```

**Deploy** (signed in to the AWS project with `aws login`):

```bash
scripts/deploy_all.sh       # stack, model files to S3, demo farmers, static data, web app, then e2e.sh aws
scripts/schedules.sh status # on | off | status for the four schedules
```

`deploy_stack.sh` packages to an S3 bucket named `frost-sam-artifacts-<account id>` and deploys through a CloudFormation service role named `frost-cfn-exec`. Both were made once by hand, because CloudFormation could not use the `aws login` session in our project. Deploys are refused from 16:15 to 16:45 IST, around the nightly run. Every script is listed in [scripts/README.md](scripts/README.md).

**Reproduce the model numbers:**

```bash
cd services/forecast/training
uv venv -p 3.12 .venv && uv pip install --python .venv/bin/python numpy scipy pandas requests pytest
.venv/bin/python report.py                              # every number, one labelled line each; no network
.venv/bin/python report.py | grep '^strips.all.totals ' # the wall's totals
# Full rebuild from public data:
.venv/bin/python download.py      # Open-Meteo and Meteostat archives (about 10 minutes)
.venv/bin/python fetch_truth.py   # official SYNOP minima via OGIMET, calls spaced 10 s apart
.venv/bin/python fit_emos.py      # fit, test and rewrite the files in services/forecast/model/
.venv/bin/python retro.py         # the December 2026 check
```

[docs/claims.md](docs/claims.md) maps every sentence with a number to its `report.py` label. The [model card](services/forecast/MODEL_CARD.md) has the method, the tests and the limits.

[SECURITY.md](SECURITY.md) lists what an attacker could try against the public API and the site, what stops each one, and the tests and commands that check it.

[docs/WRITEUP.md](docs/WRITEUP.md) is the short writeup for the submission: the problem, the build, and where AWS fits.

## Limits

- **It measures air, not frost.** The official minimum is read about 1.5 to 2 m above the ground. Frost on leaves is likely on a cold night but is not measured in any of our data.
- **One forecast per square of about 25 km.** Every field in the square gets the same call.
- **It misses cold nights.** Over four winters, 103 of 248 cold nights went out as green. <!-- M4, P12 --> In 2023-24 it caught 2 of 27; the forecast archive is missing that winter's main cold spell (29 Dec 2023 to 19 Jan 2024). <!-- M5, X1 -->
- **No edge at catching cold nights.** Given as many alerts as the 5 °C rule, it catches about the same: 51 against 49 at 117 alerts. These are recent forecasts (from 20 Jan 2024 on), made by the same forecast source we use live. <!-- M9 -->
- **Red runs high.** Around a quarter means about a quarter, but above 50% it overstates: said 54%, it happened 28% of the time in new towns and 32% in a new winter. <!-- M7 -->
- **False alarms.** About two to three per town per winter on those recent forecasts. Each one means covering and checking, no water. <!-- M10 -->
- **Fog.** On this December's cold mornings the forecast ran about 4 °C too warm, and then the model says green. <!-- M14 -->
- **The low-lying switch is an assumption.** It moves the line from 4 °C to 5 °C because cold air settles in low spots. It was not fitted from data.
- **Nobody has used it through a season.** Past evenings on the site are replays of the real forecast and are labelled so. The Hindi lines are hand-written and have not yet been read by a native speaker.

## How it was built: timeline and AI tools

- **Timeline.** The event opened on Thu 17 Dec 2026 at 08:00 IST. Our first commit is Thu 17 Dec, 14:10 IST. Live calls began on 18 Dec. On the evening of 18 Dec we moved the stack from one team member's AWS project to another's (the same template, redeployed). That evening's scheduled 16:30 run had already succeeded in the first project; the call shown for 18 Dec was made again by hand at 17:25 IST in the new one and is labelled so. Scheduled runs in the new project start on 19 Dec.
- **Before the event.** We researched ideas and ran feasibility tests: throwaway scripts on public weather data (Open-Meteo forecasts, Meteostat station readings) that measured how accurate overnight temperature forecasts are in North India and tried a standard statistical correction (EMOS). None of that code is in this repository, and none of it was copied or adapted. Everything here (the model-fitting code, the fitted model, the app and the AWS stack) was written after the event opened; the model was fitted again from public data by the new code. The plan in our first commit records this rule ([docs/plan/PLAN.md](docs/plan/PLAN.md#5-scope-rules)).
- **AI tools.** Claude Code, with Claude models, wrote most of the code, tests and documentation, under the team's direction.
- **AI tools, 18–20 Dec.** Claude, in the Claude app, reviewed the repository at the team's direction and wrote the field-frost model, the card with no signal, the dusk push, the cost script, the Android shell and the new look, the home page, the security review and hardening ([SECURITY.md](SECURITY.md)), and their tests; it also drew the design mockups in [docs/design/app](docs/design/app). The team committed that work under its members' names; this section, not the commit history, is where the AI help is recorded.
- **AI tools, the demo video.** The animation and its English voiceover (a synthetic voice) were made with Claude in the Claude app; the app screens in it are captures of this app.

## Tried by real people

Not yet. The pieces for it are built: volunteer codes, so a volunteer's morning answer is counted apart from a visitor's, and answers a teammate types in from a chat are marked as relayed. Every answer, and who gave it, shows in the live record, [`/v1/live`](https://kt1xfpxpd5.execute-api.ap-southeast-2.amazonaws.com/v1/live). There is no result about real farmers yet.

## Data sources and credits

- **Forecasts:** [Open-Meteo](https://open-meteo.com/) (CC BY 4.0): the live forecast API, and its archive of previous-day forecasts for training.
- **Station readings:** the official overnight minimum from each station's 08:30 IST SYNOP report, via [OGIMET](https://www.ogimet.com/). [Meteostat](https://meteostat.net/) (CC BY-NC 4.0) fills the 86 training nights with no SYNOP minimum. <!-- M2 --> Live, an airport METAR from [aviationweather.gov](https://aviationweather.gov/) is used only when no SYNOP minimum arrives, and never replaces one.
- **Advice:** Punjab Agricultural University, [Package of Practices for Crops of Punjab, Rabi 2025-26](https://www.pau.edu/content/ccil/pf/pp_rabi.pdf) and [for Cultivation of Vegetables](https://www.pau.edu/content/ccil/pf/pp_veg.pdf), and a [PAU advisory reported by The Tribune](https://www.tribuneindia.com/news/punjab/pau-advises-farmers-to-protect-crops-from-frost) (15 Dec 2024); IMD Chandigarh's [agromet bulletin for Punjab](https://mausam.imd.gov.in/chandigarh/mcdata/agromet_pun.pdf) (No. 100/2026, 15 Dec 2026) and an [IMD press release of 5 Jan 2026](https://mausam.imd.gov.in/Forecast/marquee_data/Press%20Release%2005-01-2026..pdf).
- **Voice:** Amazon Polly (Kajal, Hindi).

## Repo layout

```
template.yaml, statemachine/   the one SAM stack and the nightly state machine
shared/frostkit/               shared code: tables, clock, runs, HTTP
services/                      farmers (sign-up, growth stage), forecast (scoring, morning reading,
                               the model and its training code), advisory (advice, wording check, voice)
web/api/, web/app/             the public API (frost-api) and the React web app
android/                       the Android shell that opens the web app full screen
scripts/, contracts/           build and deploy, sample payloads (also the test fixtures)
docs/                          the writeup, the claims register, the design system, the first plans (docs/plan/)
submission/                    our answers to the submission form
```

## Documents

| | |
| --- | --- |
| [CONTRIBUTIONS.md](CONTRIBUTIONS.md) | What the team did, and what the AI did |
| [docs/WRITEUP.md](docs/WRITEUP.md) | The short writeup: the problem, the build, where AWS fits |
| [submission/](submission/) | Every answer to the submission form, one file per question |
| [docs/VIDEO.md](docs/VIDEO.md) | The demo video: chapters, every line said, the sources |
| [docs/claims.md](docs/claims.md) | Every number we say, and the command that prints it |
| [services/forecast/MODEL_CARD.md](services/forecast/MODEL_CARD.md) | The model: method, tests and limits |
| [services/forecast/FROST_LITERATURE.md](services/forecast/FROST_LITERATURE.md) | Published frost forecasts elsewhere: what was predicted, with what data, how well |
| [services/forecast/GROUND_CHECK.md](services/forecast/GROUND_CHECK.md) | A second check against the ground: satellite night temperatures and IMD frost reports |
| [SECURITY.md](SECURITY.md) | What an attacker could try, what stops it, the test that checks it |
| [docs/CONTRACTS.md](docs/CONTRACTS.md) | Every payload, route and step, and the abuse limits |
| [docs/design-system.md](docs/design-system.md) | The visual design: colours, type, words |
| [scripts/README.md](scripts/README.md) | Every script |
| [AGENTS.md](AGENTS.md) | The engineering standard for anyone changing this repository |
| [docs/plan/](docs/plan/) | The first plan and the build specification, kept as written |

`make prove` runs what CI runs (lint, tests, template checks, the web app's tests and build); see the [Makefile](Makefile).

## Team

Built for [Winter Hacks](https://www.wemakedevs.org/aws/winter) (WeMakeDevs × AWS Builder Center), 17–20 December 2026, by team **Token Maxxers**. [CONTRIBUTIONS.md](CONTRIBUTIONS.md) says what the team did, and what the AI did.

## Licence

MIT, see [LICENSE](LICENSE).
