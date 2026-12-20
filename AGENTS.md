# Engineering standard for Frost Alert

For any coding agent or person changing this repository. Each rule is short, checkable, and has a reason.
Run commands from the repo root unless a path says otherwise. If a rule and a request disagree, stop and say so.

## 1. Orient first

- Read `README.md`, `docs/CONTRACTS.md`, `docs/claims.md` and the README of the package you touch before editing.
  Reason: the contracts and the claims are binding, and a change that ignores them breaks other people's work.
- Do not guess a command. The ones in this file exist; the rest are listed in `scripts/README.md`.
  Reason: a wrong command in a handoff costs the next person an hour.

## 2. Where things go

| Path | Holds |
| --- | --- |
| `template.yaml`, `statemachine/` | The one SAM stack (`frost-alert`) and the nightly state machine |
| `shared/frostkit/` | Shared plumbing: tables, clock, runs, HTTP, limits (see its README) |
| `services/farmers`, `services/forecast`, `services/advisory` | The three packages; each has a `README.md` and `tests/` |
| `services/forecast/model/`, `services/forecast/training/` | The fitted model files; the offline fit and `report.py` |
| `web/api/`, `web/app/` | The public API Lambda; the React app |
| `contracts/` | Sample payloads, also the test fixtures |
| `scripts/` | Build, deploy, seed, export, end-to-end; listed in `scripts/README.md` |
| `docs/` | `CONTRACTS.md`, `claims.md`, `design-system.md`, images in `docs/img/` |

- New code goes in the package that owns the behaviour; shared code goes in `shared/frostkit/` only when two packages use it.
  Reason: the packages talk through Python calls and Step Functions JSON, not through each other's internals.
- Import frostkit modules, not names: `from frostkit import db, clock`. Reason: tests patch the module.
- Generated files are not committed: `web/app/public/data/`, `web/app/public/audio/`, `.build/`, `.aws-sam/`.
  Reason: `scripts/export_static.py` and `scripts/build.sh` rebuild them, and stale copies lie.

## 3. Infrastructure: one stack, `template.yaml`

- Everything AWS lives in the one stack `frost-alert`. Resource names start with `frost-` (`frost-api`, `frost-nightly`).
  Reason: one name pattern lets anyone find and clean up what this project made.
- Region is `ap-southeast-2` only. Schedules use `Asia/Kolkata`. Reason: the AWS project is pinned to one Region.
- The account allows 10 Lambda executions in total. Do not add reserved concurrency; keep the state machine Map at
  `MaxConcurrency` 3 and the API throttle at 5 requests a second, burst 5. Reason: the public API and the nightly run
  share those 10, and a burst that starves the run fails the evening call.
- Every Lambda gets a log group with `RetentionInDays` set, a `Timeout`, and its own `LoggingConfig`. Reason: unbounded
  logs cost money and a missing timeout hides a hang.
- Every retried call has a limit (`MaximumRetryAttempts`, Step Functions `Retry` with `MaxAttempts`, backoff and jitter).
  Reason: unbounded retries turn one failure into a bill.
- New permissions are named actions on named resources. `Resource: "*"` only where the service requires it (today:
  `polly:SynthesizeSpeech`, X-Ray), with a comment saying why. Reason: least privilege is checked by reading the role.
- No secrets in the repo, the template defaults, scripts, tests or images. Pass them at deploy time (for example
  `FROST_VOLUNTEER_CODES` through `scripts/deploy_stack.sh`) or keep them in SSM. Reason: the history is permanent.
- Parameters have a `Description` and a safe default; behaviour that can be switched off is a parameter, off by default
  when it spends money or touches people. Reason: a reader can see what is armed.
- Add an alarm for any new failure that would otherwise be silent (see `NightlyFailedAlarm`). Reason: the nightly run
  has no human watching it.
- Buckets stay private and encrypted; tables stay on-demand. Reason: the cheapest safe defaults.
- Never deploy between 16:15 and 16:45 IST (the 16:30 run). `scripts/deploy_stack.sh` refuses; do not override with
  `FROST_FORCE_DEPLOY` without the owner's word. Reason: a deploy mid-run can break that night's call.
- Deploy only through the scripts. AWS scripts read `.aws-profile` (git-ignored) to pick the AWS project; an
  `AWS_PROFILE` in the shell wins. Never print, copy or commit credentials. Reason: the scripts encode the one deploy
  path that works in this account.
- Do not delete a stack, a bucket or data without the owner's explicit instruction. Reason: some of it is the record.

