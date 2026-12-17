# Advisory service · Person 3

Turns tonight's risk into one action per farmer, worded in simple Hindi and spoken by Polly.

- **Stack:** `frost-advisory` (AWS SAM, Python 3.12)
- **AWS:** Lambda function URL (IAM), Step Functions (Map over farmers), Bedrock + Guardrails, Polly (`hi-IN`, Aditi or Kajal), S3 audio cache, DynamoDB `alerts`
- **Endpoints:** `POST /v1/risk-ready`, `GET /v1/alerts`, `GET /v1/advice` (see [CONTRACTS](../../docs/CONTRACTS.md))
- **Tasks:** [WORK_SPLIT · Person 3](../../docs/WORK_SPLIT.md#person-3-advisory-service--voice)

Rules that must hold:

1. Advice comes only from `advice_table.csv` (PAU / IMD sources). Bedrock rewords and translates, nothing else.
2. No pesticide names or doses, ever (Guardrail + test prompts).
3. Water-saving: red = move the next watering to this evening; amber = cover and check; skip if rain or a cloudy night is forecast; wheat = no alert.
4. Text and audio are cached by message type, not generated per farmer.
