# Common build steps

> Early plan, kept as written for the record. What was built differs in places: see the [README](../../README.md) and [BUILD_PLAN](BUILD_PLAN.md).

The AWS groundwork every service needs, whatever it does. Follow it top to bottom once per person. Region for everything: **ap-southeast-2** (the shared project's selected Region). The account is on the **free plan**: Lambda, DynamoDB, S3, EventBridge Scheduler, Step Functions, Bedrock, Polly, Location Service, Amplify, SNS, SES and SSM are allowed; **Transcribe is not**.

## 0. One-time setup on your laptop (30 min)

1. Accept the AWS project invite (AWS Settings email) and the GitHub repo invite.
2. Install: AWS CLI v2, AWS SAM CLI, Python 3.12, Node.js 20+, git.
3. Sign in and set the Region:
   ```bash
   aws login
   aws configure set region ap-southeast-2
   aws sts get-caller-identity
   ```
4. Clone and branch:
   ```bash
   git clone git@github.com:gogul098/frost-alert.git   # moved from Sasivisvan/frost-alert on 20 Dec
   cd frost-alert
   git checkout -b p1/setup   # p1, p2, p3 or p4 = your person number
   ```

## 1. A service = one SAM stack

Each folder under `services/` (and `web/bff`) is its own stack:

```
services/<name>/
  template.yaml     infrastructure (tables, buckets, functions)
  src/handler.py    code
  src/requirements.txt
  tests/
```

Minimal `template.yaml` with the common pieces (copy and trim):

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: frost-<name>

Globals:
  Function:
    Runtime: python3.12
    Timeout: 15
    MemorySize: 256
    Tracing: Active            # X-Ray
    Environment:
      Variables:
        LOG_LEVEL: INFO

Parameters:
  OtherServiceUrl:            # another stack's function URL, passed in at deploy
    Type: String
    Default: ''

Resources:
  # DynamoDB table, on-demand
  ItemsTable:
    Type: AWS::DynamoDB::Table
    Properties:
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - { AttributeName: pk, AttributeType: S }
        - { AttributeName: sk, AttributeType: S }
      KeySchema:
        - { AttributeName: pk, KeyType: HASH }
        - { AttributeName: sk, KeyType: RANGE }

  # Private S3 bucket
  FilesBucket:
    Type: AWS::S3::Bucket
    Properties:
      PublicAccessBlockConfiguration:
        BlockPublicAcls: true
        BlockPublicPolicy: true
        IgnorePublicAcls: true
        RestrictPublicBuckets: true

  # Lambda with an IAM-protected function URL
  ApiFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: src/
      Handler: handler.handler
      ReservedConcurrentExecutions: 10
      Environment:
        Variables:
          TABLE: !Ref ItemsTable
          BUCKET: !Ref FilesBucket
          OTHER_URL: !Ref OtherServiceUrl
      Policies:
        - DynamoDBCrudPolicy: { TableName: !Ref ItemsTable }
        - S3CrudPolicy: { BucketName: !Ref FilesBucket }
      FunctionUrlConfig:
        AuthType: AWS_IAM      # the public BFF uses NONE plus a Cors block
      Events:
        Nightly:               # delete if the service has no schedule
          Type: ScheduleV2
          Properties:
            ScheduleExpression: cron(30 16 * * ? *)
            ScheduleExpressionTimezone: Asia/Kolkata

Outputs:
  FunctionUrl:
    Value: !GetAtt ApiFunctionUrl.FunctionUrl
  TableName:
    Value: !Ref ItemsTable
```

Deploy (first time asks questions; answer `Y` to saving config):

```bash
cd services/<name>
sam build
sam deploy --guided --stack-name frost-<name> --region ap-southeast-2
```

After that: `sam build && sam deploy`. Logs: `sam logs --stack-name frost-<name> --tail`. Post the `FunctionUrl` output in the team chat.

## 2. DynamoDB from Python

```python
import os, boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table(os.environ["TABLE"])

table.put_item(Item={"pk": "FARMER#f_01", "sk": "PROFILE", "crop": "potato"})
item = table.get_item(Key={"pk": "FARMER#f_01", "sk": "PROFILE"}).get("Item")
rows = table.query(KeyConditionExpression=Key("pk").eq("CELL#31.00_75.50"))["Items"]
```

- Numbers come back as `Decimal`; convert before `json.dumps` (`default=float`).
- Need lookup by another field? Add a global secondary index (GSI) in the template and pass `IndexName=` to `query`.
- Never `scan` in a request path.

## 3. A Lambda handler for a function URL

```python
import json

def handler(event, context):
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]
    params = event.get("queryStringParameters") or {}
    body = json.loads(event["body"]) if event.get("body") else {}

    if method == "GET" and path == "/v1/ping":
        return reply(200, {"ok": True})
    return reply(404, {"error": {"code": "NOT_FOUND", "message": path}})

def reply(status, data):
    return {"statusCode": status,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(data, default=float)}
