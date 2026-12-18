# Frost model `emos-v1`: how to reproduce, plus detail beyond the model card

The summary, the headline results, the band-line rule, the December retro and the limits are in
`../MODEL_CARD.md`. What may be said is in `docs/claims.md` (section "Model"). Every number
below is printed by `report.py` under the label shown; none is estimated. Regenerated
18 Dec 2026.

## Reproduce

```
uv venv -p 3.12 .venv && uv pip install --python .venv/bin/python numpy scipy pandas requests pytest
.venv/bin/python download.py      # Meteostat + Open-Meteo archives (about 10 min; HTTP 429 if fast)
.venv/bin/python fetch_truth.py   # SYNOP minima via OGIMET (about 100 calls, 10 s apart; retry 501s by re-running)
.venv/bin/python fit_emos.py      # fit, validate, write every model/ file (about 10 s)
.venv/bin/python retro.py         # December 2026 retro -> model/retro/2026-12.json
.venv/bin/python report.py        # every number, one labelled line each
```

- **Caching:** raw downloads go to `<repo>/data/raw/` (gitignored), so reruns are free.
- **Options:** `fit_emos.py --truth meteostat` rebuilds the older Meteostat-truth version. The
  band lines are `AMBER_LINE` / `RED_LINE` in `../model/emos.py`.
- **Tests:** `tests/test_emos.py`, `tests/test_model_files.py` and `tests/test_truth_sources.py`.
  They check that every stored night can be re-scored exactly from its stored inputs and
  coefficient file.

## Data coverage (measured 17–18 Dec 2026)

- **Forecast archive** (Open-Meteo previous-runs API, `*_previous_day1`):
  - Temperature goes back to Dec 2022. Humidity, cloud, wind and precipitation start in early
    2024; before that they come from the historical-forecast API.
  - `best_match` equals `gfs_seamless` up to 28 Dec 2023 and is a newer blend from 20 Jan 2024.
  - 29 Dec 2023 – 19 Jan 2024 is missing (440 station-nights).
- **Truth:**
  - SYNOP 03 UTC minimum for 6,694 nights; Meteostat fallback for 86 (`truth.sourceCounts`).
  - Meteostat vs SYNOP on 6,554 pairs: mean +0.33 °C, mean absolute 0.97 °C. 115 nights cold
    only by SYNOP and 46 cold only by Meteostat (`truth.synop.`).
  - The Meteostat values seen to be wrong: Churu 0.0 vs SYNOP −2.5 / −2.5 / −2.7 °C, and
    Sri Ganganagar −0.6 vs SYNOP 3.5 °C (`truth.row.`).
- **METAR feed:** a 480-hour request returned only the last ~400 reports, about 8.5 days for a
  half-hourly airport. METAR is a whole-degree fallback only.

## Detail not in the card

**Per-station minimum error, unseen station (raw → model, °C; `station.<wmo>.mae`):**
Amritsar 1.87 → 1.40 · Ludhiana 1.64 → 1.43 · Patiala 1.50 → 0.95 · Ambala 1.26 → 1.55 ·
Chandigarh 2.09 → 1.21 · Dehradun 2.16 → 1.14 · Sri Ganganagar 1.76 → 1.13 · Hisar 3.15 → 2.04 ·
Bikaner 2.63 → 1.66 · Churu 3.79 → 2.44 · Palam 2.22 → 0.97 · Safdarjung 3.82 → 1.90 ·
Bareilly 1.88 → 1.03 · Jodhpur 1.68 → 1.37 · Ajmer 1.43 → 1.49 · Jaipur 1.60 → 1.36 ·
Gwalior 2.09 → 1.13 · Lucknow 1.75 → 1.23 · Jhansi 1.65 → 0.93 · Satna 1.31 → 1.02.

**Sensitivity (unseen stations; `sens.`):**

| Setting | Brier skill |
|---|---|
| L2 penalty 0 | +0.215 |
| L2 penalty 0.005 (used) | +0.219 |
| L2 penalty 0.05 | +0.187 |
| Two clean winters only (train on one, test on the other) | +0.292 |

**Correction weight chosen by leave-one-winter-out (`loopWeight.`):**
- Temperature readings: Brier skill +0.41 / +0.43 / +0.43 / +0.43 at weights 0.1 / 0.2 / 0.3 /
  0.5. The lowest Brier score is at 0.3, which was chosen.
- Yes/no reports: +0.33 / +0.35 / +0.37 / +0.39. Chosen: 0.5.
- Base model: +0.235.

**Strictest backtest of the correction (both town and winter unseen; `loop.strips.`):**

| Variant | Brier skill |
|---|---|
| Base | +0.23 |
| Temperature readings | +0.44 |
| Yes/no reports | +0.34 |

These strips use weight 0.1.

**January 2023 replay** (`model/replay/2023-01-16.json`; not the hero any more):
- 50 areas, scored by a model fitted without winter 2022-23 (`replay.coefficients`). All 50 are
  red on 15–17 Jan; on 18 Jan, 1 red, 42 amber and 7 green (`replay.2023-01-1*`).
- Official minima for the night of 16 Jan: Hisar −1.3, Churu −2.7, Amritsar 1.4, Ludhiana 1.6,
  Patiala 2.0, Sri Ganganagar 2.8, Safdarjung 2.4 °C. Ambala 5.2, Chandigarh 5.7, Palam 4.8
  and Jaipur 5.2 °C stayed above the line, although their areas show red (`replay.truth.`).
- Its inputs are GFS-era with stitched humidity, cloud and wind, which is why it is not the hero.

## Files

**Model files (`../model/`):**
- `coefficients.json`: the final model.
- `coefficients_holdout/`: 24 strip fits plus `all-stations_2022-23.json`.
- `accuracy.json`: every table.
- `season/` and `season_extra/`: 20 towns × 4 winters.
- `season_index.json`: the wall totals.
- `retro/2026-12.json`.
- `replay/2023-01-16.json`.
- `emos.py`: inference, bands and the correction.
- `truth_sources.py`: morning truth via SYNOP or METAR, stdlib only.

**Training scripts (this folder):** `download.py`, `fetch_truth.py`, `fit_emos.py`, `retro.py`,
`report.py`.
