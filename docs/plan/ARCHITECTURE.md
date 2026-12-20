# Architecture

> Early plan, kept as written for the record. What was built differs in places: see the [README](../../README.md) and [BUILD_PLAN](BUILD_PLAN.md).

Four independent services, each its own AWS SAM stack with its own owner, all deployed into **one shared AWS project**. The other three teammates are invited as team members in AWS Settings, so each person deploys their own stack. Services talk only through HTTPS function URLs signed with IAM, never by reading another service's database. The same stacks can be moved to separate accounts later without code changes.

> Why one shared project and not four accounts: the new AWS experience's resource control policy blocks other organizations from using a project's DynamoDB, S3, SQS and STS. Four accounts would add cross-account permissions, possibly different Regions, and four consoles to debug, without adding scale. Judges score "Does it work?", not the number of accounts.

## 1. System overview

```mermaid
flowchart TB
    phone["Farmer's phone<br/>web app (PWA)"]
    ext["Farm extension worker<br/>map view"]
    om["Open-Meteo<br/>ensemble forecast API"]

    subgraph P4["web/ · Person 4"]
        amp["Amplify Hosting<br/>React PWA"]
        bff["BFF Lambda<br/>public function URL"]
        push["Web Push sender<br/>6 PM notification"]
        dmg[("DynamoDB: damage<br/>S3: photos")]
        loc["Amazon Location<br/>village map, risk map"]
    end

    subgraph P1["services/farmers · Person 1"]
        far["Farmers Lambda<br/>function URL"]
        fdb[("DynamoDB: farmers")]
        agent["Farm Assistant agent<br/>Strands Agents on Bedrock"]
    end

    subgraph P2["services/forecast · Person 2"]
        sch["EventBridge Scheduler<br/>16:30 IST daily"]
        sfn1["Step Functions<br/>Map over cells"]
        fc["Forecast Lambda<br/>EMOS model"]
        rdb[("DynamoDB: risk<br/>S3: coefficients, replay")]
    end

    subgraph P3["services/advisory · Person 3"]
        adv["Advisory Lambda<br/>function URL"]
        sfn2["Step Functions<br/>Map over farmers"]
        brk["Amazon Bedrock<br/>+ Guardrails"]
        pol["Amazon Polly<br/>Hindi voice"]
        adb[("DynamoDB: alerts<br/>S3: audio cache")]
    end

    obs["CloudWatch dashboard<br/>X-Ray traces, all services"]

    phone --> amp
    ext --> amp
    amp --> bff
    bff -->|"save farmer"| far
    bff -->|"tonight's alert"| adv
    bff -->|"risk, replay"| fc
    bff -->|"ask a question"| agent
    bff --> dmg
    amp --> loc
    far --> fdb
    sch --> sfn1
    sfn1 --> fc
    om --> fc
    fc -->|"GET /v1/cells"| far
    fc --> rdb
    sfn1 -->|"POST /v1/risk-ready"| adv
    adv --> sfn2
    sfn2 -->|"GET /v1/farmers?cell="| far
    sfn2 --> brk
    sfn2 --> pol
    sfn2 --> adb
    sfn2 -->|"alerts ready"| push
    push --> phone
    agent -->|"tools: risk, advice, farmer"| fc
    agent --> adv
    agent --> brk
    P1 -.-> obs
    P2 -.-> obs
    P3 -.-> obs
    P4 -.-> obs
```

## 1b. Farm Assistant voice assistant

The farmer taps the mic and asks a question out loud, for example "Should I water tonight?". The agent answers only from our own data, and Guardrails block pesticide names, doses and off-topic replies.

```mermaid
sequenceDiagram
    participant U as Farmer
    participant W as Web app
    participant B as BFF
    participant A as Strands agent (P1)
    participant T as Tools
    participant G as Bedrock + Guardrails
    U->>W: speaks in Hindi
    W->>W: Web Speech API → text (Transcribe if on paid plan)
    W->>B: POST /v1/ask {farmerId, question}
    B->>A: signed call
    A->>G: plan with the question
    G-->>A: call get_tonight_risk, get_crop_advice
    A->>T: get_tonight_risk(cell) → Forecast
    A->>T: get_crop_advice(crop, stage, band) → Advisory table
    A->>G: write the answer in simple Hindi from tool results only
    G-->>A: answer (guardrail-checked)
    A-->>B: text + sources
    B-->>W: text; Polly audio plays
```

## 2. Nightly run (the core flow)

```mermaid
sequenceDiagram
    autonumber
    participant S as EventBridge Scheduler
    participant F as Forecast (P2)
    participant FA as Farmers (P1)
    participant OM as Open-Meteo
    participant A as Advisory (P3)
    participant B as Bedrock
    participant PO as Polly
    participant W as Web app (P4)

    S->>F: 16:30 IST trigger
    F->>FA: GET /v1/cells
    FA-->>F: cells that have farmers
    loop each cell, spaced to avoid rate limits
        F->>OM: 82-member ensemble, next 3 nights
        OM-->>F: hourly temp, dew point, cloud, wind
        F->>F: EMOS → tonight's min temp, spread, frost chance, band
    end
    F->>F: save risk per cell and night
    F->>A: POST /v1/risk-ready (cells, date)
    loop each amber or red cell
        A->>FA: GET /v1/farmers?cell=
        FA-->>A: farmers with crop and growth stage
        A->>A: pick action from the PAU advice table
        alt message type not cached yet
            A->>B: reword and translate (no new advice)
            A->>PO: Hindi speech
            A->>A: cache text and audio in S3
        end
        A->>A: save alert per farmer
    end
    W->>A: 18:00 · GET /v1/alerts?farmerId=
    A-->>W: band, frost chance, text, signed audio link
```

