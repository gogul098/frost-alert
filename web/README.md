# Web app, BFF and damage log · Person 4

The farmer's app, the extension worker map, the damage log and the only public endpoint.

- **Stack:** Amplify Hosting (React + Vite + TypeScript PWA) + `frost-web` (AWS SAM, Python 3.12 BFF)
- **AWS:** Amplify, Lambda (public function URL, CORS from the Amplify domain only), Amazon Location Service, S3 (photos), DynamoDB `damage`, SSM Parameter Store (VAPID keys)
- **Endpoints:** see the BFF table in [CONTRACTS](../../docs/CONTRACTS.md)
- **Tasks:** [WORK_SPLIT · Person 4](../../docs/WORK_SPLIT.md#person-4-web-app-bff-damage-log-video)

Screens: sign-up (map picker) · tonight's card (band, chance, action, audio, 3 nights) · ask by voice · damage log · extension worker map · accuracy · replay button.
