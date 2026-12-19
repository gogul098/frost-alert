# Ground check: did the ground get to freezing on our nights?

The model is trained and scored on a stand-in: the station's official overnight minimum **air**
temperature (08:30 IST report, thermometer about 2 m above the ground) at or below 4.0 °C. None of
our data says whether frost actually formed on the ground. This page records what we looked for to
check the ground itself, what we could and could not get, and what it shows.

## What we looked for, and what we could get

| Source | What it measures | Our 20 stations, four winters? | How we got it | Account needed? | Used? |
|---|---|---|---|---|---|
| MODIS MOD11A1 / MYD11A1 v6.1 (Terra and Aqua satellites), night land-surface temperature, 1 km | The radiating temperature of the ground surface (soil, crop, roofs, roads) averaged over a ~1 km pixel, at the moment the satellite passes, only where the sky is clear | Yes: every station, 6,596 of the 6,780 station-nights have files from both satellites, 144 from one, 40 from neither | Microsoft Planetary Computer: public STAC search, anonymous read tokens, small byte-range reads of the station pixels (`training/groundcheck/fetch_lst.py`) | No | **Yes**, this page |
| VIIRS VNP21A1N v002 (Suomi NPP), night land-surface temperature, 1 km | Same idea, nominal pass about 01:30 local time | Files exist for our tiles and dates (NASA's open catalogue search lists them) | Download redirects to NASA Earthdata Login | **Yes**, needs an account | No |
| Sentinel-3 SLSTR land-surface temperature | Same idea, 1 km, different satellites | Not checked | Listed on the same Planetary Computer service | No | Not tried in this check |
| IMD daily bulletins and press releases ("ground frost observed at isolated places over …") | A forecaster's summary that ground frost was seen "at isolated places" somewhere in a subdivision. It gives no place (sometimes a hill station), no count and no time | Partly. We found 52 mornings with such a line for a subdivision that holds one of our stations: 48 of them name Uttarakhand only, where our station is Dehradun in the valley, and the lines that name places name hill stations (Mukteshwar, Tehri). The plains appear on 4 mornings (Punjab once, East Rajasthan once, West Madhya Pradesh once, East Madhya Pradesh twice). None in winter 2022-23; none ever for Haryana-Chandigarh-Delhi, West Rajasthan or Uttar Pradesh | IMD's daily press releases (`internal.imd.gov.in/press_release/YYYYMMDD_pr_NNN.pdf`), section "Realised weather during past 24 hours till 0830 hours IST": about 800 releases read, lines with "likely", "warning" or "during next" left out. List with links: `training/groundcheck/imd_ground_frost.json` | No | Yes, as a list (T7). Too sparse and too one-sided to score the model with |
| Agricultural-university and IMD agromet observatories (grass minimum, frost days) | Grass-level minimum temperature at one observatory | Not openly available for our winters | PAU Ludhiana publishes monthly PDFs of daily data with no grass-minimum or frost column, overwritten each month. We found no public daily download from CCS HAU Hisar. IMD's agromet site has "Grass Minimum Temperature" pages, but they return "You are not Authorised" without a login. The IMD Pune data portal needs enrolment and a request, and may charge | Yes: login, enrolment or request | No |
| ERA5-Land through the Open-Meteo archive | A weather **model**, not an observation | All stations and nights | Open-Meteo archive API. Skin temperature is not offered there (the variable comes back undefined); only a 0–7 cm soil-layer temperature is | No | No: the satellite gave real observations, and a model cannot check a model |

## Definitions

Written on 2026-12-18 at 19:44 IST, before any comparison was computed, and not changed afterwards.

**D1. Station-nights and our calls.** The 6,780 station-nights in `model/season/*.json` and
`model/season_extra/*.json`: 20 stations, evenings 1 Dec to 28/29 Feb, winters 2022-23 to 2025-26,
only the nights listed in those files. Each row is the night that starts on the evening of its
`date` (IST). Our call is the row's published `band` (green under 15 %, amber 15–50 %, red 50 % or
more; the band the season figures use, without the morning-report corrections). A **cold night**
is a row whose `observedTminC` (the official minimum reported at 08:30 IST the next morning) is
4.0 °C or below.

