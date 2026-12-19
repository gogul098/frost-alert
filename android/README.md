# Android app

The Android app is a thin shell (a Trusted Web Activity) that opens the Frost Alert web app full screen in the
phone's own Chrome. Every screen, the card with no signal and the dusk push are the web app's; there is no app
code here. Because it is the real Chrome, a web push and a later Google sign-in work as they do on the website.

**Built on GitHub, not on a laptop and not on AWS.** The workflow [`apk.yml`](../.github/workflows/apk.yml):

- runs on every push that touches `android/`, and by hand from the Actions tab ("apk" → "Run workflow");
- attaches the APK to the run (Actions → the run → Artifacts);
- on a tag like `v0.1.0` also attaches it to a GitHub Release as `frost-alert.apk`. The download link is then
  `https://github.com/<owner>/<repo>/releases/latest/download/frost-alert.apk` (the repository must be public).

To show "Get the Android app" on the website, either build the web app with that link
(`VITE_APK_URL=<link> npm run build`), or serve the file from the website itself, which also works while the
repository is private: `scripts/fetch_apk.sh` puts the latest APK built on main into `web/app/public/frost-alert.apk`
(not kept in git) and `scripts/deploy_web.sh` then builds with `VITE_APK_URL=./frost-alert.apk`.

## One-time set-up by the team (not done yet)

Until this is done the workflow signs with a throwaway key and names the file `frost-alert-test.apk`. That build
installs and works, but it shows Chrome's address bar and cannot be updated in place.

1. Make a keystore once and keep it safe; whoever loses it can never update the app:
   `keytool -genkeypair -v -keystore frost-alert.jks -alias frost -keyalg RSA -keysize 2048 -validity 10000`
2. Add four repository secrets (Settings → Secrets and variables → Actions): `ANDROID_KEYSTORE_BASE64`
   (`base64 -w0 frost-alert.jks`), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (`frost`), `ANDROID_KEY_PASSWORD`.
   Never commit the keystore (`android/.gitignore` refuses `*.jks`).
3. Run the workflow and copy the `SHA-256` line from its "What was built" step into
   [`web/app/public/.well-known/assetlinks.json`](../web/app/public/.well-known/assetlinks.json):
   ```json
   [{ "relation": ["delegate_permission/common.handle_all_urls"],
      "target": { "namespace": "android_app", "package_name": "org.frostalert.app",
                  "sha256_cert_fingerprints": ["AA:BB:…"] } }]
   ```
   then redeploy the web app. This is what removes the address bar: it proves the website and the app are the same owner.

## Full screen today (19 Dec)

`assetlinks.json` lists the key of every test-signed APK the workflow has built so far (the website serves the one
from run 50483771453), so any of them opens full screen. Every run without the team's keystore signs with a new
throwaway key, and a push that touches `android/` starts a run: add that run's `SHA-256` line to `assetlinks.json`
and redeploy the web app. `scripts/fetch_apk.sh` prints the key of the file it fetched and warns when
`assetlinks.json` does not list it. The team keystore above makes the key the same on every build.

If the address bar still shows: the phone must be online the first time the app opens, Chrome must be the phone's
browser (another default browser may show its own bar), and an older install should be removed and installed again.

Without the APK: in Chrome on Android the website's "add it to your Home screen" line installs the same app full
screen, with nothing to download and no key to match (`web/app/src/lib/install.ts`).

## If the web address changes

Change `twaHost` in [`app/build.gradle`](app/build.gradle) and `assetStatements` in
[`strings.xml`](app/src/main/res/values/strings.xml); the app opens that address and nothing else.

## Not checked

The APK has not been installed on a phone by us. Installing a file from outside the Play Store needs "install
unknown apps" allowed for the browser that downloaded it.
