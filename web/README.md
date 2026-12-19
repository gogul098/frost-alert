# Web app and public API · Person 4

The farmer's app, the winter test and the only public endpoint.

- **Stack:** Amplify Hosting (React + Vite + TypeScript) for [`app/`](app), and the public API [`api/`](api) (Lambda `frost-api` behind API Gateway), both in the one `frost-alert` stack ([template.yaml](../template.yaml))
- **AWS:** Amplify Hosting (the app, the static wall and score files, the voice clips), API Gateway HTTP API (throttled), Lambda `frost-api`, DynamoDB
- **Endpoints:** see the public API table in [CONTRACTS](../docs/CONTRACTS.md)
- **Tasks:** [WORK_SPLIT · Person 4](../docs/WORK_SPLIT.md#person-4-web-app-bff-damage-log-video)
- **Not built:** the damage log, the extension worker map (Amazon Location Service), ask by voice and web push from the first plan.
- **Added on 19 Dec:** the look in [`docs/design/app`](../docs/design/app) (tokens in `app/src/index.css`, transitions in `app/src/components/FarmTransition.tsx`), and the Android shell in [`android/`](../android). `VITE_APK_URL` at build time shows "Get the Android app".
- **Added on 19 Dec, off by default (this replaces "web push" in the line above):** the card with no signal (service worker, [`app/public/sw.js`](app/public/sw.js)) and the dusk push (`GET /v1/push/key`, `POST /v1/push/subscribe`, `POST /v1/push/unsubscribe`; template parameter `PushAlerts`). The push button appears only when the API says push is on.

Screens: tonight's card (band, chance, action, Hindi voice note) · a past night with the station's reading next morning · the winter test and the wall · set up · how it works.