## 4. Tests and checks

| Check | Command |
| --- | --- |
| Python tests (no network) | `.venv/bin/pytest -q` |
| Python lint | `.venv/bin/ruff check .` |
| Web tests | `(cd web/app && npm test)` |
| Web lint and build | `(cd web/app && npm run lint && npm run build)` |
| Template | `cfn-lint template.yaml` and `sam validate --lint --template-file template.yaml` |
| State machine parses | `python -m json.tool statemachine/nightly.asl.json > /dev/null` |
| Scripts parse | `for f in scripts/*.sh; do bash -n "$f"; done` |
| Bundle builds | `scripts/build.sh` |
| End to end | `scripts/e2e.sh local`; after a deploy `scripts/e2e.sh aws` |
| Model numbers | `cd services/forecast/training && .venv/bin/python report.py` |

- The CI workflow `.github/workflows/ci.yml` runs Python tests and lint, web tests and build, `cfn-lint`, `sam validate`, the state machine and script parse checks and the bundle build on every push. Keep it
  green; do not skip or weaken a check to make it pass. Reason: green CI is the claim that the repo works.
- Every behaviour change has a test that fails without it. Tests use moto and fakes, never real AWS or the network
  (the `network` marker is excluded by default). Reason: tests must run anywhere.
- Template or state-machine changes that carry a property worth keeping (a throttle, a private bucket, a retry limit)
  get an assertion in `shared/tests/test_template.py`. Reason: the property then survives the next edit.
- Test files are named for what they prove (`test_abuse.py`, `test_check.py`), not for the date or the person.
- Do not mark a test skipped, xfail or delete it to get green. If a test is wrong, fix it in its own commit and say why.

## 5. The claims register

- No number, count, percentage, duration or date of a result appears anywhere (README, app, docs, commit message,
  video text) unless `docs/claims.md` has its row and the command that prints it. Reason: every figure must be
  reproducible by a stranger.
- Add the row first, with the sentence as it may be said, the number, the exact command and the source file. Then use it.
- Model numbers come from `report.py` labels, never typed from memory. Measured platform numbers carry the date read;
  re-measure after the stack moves or the model is refitted.
- Never say anything on the "Never say" and "Do not say" lists in `docs/claims.md`. If a change would make one of those
  sentences true, update the register in the same commit.
- A figure that changes everywhere it appears changes in one commit. Search for the old value (`git grep -n "<old>"`).

## 6. Honesty rules

- Anything replayed, simulated, seeded or typed in by a person is labelled as such where it is shown (`replay`,
  `demo`, `visitor`, `relayed`). Never present a replay as live, or a demo farmer as a real one.
- Never stage a result, backfill a record, or write an outcome by hand without `observedSource: typed` or an equivalent
  label. Reason: the record is only worth something if it is untouched.
- State limits next to the claim, in the same plain words (probability not guarantee; air at station height, not frost on
  the crop; about 25 km squares).
- The language-model boundary: code decides the chance and the action; wording comes from checked templates. Do not add
  a model call that changes a number, an action or a decision. Bedrock is not used in this project.
- Do not describe a feature that is not switched on. If it is off, the doc says off.

## 7. Wording, Hindi and the interface

- Plain English, short sentences, concrete nouns. Say "the station's official 08:30 reading", not jargon. No hype words,
  no emoji, no exclamation marks.
- Use the product's own terms as in `docs/design-system.md` (green, amber, red; "area", not "cell", on screen).
- Hindi strings live in `web/app/src/lib/strings.ts` and the advisory templates. Treat them as unproofread until a
  native speaker signs off; never machine-translate new action text, and never change an action word or its opposite
  without the check in `services/advisory/advisory/check.py` passing.
- Every number in a message is checked by code before it is voiced. Do not bypass the check.
- Colour is never the only signal: keep the icon and the word with every band.

## 8. Security and abuse limits

- The public API is unauthenticated. Keep the caps in `docs/CONTRACTS.md` ("Abuse limits") and their tests in
  `web/api/tests/test_abuse.py`. A new public route gets a cap, input validation and a test before it ships.
- Validate every input at the edge; reject control characters and oversize bodies; return the standard error body.
- Public responses show only curated place names (`sources.area_names`); never echo visitor-typed text publicly.
- No personal data beyond what sign-up already stores (optional name, village, position, crop, sowing date). No phone
  numbers or email addresses in any table, log or file.
- Log events with `frostkit.log`, never request bodies or codes.

## 9. Commits and history