**D2. Satellite data.** MODIS collection 6.1 daily 1 km land-surface temperature, MOD11A1 (Terra)
and MYD11A1 (Aqua), layers `LST_Night_1km` and `QC_Night`, read from Microsoft Planetary Computer
(collection `modis-11A1-061`). The file for UTC day D covers 05:30 IST on D to 05:29 IST on D+1, so
its night passes (Terra in the late evening of D, Aqua after midnight) both belong to the night that
starts on the evening of D. The actual pass times are read from the `Night_view_time` layer (every
7th day) and reported; they do not change the assignment.

**D3. Station pixel.** The 1 km pixel of the MODIS sinusoidal grid that contains the station's
latitude and longitude as listed in `model/season_index.json`. Those coordinates are rounded (to
about 0.01°), so the pixel may be a neighbour of the true instrument site.

**D4. Good pixel.** `QC_Night` bits 0–1 equal to 00 ("LST produced, good quality") and a non-fill
LST value. LST in °C = raw value × 0.02 − 273.15.

**D5. Clear view.** A station-night has a clear view if at least one of the two night passes gives
a good station pixel. A night without one is "no clear view", never "no frost".

**D6. Ground at or below 0 °C (satellite).** A clear-view station-night on which at least one good
pass shows LST at or below 0.0 °C. A clear-view night whose good passes are all above 0.0 °C is
"ground above 0 °C at the pass(es) seen". This is not "frost observed": see Limits.

**D7. Satellite night minimum and gap.** Satellite night minimum = the lowest good-pass LST of the
night (one or two values). Gap = station air minimum − satellite night minimum (positive means the
ground pixel was colder than the air minimum).

**D8. Primary tables**, computed once from these definitions:
- T1, by our call (green, amber, red): station-nights, nights with a clear view, clear-view nights
  with ground at or below 0 °C, and that share.
- T2, the same by station air minimum (4.0 °C or below, above 4.0 °C).
- T3, share of nights with a clear view: overall, on cold nights, on other nights.
- T4, T1 and T2 for each winter.
- T5, the gap: median and interquartile range on clear-view nights, overall and on cold nights.
- T6, T1 read the other way: of the clear-view nights with ground at or below 0 °C, how many we
  called amber or red; of our clear-view amber or red calls, how many had ground at or below 0 °C.
- T7, only if dated IMD statements of observed ground frost can be found: for each statement
  (morning M, named subdivisions), our calls for the night starting on the evening of M−1 at the
  stations in those subdivisions (Punjab: Amritsar, Ludhiana, Patiala; Haryana, Chandigarh & Delhi:
  Ambala, Chandigarh, Hisar, New Delhi Palam, New Delhi Safdarjung; West Rajasthan: Sri Ganganagar,
  Bikaner, Churu, Jodhpur; East Rajasthan: Ajmer, Jaipur; Uttarakhand: Dehradun; West Uttar
  Pradesh: Bareilly, Jhansi; East Uttar Pradesh: Lucknow; West Madhya Pradesh: Gwalior; East
  Madhya Pradesh: Satna), with each station's air minimum and satellite reading.

**D9. Secondary checks**, declared here, reported separately, labelled secondary, and never
replacing the primary result (T1 and T2 only):
- S1: threshold −1.0 °C instead of 0.0 °C.
- S2: per pass, the median of the good pixels in the 3×3 block centred on the station pixel, used
  only if at least 5 of the 9 are good; ground at or below 0 °C if that median is at or below
  0.0 °C at either pass.
- S3: relaxed quality: also accept `QC_Night` bits 0–1 = 01 ("other quality") when bits 6–7 say the
  LST error is 2 K or less.

Nothing else (threshold, pixel, quality rule, night assignment) is tuned on the outcome.

## Results

Computed on 2026-12-18 at 20:30 IST, after the definitions above, from
`training/groundcheck/ground_check_nights.csv` (one row per station-night) and
`training/groundcheck/ground_check_summary.json`.

**When the satellites pass.** Median local solar time of the night pass at good station pixels
(from `Night_view_time`; IST is about half an hour later). Both satellites are drifting off their
original orbits, Terra earlier and Aqua later. The minimum usually comes near dawn, around 07:00 IST.

