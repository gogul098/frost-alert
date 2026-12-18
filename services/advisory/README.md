# Advisory (P3)

One action per farmer, worded simply, checked by code, spoken in Hindi, saved as an Alert.
Code decides; templates word it; `check.py` refuses any text whose numbers or action do not match the facts.

| File | Job |
| --- | --- |
| `advisory/advice_table.csv` | 24 rows: potato and mustard x early/mid/late x 4 actions; English text, "do it by" time, PAU or IMD source with a quote. No chemicals, doses or water depths |
| `advisory/decide.py` | Pure rule: green -> `NO_ACTION`, amber -> `COVER_AND_CHECK`, red -> `WATER_TONIGHT` (move the next planned watering to this evening, light), red on a rainy or cloudy night -> `SKIP_RAIN`. Low-lying fields use the 5 C line |
| `advisory/templates.json` | Hand-written English and Hindi sentences (Hindi not yet proofread by a native speaker) |
| `advisory/wording.py` | `compose(crop, stage, actionCode, chancePct, doBy)`; `compose_checked` adds the check and the Bedrock-or-template fallback |
| `advisory/check.py` | `check_message(text, facts) -> (ok, reasons)`: numbers (any digit script, percentages, times), action words and opposites, chemicals, doses, depth, burning, crop, length, script, placeholders |
| `advisory/voice.py` | Polly Kajal neural `hi-IN`, SSML at 90%, mp3 in S3 under `audio/v1/hi/<crop>/<stage>/<ACTION>/n<pct>.mp3`; Aditi standard fallback; `VOICE_MODE=off` |
| `advisory/steps.py` | Step Functions handler: `pickAction`, `voiceNote` |
| `advisory/api.py` | `get_alert`, `make_alert`, `get_advice`, `pregenerate` (BUILD_PLAN 3.5) |
| `advisory/pregenerate.py` | SHOULD 2: Bedrock rewording, stored only if it passes the check; read by the pipeline when `BEDROCK_WORDING=on` |

Tests: `.venv/bin/pytest services/advisory/tests -q` (with `FROST_FAKES=farmers,forecast`, moto, fake Polly and
fake Bedrock). Lint: `.venv/bin/ruff check services/advisory`.

Before the video: a native Hindi speaker reads every line in `templates.json`, listens to every cached clip,
and sets `proofread.hi` to true. Bump `version` whenever a Hindi line changes; it is part of every audio key.