- Small logical commits: one change and its tests and docs together. Imperative subject, 72 characters or fewer
  ("Cap sign-ups per address"), a body saying what changed and why when it is not obvious.
- Commits carry a team member's name and account: Sasivisvan C or Gogulakrishnan. Commit only work you directed and
  read. Reason: each of us answers for what is under our name.
- AI help is recorded in the README's "How it was built" section and in `CONTRIBUTIONS.md`, not in commit trailers.
  Keep both true when an AI tool writes something new. Reason: the team decided to record it there, in one place.
- Never rewrite published history: no force-push, no rebase of pushed commits, no amended pushed commits, no
  back-dated commits. Fix mistakes with a new commit. Reason: the history is the record of when and by whom work was done.
  The one exception was made on 20 Dec 2026, by the team's decision: every commit was put under a team member's name and
  the AI co-author trailers were removed; dates, contents and messages were otherwise kept. Do not do it again.
- Never commit secrets, `.env`, `.aws-profile`, `samconfig.toml`, credentials, personal data, or generated data and
  builds (see section 2). `.context` and `CLAUDE.md` are private and stay out of git.
- Do not push, deploy, or change repository settings unless the task says to.

## 10. README and documentation upkeep

- Every path and link in `README.md` must exist and open. Before you finish a doc change, check each relative link
  with `ls`, and each image path under `docs/img/`.
- Every figure in `README.md` has a `<!-- claims.md row -->` comment. Do not remove them.
- `TODO(team)` markers belong to people; leave them unless the task is to fill one with a real value.
- Describe what is built and running now. Remove or correct a sentence the moment it stops being true.
- Documentation that must change with code:

| If you change | Also update |
| --- | --- |
| A payload, route, step input or output | `docs/CONTRACTS.md` and the sample in `contracts/` (fields may be added, never renamed or removed) |
| A model number, threshold or the fit | `services/forecast/MODEL_CARD.md`, `docs/claims.md`, then `README.md` |
| A script | `scripts/README.md` |
| A shared module | `shared/frostkit/README.md` |
| A package's behaviour | that package's `README.md` |
| An abuse cap | `docs/CONTRACTS.md` "Abuse limits" and `docs/claims.md` P16 |
| The deployed addresses | `README.md` and the claims rows that name them |

## 11. Definition of done

**Code change**
- [ ] Test added or changed; `.venv/bin/pytest -q` and `.venv/bin/ruff check .` pass; web changes pass `npm test`, lint and build.
- [ ] No new network call in tests; no secret, no generated file in the diff (`git status`).
- [ ] Contracts, package README and claims updated if touched (section 10).
- [ ] Wording and labels follow sections 6 and 7.

**Infrastructure change**
- [ ] `cfn-lint template.yaml` and `sam validate --lint --template-file template.yaml` pass; state machine JSON parses.
- [ ] Section 3 rules hold: `frost-` name, least privilege, timeout, retry limit, log retention, concurrency budget.
- [ ] An assertion in `shared/tests/test_template.py` for any property worth keeping.
- [ ] `docs/claims.md` platform rows (for example P1, P2, P3, P6) still read true; update the resource count if it moved.

**Number or claim change**
- [ ] Row in `docs/claims.md` with the command; the command was run and printed the number.
- [ ] Every place the old number appears is updated in the same commit.
- [ ] No sentence on a "Never say" list became true.

**Documentation change**
- [ ] Every link and image path exists. Figures cite their row. No claim about something not running.
- [ ] Plain English; no hype; labels for replays and demos kept.

**Deploy** (only when asked)
- [ ] Not within 16:15 to 16:45 IST. `.aws-profile` points at the intended AWS project (`aws sts get-caller-identity`).
- [ ] Tests, lint and `cfn-lint` pass first. `scripts/deploy_all.sh` (or `scripts/deploy_stack.sh` alone for a template change).
- [ ] `scripts/e2e.sh aws` passes (11 checks); `scripts/schedules.sh status` shows what you expect.
- [ ] Re-measure and re-date any measured claim row you affected.

## 12. Handing off and reporting

- Report what you ran and what it printed, not what you expect. Quote the test count and the command.
- Separate three lists: done and verified, done but not verified (say why), not done. Never write "should work".
- Say what you could not check (no network, no AWS access, no native speaker) and who can.
- Name every file you changed and every command that changes state (deploys, schedule switches, data deletes).
- If you found a problem outside your task, report it; do not fix it silently inside an unrelated commit.
- Leave the tree clean: no stray scratch files, no half-edited docs, no failing test left for someone else.