| Winter | Terra | Aqua |
|---|---:|---:|
| 2022-23 | 21.9 h | 1.6 h |
| 2023-24 | 21.7 h | 2.3 h |
| 2024-25 | 21.3 h | 2.6 h |
| 2025-26 | 20.9 h | 3.5 h |

### T1 and T2: by our call and by the station's air minimum (all four winters)

| | Station-nights | With a clear view | Ground at or below 0 °C (satellite) | Share of clear-view nights |
|---|---:|---:|---:|---:|
| Called green | 6300 | 1619 | 0 | 0.0 % |
| Called amber | 384 | 102 | 0 | 0.0 % |
| Called red | 96 | 31 | 0 | 0.0 % |
| Air minimum 4.0 °C or below | 248 | 47 | 0 | 0.0 % |
| Air minimum above 4.0 °C | 6532 | 1705 | 0 | 0.0 % |

**Under the definitions written in advance, the satellite never showed the ground at or below 0 °C
on any clear-view station-night.** That holds for the 31 red calls, the 102 amber, the 1,619 green
and the 47 cold nights it saw. The lowest good-quality reading in all 1,752 was 1.6 °C (Sri
Ganganagar, night of 16 Jan 2023: our call red, station air minimum 2.8 °C).

So this check does not separate our red, amber and green calls, and it does not separate cold
nights from other nights either. That says more about the check than about the calls (see T5 and
Limits). It neither supports nor contradicts them.

### T3: how often the satellite could see the station's pixel

- All nights: 1,752 of 6,780 (26 %).
- Cold nights: 47 of 248 (19 %).
- Other nights: 1,705 of 6,532 (26 %).

Nights of fog or low cloud, common here in December and January, give no reading, so they are
missing from every table. Cold nights were seen less often than others.

Descriptive, not part of the definitions: at the station pixels the product marked 2,490 of 13,336
passes (19 %) "good quality", 6,627 (50 %) "other quality" and 4,219 (32 %) "not produced, cloud".
On cold nights it was 71, 328 and 94 of 493. The strict quality rule (D4) is why so few cold nights
count as seen.

### T4: by winter

| Winter | | Station-nights | With a clear view | Ground at or below 0 °C (satellite) | Share of clear-view nights |
|---|---|---:|---:|---:|---:|
| 2022-23 | Called green | 1554 | 415 | 0 | 0.0 % |
| 2022-23 | Called amber | 178 | 49 | 0 | 0.0 % |
| 2022-23 | Called red | 68 | 22 | 0 | 0.0 % |
| 2022-23 | Air minimum 4.0 °C or below | 122 | 29 | 0 | 0.0 % |
| 2022-23 | Air minimum above 4.0 °C | 1678 | 457 | 0 | 0.0 % |
| 2023-24 | Called green | 1364 | 327 | 0 | 0.0 % |
| 2023-24 | Called amber | 16 | 3 | 0 | 0.0 % |
| 2023-24 | Called red | 0 | 0 | 0 | – |
| 2023-24 | Air minimum 4.0 °C or below | 27 | 4 | 0 | 0.0 % |
| 2023-24 | Air minimum above 4.0 °C | 1353 | 326 | 0 | 0.0 % |
| 2024-25 | Called green | 1696 | 454 | 0 | 0.0 % |
| 2024-25 | Called amber | 98 | 33 | 0 | 0.0 % |
| 2024-25 | Called red | 6 | 1 | 0 | 0.0 % |
| 2024-25 | Air minimum 4.0 °C or below | 37 | 3 | 0 | 0.0 % |
| 2024-25 | Air minimum above 4.0 °C | 1763 | 485 | 0 | 0.0 % |
| 2025-26 | Called green | 1686 | 423 | 0 | 0.0 % |
| 2025-26 | Called amber | 92 | 17 | 0 | 0.0 % |
| 2025-26 | Called red | 22 | 8 | 0 | 0.0 % |
| 2025-26 | Air minimum 4.0 °C or below | 62 | 11 | 0 | 0.0 % |
| 2025-26 | Air minimum above 4.0 °C | 1738 | 437 | 0 | 0.0 % |

