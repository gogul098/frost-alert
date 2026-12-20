# Q3. The team leader's contributions

I led team Token Maxxers, and everything below is the team's work, built together. My part was to keep us pointed at one
farmer's one decision before dark, and to make sure every member's work reached the finished app. We used Claude as an
AI coding assistant throughout, under our direction.

**The product and its rules.** We chose one problem: a potato or mustard farmer who has to decide before dark whether
tonight will freeze. We wrote down what the app may and may not say before building it: code decides the chance and the
action, every number in a message is checked by code, a replay is always labelled, and every number we say has a row in
a claims register with the command that prints it.

**The build.** The team built one AWS SAM stack: EventBridge Scheduler, Step Functions, Lambda functions,
DynamoDB, S3, Amazon Polly, API Gateway and Amplify Hosting. We fitted the model on the stations' official readings and
tested it on towns and winters it never saw. Then came the features: a card that works with no signal, learning from
farmers' morning answers (off until real answers exist), a home page with an Android app, and a new look.

**Honesty and security.** We show every call, not the best one, misses and false alarms included. When our own
correction step failed its test, we switched it off and said so. Before submitting, the team had the API, the template
and the site reviewed and attacked on a local copy, never the live site, and fixed what was found.

**The submission.** The writeup, these answers and the demo video, made as a team.
