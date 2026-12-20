# Frost Alert: writeup

Winter Hacks 2026 (WeMakeDevs × AWS Builder Center), team **Token Maxxers**.
Code: https://github.com/gogul098/frost-alert · Live app, no login: https://main.dub4s7atuds5q.amplifyapp.com ·
Demo video: https://www.youtube.com/watch?v=Z2is14Vl9NU

## The problem

On a clear, still winter night the air near the ground can fall to freezing, and frost blackens potato and mustard
leaves in Punjab, Haryana and north Rajasthan. Advisories exist, but they tend to reach a farmer late and in general
terms, and nobody checks the next morning whether they were right. A farmer has to decide before dark, so the useful
warning is one that arrives in the afternoon, says how likely frost is tonight, and names one thing to do.

## What we built

- **One call at dusk.** At 16:30 India time a nightly run gives every area tonight's frost risk as a chance, and one
  action from a fixed table: green, nothing to do; amber, cover and check; red, move the next planned watering to this
  evening and keep it light. The farmer reads it on a card or hears it as a short Hindi voice note.
- **Scored every morning.** Code reads each weather station's official 08:30 report and writes the night's minimum
  beside the call, in public, right or wrong.
- **The wall.** Every call the model would have made on 6,780 evenings at 20 weather stations over four winters,
  misses included. <!-- M1 --> Over those winters it caught 145 of 248 cold nights, with 335 false alarms. <!-- M4 -->
  When it said red, the station went cold 44 times in 81. <!-- M6 -->
- **The code decides, not a language model.** The chance is a regression model (EMOS) fitted offline; the action is a
  fixed rule; the words are hand-written templates; every number is checked by code before it is voiced.
- **Built and switched off until proven:** a card that opens with no signal, a push at dusk, learning from farmers'
  morning answers, and an Android app built by GitHub Actions. Each has its own switch and none changes a call.

## Where AWS fits

The whole app is one CloudFormation (SAM) stack in ap-southeast-2.

| Service | Its job |
| --- | --- |
| EventBridge Scheduler | Starts the 16:30 run, closes last night at 07:30, reads the stations at 09:30 and 11:00 |
| Step Functions | `frost-nightly`: plans the night, then scores, picks the action and voices each area |
| Lambda | Scores each area and reads the station; picks the action and makes the voice note; serves the public API |
| DynamoDB | Each evening's call and next morning's reading, farmers, morning answers, run records |
| Amazon Polly | Speaks the note in Hindi (Kajal, neural) |
| S3 | Model files and the cached voice clips |
| API Gateway | The one public HTTP API, throttled |
| Amplify Hosting | The web app, the wall and score files, the voice clips |
| CloudWatch, X-Ray | Logs, an alarm when a nightly run fails, and traces |
| IAM | The functions' role: named actions on named resources only |

KMS signs the dusk push, which is switched off. Bedrock is not used.

## What fought back

- **The archive's minimum was not the official reading.** A free station archive and the stations' own 08:30
  reports disagreed on which nights were cold, so we re-fitted the model on the official reading, though our score fell.
- **Our own correction step failed its test.** It helped on past winters but caught none of this December's cold
  mornings, under a switch-off rule written before the test, so it is off.

## Security

The API is public with no login, so every input is checked at the edge, sign-ups and replays are capped, farmer IDs are
made only by the server, and the stack configures the site to send a strict Content Security Policy. [SECURITY.md](../SECURITY.md) lists each
attack, what stops it, and the test that checks it.

## Limits

It measures air at station height, not frost on the leaf. One call covers a square of about 25 km. It misses cold
nights, and red runs high. Nobody has used it through a season, there is no result about real farmers yet, and the
Hindi lines have not been read by a native speaker. The README's "Limits" section has the figures.

## The demo video

https://www.youtube.com/watch?v=Z2is14Vl9NU

- **0:00 The evening the warning came too late.** Harpreet, a made-up farmer, loses his potato leaves to frost
  because the advisory reaches him the next morning. The facts on screen come from real reports of past frost losses.
- **0:52 The same evening, with Frost Alert.** The real app, tapped through on a phone (a labelled replay): the home
  page, the evening of 10 January 2026 in Amritsar (87%, red), the Hindi card switched to English, and the next
  morning's station reading (3.2 °C, caught) beside the call, where he answers "Did frost hit your field?". <!-- M11 -->
- **1:41 How it runs on AWS.** One flowchart of the three flows: every evening, a farmer opens the app, and next
  morning. The camera zooms into each step in turn, lights each service as it is named, and shows a card with the
  service, its resource name from the template and what it does, then zooms back out to the whole chart.
- **2:43 What it can and can't do.**

## AI tools

Claude Code, with Claude models, wrote most of the code, tests and documentation, under the team's direction. Claude,
in the Claude app, reviewed the repository and wrote several features, the security hardening and their tests (committed
under Gogulakrishnan's name, who directed that work), drew the design mockups, and made the demo video's animation and synthetic English
voiceover. The README's "How it was built" section has the detail and the timeline.
