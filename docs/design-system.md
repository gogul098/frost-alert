# Design system: Frost Alert

**Frost Alert** · "One call at dusk. Scored every morning."
The same name and promise line go in the app, the README, the video and YouTube.

The look we want is a well-made weather app, not a hackathon dashboard. That means a calm, credible, premium
feel: a lot of white space, a strong type hierarchy, little colour, and crisp hand-drawn SVG. Colour is kept for
meaning (the three bands) and for the one accent. Everything else is ink on light paper, which stays readable
outdoors in daylight. Tokens live in `web/app/src/index.css` (`@theme`). This file explains them.

## Colour

| Token | Hex | Use | Contrast |
| --- | --- | --- | --- |
| `ink` | `#0E1726` | body text, headings | 17:1 on white |
| `muted` | `#5B6676` | secondary text, captions | 5.8:1 on white |
| `line` | `#E2E7EE` | hairlines, card borders | n/a |
| `page` | `#F3F5F8` | page background ("frost paper") | n/a |
| `surface` | `#FFFFFF` | cards | n/a |
| **`accent`** (dusk indigo) | `#3730A3` | the one accent: primary buttons, links, focus ring, brand mark, "play" | 9.9:1 with white text |

**The three bands.** These are chosen for outdoor phones and for colour-blind viewers. Green is pushed towards
blue-green and red towards crimson, so the pair still separates for red-green colour blindness (blue vs dark
yellow-brown). Amber is the light one of the three, and red is the dark one.

| Band | Chance | Fill | Text on fill | Ink on white | Tint | Word | Icon |
| --- | --- | --- | --- | --- | --- | --- | --- |
| green | under the amber line | `#127B8A` | white (5.0:1) | `#0B6672` | `#E3F1F3` | **Low frost risk** | crescent moon (round) |
| amber | amber line to red line | `#F0A202` | ink (8.5:1) | `#7A5200` | `#FDF1D6` | **Some frost risk** | triangle with a bar (pointed) |
| red | red line or more | `#C0262D` | white (5.9:1) | `#A51F30` | `#FBE6E8` | **High frost risk** | six-arm snowflake (sharp) |

Band lines come from `emos.band_for` (15% and 50% since the re-fit on the official reading). The app never recomputes a band.

## Colour is never the only signal

- Every band shows its **icon and its word** with the colour: on the card, in tables, in the strip legend and in
  the next-nights row. The icons have different outlines (round, pointed, sharp), so they read in greyscale.
- **The winter test strip** uses a shape for each outcome:
  - **hit** (we said amber or red, and the morning was frost-risk) = **solid** square in the band colour, frost mark inside
  - **miss** (we said green, and the morning was frost-risk) = green square with a **ring** around it in ink, frost mark inside
  - **false alarm** (we said amber or red, and there was no frost risk) = **hollow** square, band-coloured border, empty inside
  - **quiet** (we said green, and there was no frost risk) = pale tint, no mark
  - The **frost mark** (a small six-arm star) sits on every frost-risk morning, whatever we said.
  - Amber and red also differ strongly in lightness (amber is light, red is dark), so a caught amber night and a
    caught red night stay apart in greyscale.
  - The strip is laid out from the real rows, ten to a line, in date order. Nights missing from the forecast
    archive are never padded in; a line under the strip says how many are missing.
- Counters double as the legend. Each counter shows its shape next to its number.
- Every square has an accessible name that always ends with the outcome word, for example "Sat 10 Jan 2026: we said 87%,
  high frost risk. Next morning the station read 3.2 °C. Caught." The same sentence shows under the grid for the square
  under the pointer or with keyboard focus (one tab stop, arrow keys move).

## Type

One typeface: the **system UI font** (`ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans",
sans-serif`; Hindi falls back to Noto Sans Devanagari on Android). There is nothing to download, so first paint
stays fast, and it is SF Pro on the Mac the video is recorded on and Roboto on an Android phone. Numbers use
`tabular-nums` so the counters do not jitter.

| Step | Size / line | Weight | Use |
| --- | --- | --- | --- |
| display | 64 / 1.0 | 700, tracking -0.03em | the chance on the card ("71%") |
| h1 | 28 / 1.15 | 700 | page titles |
| h2 | 20 / 1.25 | 650 | section titles, the action on the card |
| body-lg | 17 / 1.45 | 500 | the action sentence, button labels |
| body | 15 / 1.5 | 400 | text |
| small | 13 / 1.4 | 500 | captions, table cells, tags |
| micro | 11 / 1.3 | 600, uppercase, tracking 0.06em | eyebrow labels ("REPLAY", "TONIGHT") |

## Space, shape, touch

