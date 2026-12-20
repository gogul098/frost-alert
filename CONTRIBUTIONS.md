# Contributions

Frost Alert was built by team **Token Maxxers** for Winter Hacks (WeMakeDevs × AWS Builder Center), 17–20 December
2026. Everything here is the team's work, and every member's part in it counts. We used AI coding assistants heavily,
and say so plainly below. This page says what the team did, and what the AI did.

## AI assistance

We directed Claude (Anthropic's AI assistant) to write most of the code, tests and documentation: through Claude Code
for the core build, and in the Claude app for the later features, the security review, the design mockups and the demo
video. We chose the problem, the rules the app must never break, and what it may claim. We ran the changes, looked at
them on a phone, and sent them back when they were wrong. Every deploy to AWS ran from a team member's laptop, under a team member's AWS sign-in and at their request; the AI never held credentials of its own. The
app itself uses no language model at run time: code decides the chance and the action, and Amazon Polly reads fixed,
checked Hindi text aloud. The README's ["How it was built"](README.md#how-it-was-built-timeline-and-ai-tools) section
has the timeline.

## What the team did

- **The plan and the rules.** The plan, architecture, contracts and work split in the first commit, including the rule
  that nothing written before the event opened is in this repository ([docs/plan/PLAN.md](docs/plan/PLAN.md)).
- **The core build.** The shared library, the one SAM stack and the nightly state machine; the farmers, forecast and
  advisory services; the public API with its abuse limits; the web app (tonight's card, the wall, the score page); the
  build, deploy, seed, export and end-to-end scripts.
- **The model.** The frost model fitted on the stations' official 08:30 readings, its training code and `report.py`,
  the benchmark registered before it was run, the independent audit and the ground check against satellite and IMD frost
  reports ([services/forecast/MODEL_CARD.md](services/forecast/MODEL_CARD.md)).
- **AWS.** Ran the stack in the team's AWS project, moved it to a second project on 18 Dec, and kept the schedules
  running.
- **Features after the core.** Learning from farmers' morning answers (off by default), the card that works with no
  signal, the dusk push (off), the area's answers after the morning tap, and `scripts/cost.sh`.
- **The look and the Android app.** The design proposal in [docs/design/app](docs/design/app), the new look in the web
  app, the home page with its install button, and the Android shell built by GitHub Actions ([android/](android/)).
- **Security.** A review of the API, the template and the site, attacks on a local copy (never the live site), and the
  fixes: private caches, server-made farmer IDs, the site's security headers, https-only fetchers, pinned CI actions and
  Dependabot ([SECURITY.md](SECURITY.md)).
- **The claims register.** [docs/claims.md](docs/claims.md): every number in the README, the app and the video, with
  the command that prints it.
- **The submission.** The writeup ([docs/WRITEUP.md](docs/WRITEUP.md)), the answers in [submission/](submission/), the
  demo video and its thumbnail ([docs/VIDEO.md](docs/VIDEO.md)).

## Faults we caught

- **The archive's minimum was not the official reading.** The two disagreed on which nights were cold, so we re-fitted
  on the official reading, though our score fell (README, "What we found against ourselves").
- **Our own correction step failed its test** on this December, under a rule written before the test, so it is off.
- **The allowed-origins switch would not deploy** as one `!If` around a list; it is now one `!If` per address.
- **The video's first cut credited services we do not run** (KMS signing and Bedrock); the final cut shows only what is
  switched on.
