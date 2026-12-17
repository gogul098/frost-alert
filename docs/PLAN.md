# Frost Alert: complete plan

**Goal:** win a Winter Hacks prize and put all four of us in the running for the Amazon fast-track interviews. Build the most impressive version we can, in tiers, so a working demo always exists.

## 1. How we win

The judges score five things, and **only the demo video, repo and writeup count** (no live demo). Each one has a plan:

| Criterion | What the judges look for | How we score high |
| --- | --- | --- |
| Idea and impact | Who it's for and why they'd use it this season | One farmer, one decision tonight. Official loss figures (2–40% of crops on 250,000 ha, Rajasthan, Jan 2023). Water-saving design for Punjab's groundwater crisis |
| Built on AWS (must show in video) | Meaningful use of AWS | 12+ AWS services, each with a real job: Lambda, Step Functions, EventBridge Scheduler, DynamoDB, S3, Bedrock, Bedrock Guardrails, Strands Agents, Polly, Location Service, Amplify, CloudWatch/X-Ray |
| Design and usability | Can someone outside the team use it? | One card, one voice note, one action. Hindi voice, big buttons, works on a basic Android browser |
| Execution | "Does it work? One feature that runs beats five that almost do" | Tier 1 works end to end by Saturday noon; tested model with measured accuracy; replay of a real frost night |
| Demo video | 3 minutes, what it does, who for, where AWS fits | Scripted story (section 6), recorded Saturday night, polished Sunday |

**Signals of past winners:** The Vayu Project (air quality → "walk or stay in") and WristHeat (smartwatch → green/amber/red) turned data into one clear decision for one person. JunkSnap won with a pilot and an AI-verified flow. We copy the pattern, not the idea.

**Extra edges:**
- **Proof, not promises:** an accuracy page showing the model tested on 20 stations and 4 winters it never saw ("when we say 40%, it happens about 40% of the time").
- **Responsible AI:** Guardrails, advice only from PAU sources, and no pesticide doses. That's easy to show and rare in hackathon projects.
- **Scale test:** a measured run of the nightly pipeline over 50,000 synthetic farmers. Quote only what we measure.
- **AWS Builder Center blog post:** the last event gave prizes to the best posts.
- **Field validation (stretch):** if anyone has family or friends who farm, a 30-second clip of a real farmer using it beats any slide.

## 2. Feature tiers

Never start a lower tier while the one above is broken.

### Tier 1: the core (must work end to end by **Saturday 12:00**)

- [ ] Farmer sign-up: village on map, crop, sowing date, language
- [ ] Nightly frost probability per cell (EMOS on the 82-member forecast)
- [ ] Crop action from the PAU advice table, with water-saving rules
- [ ] Hindi text and Polly voice note per message type, cached
- [ ] Tonight's card in the web app (green / amber / red + action + audio)
- [ ] Replay of 16 Jan 2023 so the demo works in any weather

### Tier 2: impressive (by **Saturday 18:00**)

- [ ] Step Functions runs the nightly pipeline (Map over cells, then over farmers)
- [ ] Web Push notification at 6 PM
- [ ] Extension worker map: villages at risk tonight, farmers reached
- [ ] Damage log: photos with time and place, one-page PDF record
- [ ] Accuracy page: reliability chart and per-station error from the test
- [ ] Bedrock Guardrails on all AI text

### Tier 3: wow (by **Saturday 22:00 feature freeze**)

- [ ] Farm Assistant: ask a question by voice in Hindi, Strands agent answers from our data
- [ ] 3-night outlook on the card
- [ ] Scale test: 50,000 synthetic farmers over about 300 cells, timed, shown in the video
- [ ] CloudWatch dashboard and X-Ray service map across all four services
- [ ] "Waterings moved / skipped" season counter

## 3. Timeline (all times IST)

| When | Milestone |
| --- | --- |
| Thu 17, 14:00–16:00 | Repo, AWS project shared, each person deploys a "hello" stack; signed call between two stacks works |
| Thu 17, 22:00 | Contracts frozen in `contracts/`; each service returns stub responses |
| Fri 18, 22:00 | Each service's real logic done; Tier 1 pieces work alone |
| Sat 19, 12:00 | **Tier 1 end to end** (replay → alert → card → voice) |
| Sat 19, 18:00 | Tier 2 done |
| Sat 19, 22:00 | **Feature freeze**; Tier 3 whatever is done; first full video cut |
| Sun 20, 18:00 | Final video, writeup, READMEs, blog post |
| Sun 20, 22:00 | Repo public, submission sent (2 hours before the midnight deadline) |

Daily syncs: 10:00 and 21:00, 15 minutes, in the team call.

## 4. Scope rules

- **Not building:** SMS or phone calls (Indian SMS needs DLT telecom registration), pesticide names or doses, insurance filing, fog or blight alerts.
- **Never claim:** "saves X% of crop" or anything we didn't measure. Say "follows PAU advice" and quote the measured accuracy.
- **Voice:** Polly has Hindi (Aditi, Kajal), no Punjabi. Punjabi is on-screen text.
- **All code written from Thursday 8 AM.** The pre-event research scripts stay out of the repo, and the model is re-implemented here. Public data downloaded earlier is fine.

## 5. Accounts, Region and cost