- 4 px base: 4, 8, 12, 16, 20, 24, 32, 48. Cards have 20 px padding, and sections sit 32 px apart.
- One column, max **420 px**, centred on desktop with a soft shadow, so a screen recording reads as a phone.
  It must work at **360 px**.
- Radius: 20 px for cards, 14 px for buttons and inputs, 6 px for strip squares, full for pills.
- **Touch targets are at least 48 × 48 px**: buttons, tabs, tiles, toggles and the play button (64 px).
  The one exception is the strip squares, about 26 px at 360 px wide and 32 px at 420 px (above WCAG 2.5.8's
  24 px). Keyboard users move through them with the arrow keys (one tab stop).
- Focus is always visible: a 3 px accent ring with a 2 px offset. Never remove outlines without putting one back.
- Shadows: `0 1px 2px rgb(14 23 38 / 6%), 0 8px 24px rgb(14 23 38 / 6%)` on cards only.

## Motion

Motion must be short and have a purpose: it shows time passing or cause and effect, never decoration.

- UI changes take 150–250 ms with `cubic-bezier(.2,.8,.2,1)`. Nothing bounces, and only one thing moves at a time.
- **Strip play**: squares appear in date order over about 5 s, and the counters count with them. A caption names
  the evening being played. When it ends, everything is still.
- **Run progress**: the steps light up as the real run reports progress (polled every 3 s). Nothing is faked.
- **Architecture diagram**: a pulse travels along the arrows, each service lights up with its job, and the loop
  takes about 14 s. This is HTML and CSS, so it can be captured for the video.
- `prefers-reduced-motion`: nothing plays by itself, the strip shows its final state, and pulses are hidden.

## Words

- English on screen; the voice note is Hindi, with English subtitles. Hindi script appears only in the voice
  transcript, never in English UI strings.
- Plain words: "frost-risk night" (defined on the page as station air at 2 m at 4 °C or below), "area", "chance".
- Every number has a unit and a count of nights. Numbers come only from the data files or the API.
- Anything replayed or simulated carries a visible tag: **Replay · real forecast of 10 January 2026**, **Simulated**,
  **Mock data**.
- Never "per field", "saves crops" or "better than IMD". Say "for your area, adjusted for your field".

## Brand mark

A crescent moon with a small frost star, drawn as SVG, on a dusk-indigo rounded square (`#3730A3` to
`#1E1B4B`). Files: `web/app/public/icon.svg`, `icon-maskable.svg`, and PNG exports at 192 and 512.

## Round 3 additions

**Band lines.** The amber and red lines are read from `config.json` (`amberLine`, `redLine`), else `wall.json`. No range text
("under 20%") is typed into the code: `bandRange()` builds it, so moving the amber line to 10 or 15% changes every label.

**Wording.** The station measures air at 2 m, not frost on a leaf. On screen: "cold night: station air at 4 °C or below; frost on
leaves is likely on such nights and is not measured". Never "it froze" or "frost hit" for station truth. Station values below
0 °C: see "Station readings" below. Chance is "frost risk", never "honest chance". Green nights say "Nothing to do tonight" and nothing
that reads as a guarantee.

**The wall** (`components/Wall.tsx`, `#/score` top, `#/wall` full screen, `#/pullback` for the film). One SVG row per town-winter,
one bar per evening, every row aligned by date from 1 December so cold spells read as columns. Marks: caught = solid bar in the
call's colour (with a frost star when bars are 6 px or wider); missed = dark tick taller than the row; false alarm = hollow outline
in the call's colour; quiet night = the pale row itself; no data = page colour. Shape and height carry the meaning, so colour is
never the only signal. Totals over the wall come straight from `wall.totals`. "Show the worst winter" moves that winter to the top,
draws an indigo frame round it and states its count in words. At 360 px bars are about 2.3 px wide and rows 9 px high; no
horizontal scroll. Long town names shorten ("Delhi Safdarj…"); the full name is in the row's label for screen readers and in the
hover line.

**Pull-back** (`#/pullback`, desktop 1600×1000). Morning card (station reading, then the evening-before chance) → zoom out from that
evening's bar (indigo frame) → the town's winter with its count in words → the whole wall with totals → the worst winter framed.
About 11 s, one continuous zoom (viewBox animation, cubic ease), no cuts. `at=card|cell|row|wall|worst` holds a stage still;
`auto=0` waits for Space; "Play again" bottom right.

## Round 4 additions

**Hindi first** (`lib/strings.ts`, `lib/lang.tsx`). The Tonight card and the morning question open in Hindi when
`features.hindiFirst` is on; a one-tap हिन्दी | English switch above the card is kept on the phone (`frostAlert.lang`).
Every Hindi UI string lives in `lib/strings.ts`, marked unproofread until a native speaker signs it off. The action line and
its "do it by" line are cut from the alert's own `text.hi` (the advisory templates), never translated by the app; a small
English line under the Hindi action helps judges. The score page and the rest of the app stay English. Devanagari stack:
system UI face for Latin and digits, then Noto Sans Devanagari (Android), Kohinoor Devanagari (iPhone, Mac), Nirmala UI and
Mangal (Windows); Hindi blocks get line-height 1.5–1.6 so matras never clip.

