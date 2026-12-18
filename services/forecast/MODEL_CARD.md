# Model card: Frost Alert `emos-v1`

Every number here is measured, and `training/report.py` prints each one under a stable label.
`docs/claims.md` (section "Model") lists what may be said, with the label for each number. The
detailed write-up is `training/MODEL_RESULTS.md`. Regenerated 18 Dec 2026, about 02:00 IST.

## What it predicts, and what it does not

- **The event:** the weather station's **official overnight minimum is 4.0 °C or below**. That
  is the 08:30 IST SYNOP report: a minimum thermometer in a screen about 1.5–2 m above ground,
  read to 0.1 °C.
- **Why 4.0 °C:** IMD uses 4 °C at a plains station for cold-wave conditions (2 °C is its
  severe line). We use it as the "cold enough for frost" line.
- **Frost itself is not measured.** Ground and leaves on a clear, calm night can be several
  degrees colder than the screen, so frost is likely on such nights but is not observed anywhere
  in our data. The morning "did frost hit?" tap is how that would be measured.
- **Outputs:**
  - chance of the event, `frostProb`;
  - predicted minimum and its spread;
  - band: green < 15%, amber 15–50%, red ≥ 50%.
- **Where:** North Indian plains (Punjab, Haryana, Delhi, Rajasthan, Uttar Pradesh, Madhya
  Pradesh, Uttarakhand foothills), from December to February.
- **Resolution:** the forecast grid is about 25 km. The model says nothing about a single field.

## Data

| | |
|---|---|
| Forecast | Open-Meteo previous-runs archive: the run made **the day before** (`*_previous_day1`), default `best_match`, at the station point, hourly, IST |
| Truth | Official minimum from the 03 UTC SYNOP (section-3 group 2snTnTnTn) via OGIMET for 6,694 station-nights; Meteostat daily minimum for the 86 nights where the SYNOP minimum is missing |
| Size | 20 stations × 4 winters (Dec–Feb 2022-23 to 2025-26) = **6,780 station-nights, 248 cold (3.7%)**: 122 / 27 / 37 / 62 |
| Live input | Deterministic Open-Meteo forecast API (`best_match`), same variables, at the area centre |
| Live truth | The same SYNOP minimum (`model/truth_sources.py`). Airport METAR is a whole-degree fallback that never judges a reading of 3–5 °C |

### Truth-source change (18 Dec 2026), and why

Training first used Meteostat's daily minimum. Checking Churu showed exactly 0.0 °C on the
mornings of 15–17 Jan 2023. The official SYNOP minimum for those mornings is −2.5, −2.5 and
−2.7 °C, and the 08:30 air reading was 0.0 °C. Our code was not clipping anything; the source
itself is wrong. On all 6,554 nights where both exist:

- Meteostat minus SYNOP averages **+0.33 °C**, and the mean absolute difference is **0.97 °C**.
- **115 nights were cold by SYNOP but not by Meteostat**, and 46 the other way.
- Example: Sri Ganganagar's night of 13 Jan 2026 shows −0.6 °C in Meteostat and 3.5 °C in SYNOP.

The live service is scored against SYNOP, so the model was re-fitted on SYNOP for the four
training winters. Nothing was fitted on December 2026.

Effects of the change:
- Some numbers became less flattering: Brier skill fell from +0.33 to +0.22 on unseen stations.
- Amritsar on 10 Jan 2026 reads 3.2 °C officially, not the 2.0 °C Meteostat had.
- Rule: **never quote a Meteostat-only value at or below 0 °C**. SYNOP values are official.
- `fit_emos.py --truth meteostat` rebuilds the old version for comparison.

### Forecast-source change in the archive

- **Up to 28 Dec 2023** the archive's `best_match` temperature is plain GFS, which ran about
  2 °C warm here. From 20 Jan 2024 it is the blend we use live. Nothing is archived in between.
- **The `src_gfs` flag** (1 for the old era, 0 live) stops the fit from learning the old warm
  bias.
- **Before about Feb 2024** the archive has no previous-day humidity, cloud or wind. Those come
  from the historical-forecast archive, which is stitched from later, shorter-lead runs, so the
  older winters' inputs are better than a 6 PM forecast would have been.
