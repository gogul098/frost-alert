# Q2. How did you use AWS?

The whole app is one AWS SAM stack, `frost-alert`, in [template.yaml](../template.yaml). It runs as three flows.

**Every evening at 4:30 pm India time.** EventBridge Scheduler starts the Step Functions state machine `frost-nightly`.
It loads the areas, closes last night, then runs a Map over the areas, at most three at a time. For each area a Lambda
function (`frost-forecast-steps`) fetches the forecast, applies the model whose files are kept in S3, and saves
tonight's chance in DynamoDB. A second Lambda (`frost-advisory-steps`) picks the action from a fixed table, checks every
number in the Hindi text, and Amazon Polly (the neural Hindi voice Kajal) speaks it; the clip is stored in S3 and made
once. One failed area never fails the run.

**When a farmer opens the app.** Amplify Hosting serves the React web app. API Gateway (an HTTP API, throttled) passes
each request to the `frost-api` Lambda, which reads the call from DynamoDB and signs a link to the voice clip.

**Next morning.** EventBridge Scheduler closes last night at 07:30 and reads the stations at 09:30 and 11:00. A Lambda
reads each station's official 08:30 report and writes it beside the call.

**Around it.** CloudFormation builds it all from the one template. IAM grants named actions on named resources.
CloudWatch keeps each function's logs and raises an alarm when a nightly run fails, and X-Ray traces every run.

No language model decides anything: the chance is a statistical model in plain Python, the action comes from a fixed
table, and the words come from hand-checked templates. Built and switched off until proven: the dusk push (signed in
AWS KMS) and the monthly job that learns from farmers' answers.
