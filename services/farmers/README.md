# Farmers service · Person 1

Sign-up, farmer profiles, growth stage, and the Farm Assistant voice assistant.

- **Stack:** `frost-farmers` (AWS SAM, Python 3.12)
- **AWS:** Lambda function URL (IAM), DynamoDB `farmers` (+ `byCell` index), Strands Agents on Bedrock, Bedrock Guardrails
- **Endpoints:** `POST /v1/farmers`, `GET /v1/farmers?cell=`, `GET /v1/farmers/{id}`, `GET /v1/cells`, `POST /v1/ask` (see [CONTRACTS](../../docs/CONTRACTS.md))
- **Tasks:** [WORK_SPLIT · Person 1](../../docs/WORK_SPLIT.md#person-1-farmers-service--farm-assistant-agent)

Planned layout:

```
template.yaml
src/handler.py        routes
src/stage.py          growth stage from sowing date
agent/                Strands agent, tools, test questions
tests/
```
