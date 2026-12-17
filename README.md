# Frost Alert

**Warns small farmers each evening how likely frost is in their village tonight, and tells them what to do for their crop (water the field, cover young plants, or relax) before frost can damage it.**

Built for [Winter Hacks](https://www.wemakedevs.org/aws/winter) (WeMakeDevs × AWS Builder Center), 17–20 December 2026, by team **Token Maxxers**.

## The problem

One frost night can wipe out a small farmer's potato, mustard or vegetable crop. In January 2023, frost and cold destroyed 2–40% of crops on about 2.5 lakh hectares in Rajasthan alone. Today's warnings come twice a week, cover a whole district, and say nothing about the farmer's own crop.

## The solution

At 6 PM the farmer gets a short Hindi voice note (Punjabi as on-screen text): tonight's frost chance for their village and one action for their crop, taken from Punjab Agricultural University (PAU) advice. After a frost, the app helps them photograph and record the damage as proof for compensation.

## Where to start

| Doc | What's in it |
| --- | --- |
| [docs/PLAN.md](docs/PLAN.md) | The complete plan: scope, timeline, demo script, judging, risks |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Flowcharts: system, nightly run, farmer journey, damage log, deployment |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Every tool and AWS service, and why |
| [docs/WORK_SPLIT.md](docs/WORK_SPLIT.md) | Who builds what, day by day, with checklists |
| [docs/CONTRACTS.md](docs/CONTRACTS.md) | The API between services, with sample JSON in [`contracts/`](contracts/) |

## Repo layout

```
services/
  farmers/    Person 1 · sign-up, profiles, growth stage
  forecast/   Person 2 · weather fetch, EMOS frost model, replay
  advisory/   Person 3 · crop advice, Bedrock wording, Polly voice
web/          Person 4 · React web app, BFF, damage log, map
contracts/    sample requests and responses for every endpoint
docs/         plan, architecture, tech stack, work split
```

## Submission checklist (due Sunday 20 Dec, midnight IST)

- [ ] Repo made **public** before submitting (the rules require a public repo)
- [ ] Demo video under 3 minutes on YouTube (public or unlisted), checked in a signed-out browser
- [ ] Writeup: problem, build, where AWS fits, AI tools used
- [ ] Submission form sent once, by one person
