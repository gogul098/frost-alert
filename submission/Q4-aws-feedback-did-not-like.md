# Q4. What you did not like about the AWS services

<!-- Draft from what the repository records. Put it in your own words before sending. -->

- **CloudFormation could not use our `aws login` session.** We had to make an S3 bucket for SAM's packages and a
  CloudFormation service role by hand before the first deploy (README, "Run it yourself"). A clear message saying which
  credential type was refused would have saved time.
- **A small Lambda concurrency limit.** The project allows ten Lambda executions at once, shared by the public API and
  the nightly run, so we capped the Map at three areas and throttled the API to protect the evening call. <!-- P2, P3, P6 -->
- **SAM and lists inside `Fn::If`.** An allowed-origins list wrapped in one `!If` would not deploy; it had to become one
  `!If` per address.
- **Bedrock was switched off for our project**, so we could not try a language model even for wording. In the end we did
  not need one.
- **We moved AWS projects mid-event** and had to redeploy and re-measure; the stack came back from the one template.