### T5: satellite against the station's air minimum

Gap = station air minimum − satellite night minimum, on clear-view nights:

- All: median −1.55 °C (middle half −2.95 to −0.29 °C), 1,752 nights.
- Cold nights: median −2.11 °C (middle half −3.85 to −1.29 °C), 47 nights.

The gap is negative: at the pass, the ground pixel was usually **warmer** than the station's air
minimum later that night. Much of that is likely the time gap: the passes come about 3 to 10 hours
before dawn.
These passes therefore cannot tell us how much colder the ground gets than the air at dawn, so
they cannot test the 4 °C line either way.

### T6: read the other way

- Clear-view nights with ground at or below 0 °C: 0, so none to set against our calls.
- Our clear-view amber or red calls: 133, of which 0 had ground at or below 0 °C at the passes.

### T7: our calls on the mornings IMD reported observed ground frost

IMD's press releases carry an observed ground-frost line, for a subdivision that holds one of our
stations, on 52 mornings: 12 in 2023-24, 12 in 2024-25, 28 in 2025-26, none in 2022-23. Five
fall in January 2024, when we have no archived forecast to score. The other 47 give 53
station-nights. The full list, with the quote and source link for each, is in
`training/groundcheck/imd_ground_frost.json`, and our calls for each in `imd_check.json`.

The four mornings that name a plains subdivision:

| Morning (IMD) | Subdivisions named | Station | Our call (chance) | Air minimum | Satellite night minimum |
|---|---|---|---|---:|---|
| 2024-01-25 | East Madhya Pradesh, Uttarakhand | Satna | green (0.1 %) | 6.5 °C | no clear view |
| 2024-01-25 | East Madhya Pradesh, Uttarakhand | Dehradun | green (9.6 %) | 4.0 °C | no clear view |
| 2024-12-16 | East Madhya Pradesh, East Rajasthan | Satna | green (1.9 %) | 6.0 °C | no clear view |
| 2024-12-16 | East Madhya Pradesh, East Rajasthan | Ajmer | green (0.1 %) | 7.3 °C | 8.7 °C |
| 2024-12-16 | East Madhya Pradesh, East Rajasthan | Jaipur | green (0.1 %) | 7.4 °C | no clear view |
| 2024-12-17 | West Madhya Pradesh | Gwalior | green (4.0 %) | 5.0 °C | 6.2 °C |
| 2024-12-21 | Punjab, Uttarakhand | Amritsar | amber (49.4 %) | 4.7 °C | no clear view |
| 2024-12-21 | Punjab, Uttarakhand | Ludhiana | amber (23.4 %) | 5.6 °C | 8.9 °C |
| 2024-12-21 | Punjab, Uttarakhand | Patiala | green (14.6 %) | 5.3 °C | 7.0 °C |
| 2024-12-21 | Punjab, Uttarakhand | Dehradun | green (12.4 %) | 5.6 °C | no clear view |

At every plains station in a named subdivision, the air minimum stayed above 4.0 °C; our calls
were amber at Amritsar (49.3 %) and Ludhiana (23.4 %) on 21 Dec 2024 and green elsewhere. IMD
says frost was seen "at isolated places" or "in isolated pockets" somewhere in the subdivision, so
this is not a contradiction. It does show the limit of a station stand-in: frost forms in fields
and low ground that are colder than the station.

The 48 mornings that name only Uttarakhand, where our station is Dehradun (a valley town at about
650 m). The lines that name a place name hill stations (Mukteshwar, Tehri). At Dehradun our call
was green on 40 of the 43 scored mornings and amber on 3. The air minimum was 4.0 °C or below on
none of them (4.3 °C at the lowest), and the satellite had no clear view on any.

<details><summary>Each Uttarakhand-only morning</summary>