- **One shared AWS project** in the lead's Region (ap-southeast-2). Invite the other three as team members in AWS Settings.
- Each person deploys their own SAM stack (`frost-farmers`, `frost-forecast`, `frost-advisory`, `frost-web`).
- Day 1 checks:
  1. Run `aws freetier get-account-plan-state`. On the free plan, Transcribe isn't allowed, so voice input uses the browser's speech recognition.
  2. Turn on Bedrock model access for one small Claude model.
  3. Set a budget alert.
- Cost stays inside the new-account credits because Bedrock and Polly results are cached by message type, not generated per farmer.
- **If someone wants four accounts later:** the stacks take each other's URLs as parameters, so they move without code changes. The project security rules block cross-account access to DynamoDB, S3 and STS, so only signed function-URL calls would work.

## 6. Demo video script (2:55)

| Time | On screen | Voice-over |
| --- | --- | --- |
| 0:00–0:15 | Frost on a potato field at dawn; "2–40% of crops lost on 250,000 hectares, Rajasthan, Jan 2023" | "One cold, clear night can wipe out a season." |
| 0:15–0:35 | A potato farmer signs up: village pin, potato, sown 5 Dec, Hindi | "Two minutes to sign up." |
| 0:35–1:10 | Replay 16 Jan 2023: Step Functions graph runs live; map turns red; phone gets the 6 PM push; Hindi voice note plays | "Frost chance tonight 70%. Move your next watering to this evening." |
| 1:10–1:30 | Farmer asks Farm Assistant by voice, "Should I cover the nursery?"; answer in Hindi | "Ask anything. Answers come only from PAU advice." |
| 1:30–1:45 | Next morning: damage photos, one-page record | "Proof for the official damage survey." |
| 1:45–2:15 | Architecture diagram; console: 4 stacks, Step Functions, X-Ray map, Guardrails | "Four services on AWS, each owned and scaled on its own." |
| 2:15–2:40 | Accuracy page: reliability chart; scale test result | "Tested on 20 stations and 4 winters it never saw." |
| 2:40–2:55 | Extension worker map of villages at risk tonight; team and repo link | "Frost Alert. Built on AWS by Token Maxxers." |

Record screen at 1080p. Voice-over recorded separately, captions in English, and the Hindi voice note subtitled.

## 7. Writeup outline (README + submission form)

1. Problem with official figures
2. Who it's for and the 6 PM moment
3. How it works (architecture diagram)
4. Where AWS fits (table: service → its job)
5. The model and its measured accuracy (model card)
6. Responsible AI and water-saving design
7. What we'd do next (pilots with farm extension offices, more crops, Punjabi voice when available)
8. AI coding tools used (required by the rules)

## 8. Risks

| Risk | Plan |
| --- | --- |
| A teammate can't join the shared AWS project quickly | They deploy to their own account for testing; final deploy into the shared one |
| Bedrock model access not granted in time | Pre-written Hindi templates from the advice table; agent becomes a Tier 3 cut |
| Open-Meteo rate limit (HTTP 429) | One call per cell per day, spaced; replay data cached in S3 |
| No frost during 17–20 Dec | The demo uses the 16 Jan 2023 replay; live mode shows "green tonight" |
| Agent gives a wrong or unsafe answer | Tools only, Guardrails, a fixed refusal line, tested on 20 sample questions |
| Integration breaks Saturday | Stubs from day 1; integration test script `scripts/e2e.sh` run after every merge |
| Video runs long or is rushed | First cut Saturday night; Sunday only for polish |
| Repo left private | Checklist item: make it public before submitting |

## 9. Sources

Problem: [Down To Earth: Rajasthan mustard](https://www.downtoearth.org.in/agriculture/rain-frost-damage-acres-of-mustard-crop-sown-this-rabi-season-87375) · [Down To Earth: potato frost](https://www.downtoearth.org.in/climate-change/frost-causes-heavy-damage-to-potato-vegetable-crops-in-north-india-87256) · [Indian Parliament answer](https://eparlib.sansad.in/bitstream/123456789/522480/1/22894.pdf) · [PIB: groundwater](https://pib.gov.in/PressReleasePage.aspx?PRID=2206073)

Advice: [Tribune: PAU frost advice](https://www.tribuneindia.com/news/punjab/pau-advises-farmers-to-protect-crops-from-frost) · [IMD Punjab agromet](https://mausam.imd.gov.in/chandigarh/mcdata/agromet_pun.pdf) · [PAU winter crops Package of Practices](https://www.pau.edu/content/ccil/pf/pp_rabi.pdf)

Model: [Gneiting et al. 2005 (EMOS)](https://sites.stat.washington.edu/raftery/Research/PDF/gneiting2005.pdf) · [Rasp & Lerch 2018](https://arxiv.org/abs/1805.09091)

AWS: [Project SCPs and RCPs](https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html) · [Lambda function URL auth](https://docs.aws.amazon.com/lambda/latest/dg/urls-auth.html) · [Polly bilingual voices](https://docs.aws.amazon.com/polly/latest/dg/bilingual-voices.html)

Hackathon: [Winter Hacks](https://www.wemakedevs.org/aws/winter) · [Rules](https://www.wemakedevs.org/aws/winter/rules) · [Environmental Hacks recap](https://www.wemakedevs.org/blogs/environmental-hacks-recap-what-india-built-for-the-planet)

Full plan doc with evidence tables: [Frost Alert: full project plan](https://claude.ai/artifact/4VyMDhDCcWDUJSES8gVhHQ)
