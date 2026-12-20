# The demo video

**Watch:** https://www.youtube.com/watch?v=Z2is14Vl9NU (under three minutes, English voiceover in a synthetic voice).

Harpreet is a made-up farmer, and the video says so. The app screens in it are captures of this app, tapped through on a
phone; the evening shown is a labelled replay of the real forecast for Amritsar on 10 January 2026. The figures said in
it are rows in [claims.md](claims.md#the-demo-video).

## Chapters

| Time | Chapter | On screen |
| --- | --- | --- |
| 0:00 | The evening the warning came too late | Harpreet's potato field at dusk; a clear, still night; frost on the leaves; the advisory arrives the next morning and the leaves are black. Then the real record of January 2023 (claims V1 to V3). |
| 0:52 | The same evening, with Frost Alert | The real app: the home page, the evening of 10 Jan 2026 in Amritsar, 87%, red (M11), the Hindi card switched to English, the voice note. He waters lightly before dark. The next morning the station's reading, 3.2 °C, sits beside the call, and he taps whether frost hit his field. |
| 1:41 | How it runs on AWS | One flowchart of three flows: every evening, a farmer opens the app, and next morning. The camera zooms into each step, lights each service as it is named, shows its resource name from [template.yaml](../template.yaml) and what it does, then zooms back out. |
| 2:43 | What it can and can't do | It cannot stop the cold; it gives a farmer the hours to act. |

## What is said

1. Team Token Maxxers presents Frost Alert.
2. Meet Harpreet. He's made up, but farmers across Punjab know his story.
3. One January evening the sky was clear and still. No warning had reached him.
4. Overnight, the air over his potatoes dropped towards freezing, and frost settled on the leaves.
5. The advisory came the next morning. By then the leaves had turned black.
6. Weeks of work and money were gone in one night.
7. This part is real. In January 2023, frost hit Punjab's potato belt from the 16th. The university's caution came on the 19th, and farmers reported losing up to 80% of late-sown crops. (V1 to V3)
8. Now play that same evening again, this time with Frost Alert.
9. At 4:30 in the afternoon, his phone shows tonight's chance of frost, hours before dark. (V4)
10. It tells him one thing to do, and reads it aloud in Hindi.
11. So before dark he opens the water for a light irrigation. Wet soil holds on to the day's heat.
12. The cold comes anyway. This time, his field is ready for it.
13. Next morning, the app puts the weather station's reading beside its own call, right or wrong.
14. And Harpreet taps whether frost touched his field, so the alert can learn his area.
15. Here's how it all runs on AWS, in three flows.
16. Every evening at 4:30, EventBridge Scheduler starts Step Functions, which runs the same steps for every area.
17. A Lambda function gets the area's forecast, applies the model kept in S3, and saves tonight's frost chance in DynamoDB.
18. A second Lambda picks the action and checks the Hindi text, and Amazon Polly turns it into a voice note, stored in S3.
19. When a farmer opens the app, Amplify serves it, and API Gateway passes each request to a Lambda that reads the call.
20. Next morning, the scheduler runs a Lambda that reads each station's official report and writes it beside the call.
21. CloudFormation builds it all from one template, IAM limits each part's access, and CloudWatch and X-Ray watch every run.
22. Frost Alert can't stop the cold. It gives a farmer the hours to act.
23. Next winter, Harpreet's evening can start with a warning. That is Frost Alert.

## How it was made

The animation and its voiceover were made with Claude in the Claude app (see the README, "How it was built"). The app
screens were captured from this repository's web app built with its static demo data, at a phone's width, with the
same taps a farmer would make.