| Morning (IMD) | Dehradun: our call (chance) | Air minimum | Satellite night minimum |
|---|---|---:|---|
| 2024-01-10 | not scored (no archived forecast for that night) | | |
| 2024-01-11 | not scored (no archived forecast for that night) | | |
| 2024-01-18 | not scored (no archived forecast for that night) | | |
| 2024-01-19 | not scored (no archived forecast for that night) | | |
| 2024-01-20 | not scored (no archived forecast for that night) | | |
| 2024-01-21 | green (6.1 %) | 6.2 °C | no clear view |
| 2024-01-26 | green (0.6 %) | 6.9 °C | no clear view |
| 2024-02-02 | green (1.6 %) | 6.4 °C | no clear view |
| 2024-02-07 | green (0.5 %) | 6.0 °C | no clear view |
| 2024-02-08 | green (0.3 %) | 5.0 °C | no clear view |
| 2024-02-11 | green (0.0 %) | 8.4 °C | no clear view |
| 2024-12-11 | green (3.6 %) | 4.8 °C | no clear view |
| 2024-12-13 | amber (18.3 %) | 4.3 °C | no clear view |
| 2024-12-20 | green (3.9 %) | 5.9 °C | no clear view |
| 2025-01-07 | green (0.4 %) | 7.4 °C | no clear view |
| 2025-01-08 | green (1.0 %) | 8.2 °C | no clear view |
| 2025-01-10 | green (2.0 %) | 9.1 °C | no clear view |
| 2025-01-11 | green (2.5 %) | 7.2 °C | no clear view |
| 2025-02-03 | green (0.1 %) | 8.1 °C | no clear view |
| 2025-02-06 | green (0.2 %) | 6.7 °C | no clear view |
| 2025-12-03 | green (0.1 %) | 7.6 °C | no clear view |
| 2025-12-04 | green (0.0 %) | 7.2 °C | no clear view |
| 2025-12-05 | green (0.0 %) | 7.3 °C | no clear view |
| 2026-01-02 | green (2.3 %) | 7.7 °C | no clear view |
| 2026-01-05 | green (10.4 %) | 8.0 °C | no clear view |
| 2026-01-06 | green (1.7 %) | 6.2 °C | no clear view |
| 2026-01-07 | green (12.9 %) | 5.7 °C | no clear view |
| 2026-01-08 | amber (37.9 %) | 4.4 °C | no clear view |
| 2026-01-09 | amber (17.7 %) | 4.6 °C | no clear view |
| 2026-01-10 | green (6.1 %) | 6.2 °C | no clear view |
| 2026-01-11 | green (7.8 %) | 6.0 °C | no clear view |
| 2026-01-12 | green (3.2 %) | 4.8 °C | no clear view |
| 2026-01-13 | green (2.7 %) | 6.5 °C | no clear view |
| 2026-01-14 | green (4.1 %) | 5.3 °C | no clear view |
| 2026-01-15 | green (4.2 %) | 4.8 °C | no clear view |
| 2026-01-16 | green (1.0 %) | 5.6 °C | no clear view |
| 2026-01-19 | green (1.1 %) | 5.9 °C | no clear view |
| 2026-01-20 | green (0.2 %) | 7.9 °C | no clear view |
| 2026-01-21 | green (0.3 %) | 7.7 °C | no clear view |
| 2026-01-22 | green (0.3 %) | 7.2 °C | no clear view |
| 2026-01-29 | green (2.3 %) | 9.0 °C | no clear view |
| 2026-02-04 | green (0.2 %) | 8.8 °C | no clear view |
| 2026-02-05 | green (0.1 %) | 9.0 °C | no clear view |
| 2026-02-07 | green (0.0 %) | 9.0 °C | no clear view |
| 2026-02-08 | green (0.0 %) | 9.2 °C | no clear view |
| 2026-02-11 | green (0.0 %) | 9.6 °C | no clear view |
| 2026-02-14 | green (0.0 %) | 11.6 °C | no clear view |
| 2026-02-28 | green (0.0 %) | 12.6 °C | no clear view |

</details>

### Secondary checks (declared in advance, labelled secondary)

- **S1, −1.0 °C instead of 0.0 °C:** also 0 nights, since no good reading was at or below 0 °C.
- **S2, 3×3 median:** also 0 nights.

