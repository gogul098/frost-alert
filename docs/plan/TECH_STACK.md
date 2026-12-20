# Tech stack

> Early plan, kept as written for the record. What was built differs in places: see the [README](../../README.md) and [BUILD_PLAN](BUILD_PLAN.md).

Pick the simplest thing that works by Sunday. Everything here runs on the AWS Free Tier credits of a new account ($200).

## At a glance

| Layer | Choice | Why |
| --- | --- | --- |
| Backend language | **Python 3.12** | One language for all three services; the model was prototyped in Python |
| Infrastructure as code | **AWS SAM** (one `template.yaml` per service) | Small, fast to deploy, on the hackathon's list of AWS open-source tools |
| Compute | **AWS Lambda** with **function URLs** | No servers; each service scales on its own; function URLs avoid API Gateway setup |
| Service-to-service auth | **IAM (SigV4)** on function URLs | No shared secrets; works across accounts later if needed |
| Scheduling | **Amazon EventBridge Scheduler**, cron `30 16 * * ? *` in `Asia/Kolkata` | Native time zones, so 4:30 PM IST stays 4:30 PM IST |
| Database | **Amazon DynamoDB**, on-demand | Key-value access by farmer, cell and date; no capacity planning |
| Files | **Amazon S3** | Model coefficients, replay data, cached audio, damage photos |
| AI wording | **Amazon Bedrock**, a small Claude model enabled in the Region | Rewords and translates the fixed advice into simple Hindi; never invents advice |
| Voice | **Amazon Polly**, Hindi voice (Aditi or Kajal) | Polly has Hindi and Indian English; **no Punjabi voice**, so Punjabi is on-screen text only |
| AI safety | **Amazon Bedrock Guardrails** | Blocks pesticide names, doses and off-topic answers in every AI reply; a visible "responsible AI" point for judges |
| Voice assistant | **Strands Agents** (AWS open-source agent SDK) on Bedrock, tools that call our own services | "Farm Assistant": the farmer asks in Hindi "Should I water tonight?" and gets an answer grounded in tonight's risk and the PAU table |
| Speech to text | Browser **Web Speech API** (`hi-IN`) by default; **Amazon Transcribe** (`hi-IN`) only if the project is on the paid plan | Lets the farmer speak instead of type. Transcribe is **not** on the free plan's allowed-service list; check with `aws freetier get-account-plan-state` |
| Orchestration | **AWS Step Functions** (Map state) | Runs the nightly pipeline per cell and per farmer with retries; its live graph is a strong visual for the video |
| Push alerts | **Web Push** from Lambda (VAPID keys in SSM Parameter Store) | The 6 PM alert arrives as a phone notification even when the app is closed, with no SMS registration |
| Observability | **Amazon CloudWatch** dashboard + **AWS X-Ray** tracing | One screen showing the nightly run across all four services |
| Maps | **Amazon Location Service** + MapLibre GL | Village picker and the extension worker risk map |
| Frontend | **React + Vite + TypeScript**, installable PWA | Fast to build; works on basic Android browsers |
| Hosting | **AWS Amplify Hosting** | Deploys the web app from GitHub with a public link |
| Weather data | **Open-Meteo** ensemble API (82 members: 51 ECMWF + 31 GFS); previous-runs API for replay | Free, no key; non-commercial use only |
| Model training data | Meteostat daily station data (free bulk CSV) | Ground truth for EMOS training |
| Tests | **pytest** (backend), **Vitest** (web) | Quick unit tests on the logic that matters |
| CI | **GitHub Actions**: lint (ruff, eslint) + tests on every PR | Catches breakage before demo day |
| AI coding tools | List every one used in the writeup | The rules require it |

## Frost model

- **Training (offline, in `services/forecast/training/`):** fit EMOS (Gneiting et al. 2005). The mean is a linear function of tonight's forecast lowest temperature, the dew point and humidity at 8 PM, average cloud and wind, yesterday's maximum, day of year, latitude, longitude and elevation. The spread depends on cloud and wind. Fit by minimising CRPS with SciPy on 20 North India stations over 4 winters. Save the coefficients as JSON in S3.
- **Inference (in Lambda):** pure Python, no NumPy. Compute the mean and spread, then frost chance = `0.5 * (1 + erf((4.0 - mean) / (spread * sqrt(2))))`. That keeps the Lambda package tiny.
- **Bands:** green below 20%, amber 20–50%, red 50% and above. Tune on the test set and write the result in the model card.
- **Pre-event test results** (to be reproduced in the repo): 1.14 °C average error; frost-chance skill +0.32 over the average, both on stations and on winters the model never saw; when it said 39%, cold nights happened 38% of the time.

## Data model (DynamoDB)

| Table | Partition key | Sort key | Main fields |
| --- | --- | --- | --- |
| `farmers` | `farmerId` | none | name?, village, lat, lon, cellId, crop, sowingDate, lowLying, language |
| `farmers` GSI `byCell` | `cellId` | `farmerId` | used by Advisory |
| `risk` | `cellId` | `date` | tminC, sdC, frostProb, band, next3Nights, areaCorrectionC, reportsUsed, modelVersion |
| `alerts` | `farmerId` | `date` | band, frostProb, actionCode, text, audioKey, source |
| `damage` | `farmerId` | `reportedAt` | crop, lat, lon, photoKeys[], frostProbThatNight |
| `reports` | `cellId#date` | `farmerId` | frostSeen (yes / no / unsure), reportedAt, simulated |

`cellId` = latitude and longitude rounded to the 0.25° forecast grid, for example `31.25_75.50`.

## Naming

- Stacks: `frost-farmers`, `frost-forecast`, `frost-advisory`, `frost-web`
- Routes are versioned: `/v1/...`
- Branches: `p1/<thing>`, `p2/<thing>`, `p3/<thing>`, `p4/<thing>`; PRs into `main`, one review from any teammate
