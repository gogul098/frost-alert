# Q5. What you liked about the AWS services

<!-- Draft from what the repository records. Put it in your own words before sending. -->

- **EventBridge Scheduler's time zones.** Our Region is ap-southeast-2 but our farmers live on India time. A schedule
  written as 16:30 `Asia/Kolkata` just runs at 16:30 in India.
- **Step Functions' Map.** A cap on how many areas run at once, retries with backoff, and one failed area that never
  fails the whole night, all in the state machine instead of our code.
- **Amazon Polly's Hindi voice.** The neural voice Kajal reads our checked Hindi text clearly, and caching each clip in
  S3 means a sentence is synthesised once.
- **One SAM template.** When we moved AWS projects, the whole app, its schedules, tables, alarms and permissions came
  back from one file.
- **DynamoDB on demand and Amplify Hosting.** No capacity to plan for a demo, and the site's security headers are set in
  the template.