**Station readings.** Official readings (the 08:30 SYNOP report) show as numbers, below 0 °C too. Only a Meteostat fall-back
value at or below 0 °C is shown as "0 °C or below". The hero morning card says "Night minimum" and "From the 08:30 station
report", never a clock time like 7 AM.

**Tests named.** On the score page every count says which test made it: unseen town and unseen winter (the wall, the
winter table, the town table, the amber-line table), unseen town, or unseen winter.

**Pull-back for recording.** 1920×1080, no scrollbars, about 11 s: 1 s still card, the card shrinks into its bar, one zoom
out, the worst winter held 2 s at the end. `?speed=0.5` plays it at half speed.

## Round 5 additions: making the score readable

**How to read this** (`components/HowToRead.tsx`). The four outcomes as a 2 × 2, placed where the words caught, missed and
false alarm first appear:

| | Station at 4 °C or below next morning | Station above 4 °C |
| --- | --- | --- |
| **We warned (amber or red)** | Caught | False alarm |
| **We said nothing to do (green)** | Missed | Quiet night |

- Each cell shows the real mark of the grid it explains (wall bars on the wall, strip squares beside the strip), its name and
  its count. Counts come from the data on screen: `wall.totals` for the wall (quiet nights are the evenings left over), the
  strip's own counters beside the strip, so the 2 × 2 and the tiles always agree, also while the strip plays.
- The 4 °C in the headers comes from `thresholdC` in the data file, never typed in.
- Full block, once, at the top of `#/score`: "A cold night is a night when the weather station's lowest air temperature
  was 4 °C or below." and the limit, said plainly: "These counts compare our evening call with the station's thermometer.
  They do not say whether frost formed on any field."
- Compact key (no sentences, the 2 × 2 only): beside the evening-by-evening grid ("How to read the squares"), next to the
  totals on `#/wall`, and under the small wall on the laptop landing page. Not on `#/pullback` or `?view=` captures.
- It is a real table (row and column headers), so a screen reader reads each count with its row and column. Below 512 px of
  width the cells stack the mark, name and count; at 360 px it still fits without sideways scrolling.

**Tile captions.** Each strip tile has one short line under its name: "Cold mornings: station at 4 °C or below",
"Caught: we had warned", "Missed: we had said nothing to do", "False alarms: we warned, it stayed milder".

**Worked example.** Under the strip, the first caught and the first missed evening of the selected winter, in the square's
own sentence, then one line saying why it counts that way ("We had warned (some frost risk is amber) and the station was at
4 °C or below, so it counts as caught."). If the winter has no caught or no missed night, only what exists is shown.

**Wall legend.** "caught: solid · missed: dark tick · false alarm: hollow · quiet night: pale row · gap: no forecast
archived · Bar colour: our evening call."

**Words to avoid on these blocks.** No statistics terms for the four outcomes (say caught, missed, false alarm, quiet
night). Never say or imply that frost was seen or that the model beats the simple rule.

## Update, 19 Dec 2026: the app look

Everything above describes the first look and is kept as written. The tokens in `web/app/src/index.css` now follow
[design/app](design/app): ink `#111111` for text and for every border, page `#F2F4EC`, accent `#14633F` (white text
on it passes 4.5:1), mustard `#FFC93C`, leaf `#2FA36B`, frost blue `#8ED1FF`, coral `#FF7A66`. Cards and buttons carry
a 3 px ink outline and a hard offset shadow instead of a soft one. Headings and buttons use Space Grotesk, text Inter.
The band colours (green, amber, red) and the winter-strip marks are unchanged, so nothing on the wall or the score
page changes meaning. Screen changes play a farming transition (`FarmTransition.tsx`), removed for people who ask for
less motion.

### Screen changes on a laptop (19 Dec, late)

The farming panel covers a phone's whole screen, so it is kept for the phone column (phones, and a film capture
asked for with `frame=phone`). On a laptop a change of section plays `PageCurtain` (`Layout.tsx`, `.page-curtain`
in `index.css`): a full-width panel in the section's colour (mustard for Home and Tonight, frost blue for Past
days, leaf green for How it works and set-up) covers the page under the top bar with the section's icon and name,
then slides away to the right in 720 ms while the page fades up (`.page-in`). It does not play on the first load,
never takes a click, and "reduce motion" cuts it to nothing. The loading screen fills a laptop's width.