- **"Today's forecasts"** below means nights from 20 Jan 2024 on.

## Method

EMOS, also called non-homogeneous Gaussian regression (Gneiting et al. 2005):
- **Mean:** linear in 12 standardized inputs: forecast night minimum (18:00–08:00 IST), dew point
  and humidity at 20:00, mean night cloud and wind, daytime maximum, season, latitude,
  longitude, elevation, `src_gfs`.
- **Spread:** log(spread) is linear in cloud, wind and `src_gfs`.
- **Fit:** minimum CRPS with an L2 penalty of 0.005.
- **Chance:** P(min ≤ 4 °C) = ½(1 + erf((4 − mean) / (spread·√2))).

Inference (`model/emos.py`) is pure Python, tested to reproduce the training code to 1e-6.

### Band lines and the written rule

- **The rule:** amber when the chance is at least cost ÷ loss. The amber action (cover and check,
  no water) is costed at about **a tenth of the loss** it avoids, which points to 10%.
- **The conditions:** adopt the lowest of 10 / 15 / 20% where, on today's forecasts, false alarms
  stay at or under 4 per town per winter (unseen stations and unseen winters) **and** amber
  nights turn cold at least 1 time in 8 on unseen winters.

| Amber line | Caught, unseen stations (alerts) | False alarms per town per winter (unseen stations / unseen winters) | Amber nights cold (unseen winters) |
|---|---|---|---|
| 10% | 81 / 119 (320) | 3.98 / **4.12** (fails) | 22% |
| **15% (in use)** | 69 / 119 (206) | 2.28 / 2.63 | 29% |
| 20% | 57 / 119 (143) | 1.43 / 1.55 | 35% |
| 5 °C rule | 49 / 119 (117) | 1.13 | — |

Red stays at 50%. Both lines are single constants in `model/emos.py` (`AMBER_LINE`,
`RED_LINE`). After a change, `training/fit_emos.py` regenerates every file.

## Validation design

- **Unseen stations:** leave-one-station-out (20 folds).
- **Unseen winters:** leave-one-winter-out (4 folds).
- **The wall:** 80 town-winter strips, each called by a model fitted without that town **and**
  without that winter. Files are `model/season/` (6 towns), `model/season_extra/` (14 towns) and
  `model/season_index.json`. Each night stores its inputs and the name of its coefficient file,
  so it can be re-scored exactly.
- **December 2026 retro** (`model/retro/2026-12.json`): evenings the model never saw, scored
  against SYNOP.
- **Reference points:** the training data's long-run cold-night rate (for Brier skill) and the
  rule "forecast minimum ≤ 5 °C".

## Results

| | Unseen stations | Unseen winters | Today's forecasts, unseen stations |
|---|---|---|---|
| Brier skill (5 °C rule) | +0.22 (−0.10) | +0.24 (−0.09) | +0.24 (−0.18) |
| AUC (raw forecast minimum alone) | 0.912 (0.854) | 0.920 (0.854) | 0.931 (0.933) |
| Red nights that were cold | 44 / 81 (54%) | 52 / 96 (54%) | 16 / 26 |
| Amber nights that were cold | 96 / 345 (28%) | 100 / 386 (26%) | 53 / 180 |
| Green nights that were cold | 108 / 6,354 (1.7%) | 96 / 6,298 (1.5%) | 50 / 4,214 |
| Caught at 15% (alerts) | 140 / 248 (426) | 152 / 248 (482) | 69 / 119 (206) |
| 5 °C rule caught (alerts) | 68 / 248 (152) | 68 / 248 (152) | 49 / 119 (117) |
| Minimum error, raw → model | 2.06 → 1.37 °C | 2.06 → 1.36 °C | 1.35 → 1.27 °C |

- **At equal alerts there is no detection edge.** On today's forecasts, given the rule's 117
  alerts, the model catches 47 vs 49 (unseen stations), 55 vs 49 (unseen winters) and 51 vs 49
  (both unseen). Its AUC equals the raw forecast's (0.931 vs 0.933). The model adds a checked
  chance, graded bands and the option to learn from mornings; it is not better at spotting cold
  nights.
- **No temperature gain worth selling.** On today's forecasts the error goes from 1.35 to 1.27 °C.
  Most of the all-winter gain comes from correcting the warm GFS era.