## 3. Farmer journey

```mermaid
flowchart LR
    start(["Opens app"]) --> reg{"Registered?"}
    reg -->|"no"| signup["Pick village on map<br/>crop, sowing date, low-lying?, language"]
    signup --> saved["Saved · growth stage worked out"]
    saved --> card
    reg -->|"yes"| card["Tonight's card"]
    card --> band{"Band tonight"}
    band -->|"green"| relax["No risk tonight"]
    band -->|"amber"| amber["Cover young plants and check<br/>voice note plays"]
    band -->|"red"| red["Do your next watering this evening<br/>voice note plays"]
    red --> rain{"Rain or cloudy night<br/>forecast?"}
    rain -->|"yes"| skip["Skip the watering"]
    rain -->|"no"| water["Light watering this evening"]
    amber --> morning
    water --> morning
    skip --> morning
    morning(["Next morning, 7 AM push"]) --> report["Did frost hit your field?<br/>Yes / No / Not sure"]
    report --> tune["Report adjusts the<br/>frost chance for the area"]
    report --> hit{"Frost damage?"}
    hit -->|"yes"| log["Take 2–3 photos<br/>time and place stamped<br/>one-page damage record"]
    hit -->|"no"| done(["Done"])
    log --> done
```

## 4. Damage log

```mermaid
flowchart LR
    phone["Farmer's phone"] -->|"POST /v1/damage"| bff["BFF Lambda"]
    bff -->|"signed upload links"| phone
    phone -->|"photos"| s3[("S3: photos")]
    bff --> ddb[("DynamoDB: record<br/>farmer, crop, time, place, frost chance that night")]
    ddb --> pdf["One-page record<br/>for the official damage survey or insurance"]
```

## 4b. Morning frost report (farmers as sensors)

```mermaid
flowchart LR
    push["7 AM push<br/>Did frost hit your field?"] --> tap["Farmer taps<br/>Yes / No / Not sure"]
    tap -->|"POST /v1/frost-report"| bff["BFF"] -->|"POST /v1/reports"| fc["Forecast service"]
    fc --> rep[("DynamoDB: reports<br/>one per farmer per night")]
    rep --> fit["Nightly refit of area correction b<br/>pulled toward 0 until 30+ reports"]
    fit --> emos["Next night's frost chance<br/>P = Φ((4 + b − mean) / spread)"]
    rep --> map["Reports map<br/>(the extension worker view)"]
```

Weather stations measure air temperature, not frost on the crop. These reports are the only field-level frost data in the system, and they adjust each area's frost chance. Demo reports are simulated from station records and labelled. If the project moves to one stack (WINNING_STRATEGY.md), the same flow runs inside it with direct Lambda calls.

## 5. Demo replay (works in any weather)

```mermaid
flowchart LR
    btn["Replay 16 Jan 2023"] --> bff["BFF"] --> rp["Forecast POST /v1/replay"]
    rp --> arc[("S3: archived forecasts<br/>for that night")]
    arc --> emos["EMOS"] --> ready["POST /v1/risk-ready<br/>with replay date"] --> adv["Advisory builds alerts"] --> map["Map turns red · voice note plays"]
```

## 6. Deployment

```mermaid
flowchart TB
    gh["GitHub repo<br/>one folder per service"] --> ci["GitHub Actions<br/>lint + tests on every PR"]
    dev1["Person 1: sam deploy<br/>services/farmers"] --> acct
    dev2["Person 2: sam deploy<br/>services/forecast"] --> acct
    dev3["Person 3: sam deploy<br/>services/advisory"] --> acct
    dev4["Person 4: Amplify + sam deploy<br/>web/"] --> acct
    acct["One shared AWS project<br/>(Region ap-southeast-2)<br/>4 stacks: frost-farmers, frost-forecast,<br/>frost-advisory, frost-web"]
```

Each stack exports its function URL as a CloudFormation output. Other stacks read it as a parameter (`FarmersUrl`, `AdvisoryUrl`, `ForecastUrl`), so no URL is hard-coded.

## Security

- The Farmers, Forecast and Advisory function URLs use `AuthType: AWS_IAM`. Each caller's execution role gets `lambda:InvokeFunctionUrl` on exactly the URLs it calls, and calls are signed with SigV4.
- The BFF is the only public endpoint (`AuthType: NONE`), because the browser can't sign IAM requests. It accepts only the routes the web app needs, validates input, allows CORS only from the Amplify domain, and has low reserved concurrency.
- No secrets in the repo. Open-Meteo needs no key.
- Personal data is limited to village, crop, sowing date, language and an optional first name. No phone numbers.
- Audio and photos stay private in S3. The browser gets short-lived signed links.
- Each function has reserved concurrency, and the project has a budget alert.
