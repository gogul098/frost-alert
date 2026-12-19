# Scripts

Run from the repo root with the root `.venv` (`uv venv -p 3.12 .venv && uv pip install --python .venv boto3 "botocore[crt]" "moto[dynamodb,s3]" pytest ruff`).
AWS scripts read the stack's outputs through `source scripts/env.sh`; Region `ap-southeast-2` only.

| Script | Does |
| --- | --- |
| `build.sh` | Assembles the one Lambda bundle in `.build/app/` (packages, `emos.py`, `model_data/`, `contracts/demo.json`). |
| `deploy_stack.sh` | `build.sh` → `sam build` → `sam package` → `aws cloudformation deploy --role-arn …/frost-cfn-exec` (the only deploy path that works in this account). Refuses 16:15–16:45 IST. Keeps parameter values not passed (`SCHEDULES_ENABLED`, `FROST_AREA_ADJUST`, `FROST_FIELD_MODEL`, `FROST_FIELD_RETRAIN`, `FROST_PUSH_ALERTS`) |
| `deploy_all.sh` | Stack → model files to S3 → `seed.sh` → `export_static.py` → `deploy_web.sh` → `e2e.sh aws` |
| `schedules.sh on\|off\|status` | Arms or disarms the four IST schedules: 16:30 run, 07:30 close, 09:30 and 11:00 truth (re-deploys the current template with `SchedulesEnabled` only) |
| `env.sh` | `source` it: stack outputs (`API_URL`, `WEB_URL`, `BUCKET`, `STATE_MACHINE_ARN`, `AMPLIFY_APP_ID`), Lambda settings, `PYTHONPATH` |
| `seed.sh [N]` | Demo farmers into the deployed tables (`python -m farmers.seed --per-cell N`), safe to repeat |
| `export_static.py [--local] [--no-cards]` | Writes `web/app/public/data/` (config, accuracy, season_index, all 80 strips, wall.json checked against the index, december.json when the retro file exists, the demo farmers' cards for the hero winter) and `public/audio/` clips, by running the packages' code |
| `fetch_apk.sh [RUN_ID]` | Downloads the Android APK from the `apk` workflow (latest successful run on main) into `web/app/public/frost-alert.apk` (not in git). `deploy_web.sh` shows "Get the Android app" on the site only when that file is there |
| `deploy_web.sh` | Builds `web/app` and publishes it to Amplify as a manual zip deployment; refuses a local export; prints the live link |
| `run_local.sh` | Static export, `frostapi.local` on :8100 and the Vite dev server on :5173; no AWS |
| `e2e.sh local\|aws [--upto N]` | The 11 checks of BUILD_PLAN 5.3; stops at the first failure. Run after every merge. Signs up an `f_e2e_` farmer (never counted or listed publicly) and on AWS deletes its farmer, reports and alerts when it ends, pass or fail |
| `pick_evidence.py` | Strips, hero-night candidates, loop gain and rule comparison from the model files (Fri 10:00 gate) |
| `demo_reset.sh [--dry-run]` | Before each take: deletes risk, alerts, reports and runs for archived dates, the replay pointer and rate limit, and every e2e farmer (`f_e2e_`, or named "E2E check") with its reports and alerts. Never touches live nights or the live run pointer |
| `fetch_truth.py [--date]` | Last night's SYNOP minimum for every station area, from the laptop (same code as the 09:30 schedule) |
| `add_truth.py` | A reading typed by a person onto a live night (`observedSource: typed`) |
| `add_report.py` | A volunteer's chat answer typed in by a teammate (`source: relayed`) |
| `field_model.py status\|run\|promote\|rollback\|off` | The field-frost model's versions in `s3://$BUCKET/field/`: what is in use, run a month by hand (same code as the monthly schedule), put a stored version in use, go back one, or switch it off. Only the pointer changes; stored versions and records stay |
| `field_retrain.py --from --to --test-month` | A dry look: exports the training rows and the fit/test result to local files. Changes nothing in AWS |
| `cost.sh [YYYY-MM-DD]` | What the AWS project was billed since a day (default 17 Dec 2026), by service, in total and per day, from Cost Explorer, before credits. The only source for a running-cost figure. Reads billing data only; each run costs $0.01 |
| `pregenerate_messages.py` | Bedrock wording pass, then re-export (SHOULD 2) |