| | Station-nights | With a clear view | Ground at or below 0 °C (satellite) | Share of clear-view nights |
|---|---:|---:|---:|---:|
| Called green | 6300 | 1472 | 0 | 0.0 % |
| Called amber | 384 | 99 | 0 | 0.0 % |
| Called red | 96 | 31 | 0 | 0.0 % |
| Air minimum 4.0 °C or below | 248 | 46 | 0 | 0.0 % |
| Air minimum above 4.0 °C | 6532 | 1556 | 0 | 0.0 % |

- **S3, relaxed quality (also "other quality" pixels with LST error of 2 K or less):**

| | Station-nights | With a clear view | Ground at or below 0 °C (satellite) | Share of clear-view nights |
|---|---:|---:|---:|---:|
| Called green | 6300 | 4716 | 15 | 0.3 % |
| Called amber | 384 | 256 | 9 | 3.5 % |
| Called red | 96 | 76 | 5 | 6.6 % |
| Air minimum 4.0 °C or below | 248 | 211 | 21 | 10.0 % |
| Air minimum above 4.0 °C | 6532 | 4837 | 8 | 0.2 % |

With the looser quality rule, 29 station-nights show ground at or below 0 °C. The share rises
from green (0.3 %) to amber (3.5 %) to red (6.6 %), and is 10.0 % on cold nights against 0.2 % on
others, which is the same direction as our calls. It is weak evidence: 26 of the 29 are at one
station (Churu), and 5 of those fall on nights whose air minimum was above 8 °C. That points to
pixels the product was unsure about (undetected fog or cloud reads cold) rather than frost.

## Limits

- **Time.** The passes are around 21:00–22:30 IST (Terra) and 02:00–04:00 IST (Aqua). The
  coldest moment is near dawn. Ground that freezes after the Aqua pass is never seen, and that
  alone could explain the zero.
- **Clear sky only.** Fog and cloud nights give no reading, and the quality flags reject most
  pixels on cold nights (47 of 248 seen).
- **Mixed pixels.** A 1 km pixel mixes fields, roads, buildings and water. Several stations sit at
  airfields or inside towns (Safdarjung is in central Delhi), which run warmer than open fields.
- **What LST is.** It is the skin temperature of whatever the pixel sees (soil, crop canopy,
  roofs), not a leaf, and it carries its own error of around 1 K or more.
- **0 °C is not frost.** Frost also needs moisture. Ground at or below 0 °C is "frost conditions",
  never "frost observed", and frost can form on leaves when the pixel average is above 0 °C.
- **Station position.** Coordinates are rounded to about 0.01°, so the pixel may be next to the
  instrument's.
- **IMD lines.** They cover a whole subdivision ("isolated places"), name no station, only report
  presence (a missing line does not mean no frost), are absent in 2022-23, and are mostly about
  hill places in Uttarakhand.

## What may truthfully be said

1. "We looked for an independent check of frost on the ground. Free satellite night temperatures
   of the ground cover all 20 stations, but the satellites pass around 10 pm and 2 to 3 am, hours
   before the coldest moment, and see the ground clearly on only about one night in four."
2. "On the 1,752 station-nights they saw clearly, the ground was never at or below 0 °C at those
   hours, on red nights or any other. So this check can neither confirm nor rule out the frost our
   4-degree line stands in for."
3. "IMD's bulletins report observed ground frost on 52 mornings for regions holding our stations,
   almost all in Uttarakhand's hills. On the four mornings that named plains regions, none of our
   plains stations there was at 4 degrees or below: frost was 'at isolated places', not at the
   station."

Do not say that the satellite confirmed, observed or ruled out frost, or that it shows our calls
are right or wrong.

## Reproduce

From `services/forecast/training/groundcheck/` (its own virtualenv; no account, no keys):

```
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -I fetch_lst.py --check   # the byte-range reader equals GDAL on four tiles
.venv/bin/python -I fetch_lst.py           # ~2,150 tile-days, about 12,000 small requests at 5 per second
.venv/bin/python -I build.py               # ground_check_nights.csv, ground_check_summary.json, tables
.venv/bin/python -I imd_check.py           # imd_check.json, T7
```

Raw pixels are cached under `data/raw/` (not committed, about 10 MB). The test
`services/forecast/tests/test_ground_check.py` checks that the tables here equal the result file.