- **Calibration runs high above 50%.**
  - Said about 25%: happened 29% on unseen stations and 20% in unseen winters.
  - Said 50–60%: happened 28% and 32%.
  - Red as a whole was right about half the time while saying about two thirds.
- **The wall (80 strips, 15% line):**
  - Caught 145 of 248 cold nights with 480 alerts (335 false, about 4.2 per town per winter).
  - The 5 °C rule caught 68 with 152 alerts.
  - By winter: 73/122, **2/27**, 21/37, 49/62.
- **Weak winter: 2023-24.** Held out, it caught 1 of 27 cold nights, with Brier skill +0.06. The
  archive is missing that winter's main cold spell (29 Dec 2023 – 19 Jan 2024). For Amritsar,
  that winter was 0 of 4; the next two were 9 of 9 (30 alerts) and 10 of 11 (22 alerts).
- **Hero night:** Amritsar, evening of 10 Jan 2026.
  - Call: 87% (red), made by a model that saw neither the town nor the winter.
  - Forecast minimum 2.9 °C; official minimum next morning **3.2 °C**.
  - Alternate: 9 Jan 2026, 73% red, 1.3 °C.

## December 2026 retro (never seen)

- **Scope:** 20 stations, evenings 1–16 Dec scored (17 Dec waits for its 08:30 report). 320
  station-evenings, all with SYNOP truth; **3 cold mornings**.

| Morning | Forecast min | Official min | Base call | Corrected call |
|---|---|---|---|---|
| Churu, 14 Dec | 7.8 °C | 4.0 °C | 1% green | 0% green |
| Amritsar, 15 Dec | 6.7 °C | 2.0 °C | 17% amber (caught) | 7% green |
| Ludhiana, 17 Dec | 7.3 °C | 3.6 °C | 9% green | 6% green |

- **Base:** caught 1 of 3 with 5 alerts (4 false).
- **Corrected:** caught 0 of 3 with 1 alert.
- **5 °C rule:** caught 0 of 3.
- **Why:** on cold mornings the forecast ran **4.07 °C too warm**, which is typical of foggy
  nights. Three cold mornings is too few to judge the model.
- Five mornings were within ±0.5 °C of the line.

## Learning from morning readings: tested, switched off

A running per-town correction from each morning's official minimum is added to the mean.

- **Weight:** chosen on the training winters by leave-one-winter-out among 0.1 / 0.2 / 0.3 / 0.5.
  Chosen: 0.3 for temperature readings and 0.5 for yes/no reports. Nothing was tuned on December.
- **Four-winter backtest:** Brier skill +0.22 → +0.41 (unseen stations, weight 0.1). On today's
  forecasts it rose +0.24 → +0.37. Yes/no reports alone gave +0.24 → +0.30.
- **December:** the correction caught **0 of 3** against the base model's 1, because it learned a
  warm bias from cloudy early-December nights.
- **Decision:** by the written rule (A/B/C), **C**: it is **off for live nights**. December is
  shown plainly, and the backtest stays as a table.
- **Code:** `emos.update_bias`, `emos.update_bias_from_report`.

## Limits

1. **Air at about 2 m is not ground frost.** The 4 °C line is a proxy, and frost on crops is not
   observed in any of our data.
2. **Truth:** official SYNOP minimum since the re-fit. 86 nights use Meteostat, whose daily
   minimum is unreliable (the Churu 0.0 °C example). Never quote a Meteostat-only value at or
   below 0 °C.
3. **Older winters use inputs stitched from later runs.** 2022-23 and early 2023-24 use GFS-era
   temperature and short-lead humidity, cloud and wind, better than a real 6 PM forecast. The
   hero night and the hero strip come from 2025-26 for this reason.
4. **25 km grid:** low-lying fields, irrigation and crop cover are not modelled.
5. **Few cold nights:** 248 in all and 119 on today's forecasts. The red band rests on 81 nights
   (26 on today's forecasts) and runs high.
6. **Fog:** foggy nights can leave the forecast several degrees too warm (December 2026: +4.07 °C
   on cold mornings), and then the model says green.
7. **The 82-member ensemble is not used.** It was never tested on past data.