The home page (`HomePage.tsx`, the default address `#/`, "Home" in the tabs) is one column on a phone and a
two-column hero with four- and three-card rows on a laptop. Its cards are white with a numbered chip (mustard for
"At dusk", frost blue for "Next morning"); the only filled blocks are the hero, the evening's call in its band
colour and the station's reading on ink. Its numbers come from the season file, never typed in.

### Pages on a laptop, and the tabs (20 Dec)

- **Names and addresses.** Home is the default address (`#/`), the first tab on every screen and where the logo
  leads; `#/home` redirects to it. Tonight's card is `#/tonight`. The score page's tab is "Past days" (it was
  "Winter test"). A phone has three bottom tabs: Home, Tonight, Past days; the laptop's top bar adds How it works.
- **No phone shape on a laptop unless asked.** A laptop page is phone-shaped only with `frame=phone` in the address
  (film captures). `view=morning` and `view=evening` only choose what an evening page shows. On a laptop the
  evening page is two columns: the station's reading, the test result and "Run this evening" on the left, the
  farmer's card on the right as a card (English first, its own switch). The only phone picture on a laptop is the
  one the "Phone view" button on Tonight asks for.
- **Controls.** Segmented switches and the language switch have the ink outline, with the chosen side on ink; the
  demo-farmer banner has the outline and a standard button.
- **A page at rest carries no animation.** `.page-in` and the panel are put on only while a section change plays
  and taken off afterwards; a whole-page screenshot restarts any animation it finds and would catch the page faded.
- **The wall on Past days is one winter per row**, each the full width, the latest winter on top; the reader scrolls
  down through the years. Marks are the plain ones the key names (solid, dark tick, hollow). The full-screen wall
  (`#/wall`) keeps all four winters on one screen, two by two, for recording.
- **Published work** sits at the foot of How it works, above the credits: one card, five short lines in two columns
  (one on a phone), each a bold claim, one sentence and a link to the source. Other people's results only; every
  line has a row in `docs/claims.md` (L1 to L5).
- **One set of names.** The tested evenings are "Past days" everywhere (no "winter test", no "score page"). Every
  action is a `.btn` (no pill buttons): "Play the winter", the wall's buttons, "Back to ..." links on the
  full-screen pages.
- **Words per device.** "Click" on a laptop, "Tap" on a phone, for the wall's rows and the squares.
- **"Still running"** names the station's 08:30 report (or "morning reading" when a fall-back source was used);
  it never prints `observedAt`, which is when we read the value, not when the station made it.
- **Tonight on a laptop** is the farmer's card as the page itself (card on the left; "Still running", the replay
  and Past days tiles on the right). The record's counts are not repeated here: they live on Past days. A mustard
  "Phone view" button at the top right puts the framed phone beside the page in a third of the width
  (`minmax(360px, 30%)`); the choice is remembered on that computer.
- **Past days** is four tabs, not one long page: All winters (how to read it, the wall), One winter (the strip,
  winter by winter, town by town), This winter (so far, live nights, morning answers), How accurate (the truth
  check, chance checked, stations, the simple rule, self-correction, method). The tab is in the address
  (`?tab=`); links written for the long page (`?section=`, `?town=`) open the tab that holds what they named.
  On a phone the four tabs are a two-by-two block, so none is hidden off the edge.
- **Set-up on a laptop** is two columns: what happens next on the left, the form on the right.
- **The home page** says what the product is: the promise, one real evening, "At dusk", "Next morning". No counts.
- **Top bar.** The page you are on is a mustard block with the ink outline; "Set up" is an outlined button. The
  soft green pills of the first look are gone from the bar.
- **Language on a laptop.** The Tonight page's card opens in English for a visitor reading on a laptop; the phone
  in "Phone view" stays Hindi first. Each keeps its own switch (`LangScope` in `lib/lang.tsx`).
- **One name for the time of a call.** Past calls are "that evening's call" (they were made from that day's
  forecast, not at a fixed clock time); the live schedule is 4:30 PM India time. No page says "6 PM" any more.
- **All winters tab.** The four outcome counts appear once, in the 2 x 2; a single line under it gives the
  evenings and cold nights. The five tiles stay on the full-screen wall (`#/wall`).
- **Folder tabs on Past days.** The four tabs are spread evenly across the width, each a numbered trapezoid
  (`.folder-tab` in `index.css`: a tilted outline behind the label). The chosen tab is white and covers the
  panel's top line, so one white panel (`.folder-panel`) opens out of it and holds the whole tab; the others are
  grey-green and turn mustard under the pointer. Cards inside the panel are flat (no offset shadow). Each tab
  ends with "Part n of 4" and a mustard "Next" button, so a visitor is led through all four. On a phone the
  panel runs edge to edge and the labels sit under their numbers.
- **The wall on the first tab** reads top to bottom: heading and the two totals, the two buttons, the key, the
  chart, then which test it is.
