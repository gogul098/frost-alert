# App design proposal (19 Dec 2026)

A proposed look for the Frost Alert Android app. **This is a design mockup, not the shipped app**: nothing in
`web/app` uses it yet, and the current app's tokens are still the ones in [design-system.md](../../design-system.md).
Every number on these screens is a sample, not a result.

Open any `.html` file in a browser (390 × 844, a phone screen); the links between screens work, and each screen
plays its opening transition. The `.png` files are the same screens as pictures.

| # | Screen | File | Opening transition |
| --- | --- | --- | --- |
| 0 | Loading | [0-loading.html](0-loading.html) | Five sprouts grow on furrowed soil as the moon rises |
| 1 | Sign in | [1-sign-in.html](1-sign-in.html) | A sprout, then a green panel lifts |
| 2 | First-time set-up | [2-set-up.html](2-set-up.html) | A sprout, then a green panel lifts |
| 3 | My field | [3-my-field.html](3-my-field.html) | Ploughed furrows slide away |
| 4 | Tonight | [4-tonight.html](4-tonight.html) | A sickle cuts a wall of wheat |
| 5 | Morning check and season | [5-season.html](5-season.html) | A tied sheaf lifts away |

<p>
  <img src="0-loading.png" width="160" alt="Loading screen: the Frost Alert mark on mustard yellow, sprouts on furrowed soil and a rising moon.">
  <img src="1-sign-in.png" width="160" alt="Sign-in screen: choose Hindi or English, then Continue with Google.">
  <img src="2-set-up.png" width="160" alt="First-time set-up: share location, get the dusk alert, mark the field and crop.">
  <img src="3-my-field.png" width="160" alt="My field: a map with the field boundary, crop choice, sowing date and the low-lying switch.">
  <img src="4-tonight.png" width="160" alt="Tonight: 71% high frost risk, one action before 8 PM, and the Hindi voice note.">
  <img src="5-season.png" width="160" alt="Morning check and season: the frost question, the field against the 4 °C line, the likely reason, season totals.">
</p>

## The look

- **Neobrutalism:** 3 px ink outlines, hard offset shadows, flat colour blocks, chunky buttons.
- **Minimal:** four colours on a pale ground, one idea per card, plenty of space.
- **From the fields:** mustard yellow `#FFC93C`, leaf green `#2FA36B`, frost blue `#8ED1FF`, alert coral `#FF7A66`,
  ink `#111111`, ground `#F2F4EC`; hand-drawn sprouts, furrows, a potato plant, a mustard flower, a frost crystal.
- **Type:** Space Grotesk for headings and numbers, Inter for text, Noto Sans Devanagari for Hindi.
- People who ask their phone for less motion see the screens without the transitions.

## What these screens assume that is not built

Google sign-in (Amazon Cognito), field boundary mapping, several fields per farmer, the per-field check of the
4 °C line with its "why" sentence, and the season totals. The pictures were made in headless Chrome from these files.