```

## 4. Calling another service (signed with IAM)

The caller needs permission in its template:

```yaml
      Policies:
        - Statement:
            - Effect: Allow
              Action: lambda:InvokeFunctionUrl
              Resource: '*'      # tighten to the other function's ARN once known
```

Python (no extra libraries; botocore ships with Lambda):

```python
import json, os, urllib.request, boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

_session = boto3.Session()

def call_service(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = AWSRequest(method=method, url=url, data=data,
                     headers={"Content-Type": "application/json"})
    SigV4Auth(_session.get_credentials(), "lambda", _session.region_name).add_auth(req)
    http = urllib.request.Request(url, data=data, headers=dict(req.headers), method=method)
    with urllib.request.urlopen(http, timeout=10) as resp:
        return json.loads(resp.read())
```

Test from your laptop: `pip install awscurl`, then `awscurl --service lambda --region ap-southeast-2 "<FunctionUrl>v1/ping"`.

## 5. S3 files and signed links

```python
s3 = boto3.client("s3")
s3.put_object(Bucket=os.environ["BUCKET"], Key="audio/x.mp3", Body=audio_bytes, ContentType="audio/mpeg")
download = s3.generate_presigned_url("get_object", Params={"Bucket": B, "Key": "audio/x.mp3"}, ExpiresIn=3600)
upload = s3.generate_presigned_url("put_object", Params={"Bucket": B, "Key": "photos/p.jpg", "ContentType": "image/jpeg"}, ExpiresIn=600)
```

The browser `PUT`s to `upload` with the same `Content-Type`. Add a CORS rule on the bucket if the browser uploads directly.

## 6. Bedrock (AI text)

1. In the console: Amazon Bedrock → Model access → request one small Claude model (ap-southeast-2). It needs to be approved before code works.
2. Find the ID to use: `aws bedrock list-inference-profiles --region ap-southeast-2` (or `list-foundation-models`).
3. Template policy: `Action: bedrock:InvokeModel`, `Resource: '*'`.
4. Call it:
   ```python
   br = boto3.client("bedrock-runtime")
   resp = br.converse(
       modelId=os.environ["MODEL_ID"],
       system=[{"text": "Reword only. Do not add advice."}],
       messages=[{"role": "user", "content": [{"text": prompt}]}],
       inferenceConfig={"maxTokens": 300, "temperature": 0.2},
       # guardrailConfig={"guardrailIdentifier": GID, "guardrailVersion": "1"},
   )
   text = resp["output"]["message"]["content"][0]["text"]
   ```
5. Cache results (S3 or DynamoDB) by input; don't call Bedrock per user per night.

## 7. Polly (voice)

```python
polly = boto3.client("polly")
audio = polly.synthesize_speech(Text=text, VoiceId="Kajal", Engine="neural",
                                LanguageCode="hi-IN", OutputFormat="mp3")["AudioStream"].read()
```

If `Kajal` with `neural` errors in the Region, use `VoiceId="Aditi", Engine="standard"`. Template policy: `polly:SynthesizeSpeech`. Polly has no Punjabi voice.

## 8. Settings and keys

- Non-secret settings (other service URLs, model ID): template `Parameters` → environment variables.
- Keys (for example Web Push VAPID): SSM Parameter Store `SecureString`, read once per cold start with `ssm.get_parameter(Name=..., WithDecryption=True)`.
- **Never** commit keys. `.env` files are gitignored.

## 9. Step Functions (when a job fans out)

Add `AWS::Serverless::StateMachine` with `DefinitionUri: statemachine/flow.asl.json`, and a `Map` state over the list of items, with `Retry` on each task. Start it from Lambda with `stepfunctions.start_execution(stateMachineArn=..., input=json.dumps(...))`. Watch runs live in the console: it's a good shot for the demo video.

## 10. Web app on Amplify Hosting

1. Console → AWS Amplify → Create new app → GitHub → `frost-alert`, branch `main`.
2. Monorepo: app root `web`. Build command `npm ci && npm run build`, output directory `dist`.
3. Environment variable `VITE_BFF_URL` = the BFF function URL. Each push to `main` redeploys.

## 11. Logs, tracing and cost

- Logs: CloudWatch → Log groups → `/aws/lambda/frost-...` (or `sam logs --tail`).
- Tracing: `Tracing: Active` already in Globals; see CloudWatch → X-Ray traces → Trace map.
- Cost: set a budget in the AWS Billing and Cost Management console (Budgets → $20 alert). Spend limits live in AWS Settings, owner only. The project has about **$120** of credits left.
- Sudden "Access Denied" on something that worked before → check the spend limit in AWS Settings → Billing.

## 12. Before every push

```bash
ruff check services/ && pytest -q services/<name>
```

Open a PR from your `pN/...` branch into `main`; one teammate reviews.

## 13. After the hackathon

Delete stacks to stop any cost: `sam delete --stack-name frost-<name>`. Empty S3 buckets first if the delete fails. Remove the Amplify app in the console.
