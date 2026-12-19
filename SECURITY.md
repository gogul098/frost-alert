# Security

Frost Alert is a public app with no login. This page says what an attacker could try, what stops them, and where
the check lives in code and tests, so anyone can verify it rather than take our word.

## Reporting a problem

Please do not open a public issue for a security problem. Use GitHub's private vulnerability reporting on this
repository (Security tab, "Report a vulnerability"). If that is not available, open an issue that says only
"security report, please contact me" and a maintainer will reach you privately.

## What is in the system

- **No secrets in the repository.** Volunteer codes, the Android signing key and AWS credentials are given at
  deploy or build time (`scripts/deploy_stack.sh`, GitHub Actions secrets) and are git-ignored locally
  (`.env*`, `.aws-profile`, `samconfig.toml`, `*.pem`, `*.jks`, `*.keystore`). The only key-like strings in the
  code are moto's documented placeholders for the in-memory test AWS (`shared/frostkit/local.py`).
- **Little personal data.** Sign-up stores an optional name and village, a position, a crop and a sowing date.
  No phone numbers, email addresses or passwords are collected anywhere.

## The public API

| Risk | What stops it | Where |
| --- | --- | --- |
| Flooding the API or the nightly run | API Gateway throttle for everyone together; per-address and daily caps on sign-ups and replays; one replay at a time and none around the 16:30 run | `template.yaml` (`HttpApi`), `routes_farmer.py`, `routes_runs.py`; the numbers are in [docs/CONTRACTS.md](docs/CONTRACTS.md) "Abuse limits" |
| Injection (SQL, NoSQL, script, log lines) | Every field is type-checked at the edge; text rejects control and text-direction characters; DynamoDB expressions use placeholders, so caller text never becomes part of one; logs never contain request bodies | `services/farmers/farmers/validate.py`, `shared/frostkit/http.py`, `frostkit.log` |
| Oversize or malformed bodies | A body limit, JSON objects only, finite numbers only; every error is the same small JSON body with no stack trace | `shared/frostkit/http.py`, `web/api/frostapi/handler.py` |
| Guessing or taking over a farmer | Farmer IDs are always made by the server from a cryptographic random source; a caller can never choose, predict or reuse one | `shared/frostkit/ids.py`, `routes_farmer.py` |
| Personal data in shared caches | Replies that hold a farmer's profile are `Cache-Control: private` | `routes_farmer.py`, `routes_tonight.py` |
| Faking the public record | A visitor cannot start a live run, replay a live night, write a station reading, answer a closed night, or mark an answer as a volunteer's without a code; codes are compared in constant time and their checks are capped | `routes_runs.py`, `routes_reports.py`; [docs/claims.md](docs/claims.md) P16 |
| Server-side request forgery through push sign-up | Push addresses must be plain `https` at a known push service, with no user, port or look-alike host | `shared/frostkit/push.py` (`endpoint_problem`) |
| Calls from other websites | CORS allows only the app's own site (localhost only when the `LocalDevOrigins` parameter is switched on) | `template.yaml` (`HttpApi`) |

## The website

The stack configures Amplify to serve every file with a Content Security Policy (only the site's own scripts; no `eval`; data only to this
Region's API Gateway and S3), `frame-ancestors 'none'` and `X-Frame-Options: DENY` against clickjacking, HSTS,
`nosniff`, a strict referrer policy and a permissions policy that allows only location. The app renders all text
through React, which escapes it, and never inserts raw HTML.

## AWS

The four Lambda functions share one role, `FrostAppRole`, which grants named actions on named resources
(`Resource: "*"` only where the service requires it, with a comment); a test checks it cannot call Bedrock. Buckets block all public access and are encrypted; tables are on-demand. Bedrock is
not used. The rules are in [AGENTS.md](AGENTS.md) section 3.

## Checks anyone can run

| What | Command |
| --- | --- |
| The abuse caps and input checks | `.venv/bin/pytest -q web/api/tests/test_abuse.py web/api/tests/test_routes.py` |
| Template properties (headers, CORS, throttle, private buckets) | `.venv/bin/pytest -q shared/tests/test_template.py` |
| Push address filter | `.venv/bin/pytest -q shared/tests/test_push.py` |
| Python security lint | `bandit -r shared services web/api -x '*/tests/*,*/training/*'` |
| Known-vulnerable dependencies | `(cd web/app && npm audit)`; `pip-audit -r <(echo boto3)` |

Dependabot opens weekly update pull requests for npm, Python and GitHub Actions; the Actions are pinned to exact
commits. Each update runs the full CI and waits for a person.
