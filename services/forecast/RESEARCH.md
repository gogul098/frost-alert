# Research note: what the literature says, what we will test, and the rule for adopting a change

Written for `emos-v1` (see `MODEL_CARD.md`, `training/MODEL_RESULTS.md`). The question: can any
published method beat the current model on our data, by a margin larger than the noise? Nothing in
this file is a result. The "Results" section at the bottom is empty until the tests are run.

## Related work

Every source below was opened on 18 Dec 2026 (the URL is the page read; where only an abstract page
was reachable, the method line comes from the abstract). "Fit" is the match to our setting: 248 cold
nights (3.7%), 20 stations, 4 winters, one deterministic forecast, optionally an ensemble.

### Post-processing of temperature forecasts

1. Gneiting, Raftery, Westveld, Goldman (2005). Calibrated probabilistic forecasting using ensemble
   model output statistics and minimum CRPS estimation. *Monthly Weather Review* 133, 1098-1118.
   https://sites.stat.washington.edu/raftery/Research/PDF/gneiting2005.pdf
   Mean is a bias-corrected linear combination of members, variance is linear in ensemble variance,
   coefficients minimise CRPS. Trained on a short rolling window per station (PDF text was not
   extractable; method from the abstract record). Fit: this is our current model; strong for small data.
2. Vannitsem et al. (2020 preprint; *Bull. AMS* 2021). Statistical postprocessing for weather
   forecasts: review, challenges and avenues. https://arxiv.org/abs/2004.06582v1
   Review, simple bias correction to distribution methods, including model changes that break fits.
   Fit: names our main weakness (forecast-source change).
3. Rasp, Lerch (2018). Neural networks for post-processing ensemble weather forecasts. *Monthly
   Weather Review* 146, 3885-3900. https://arxiv.org/abs/1805.09091v1
   A network predicts distribution parameters, trained on CRPS, with station embeddings; beat
   benchmarks for German 2 m temperature. Large data (no count on the abstract page).
   Fit: poor; needs far more events than 248.
4. Schulz, Lerch (2021 preprint). Machine learning methods for postprocessing ensemble forecasts of
   wind gusts: a systematic comparison. https://arxiv.org/abs/2106.09512
   Eight methods compared on six years, 175 stations; extra predictors gave significant gains and
   local networks won. Fit: "add predictors" transfers; the winners need about 100x our rows.
5. Taillardat, Mestre, Zamo, Naveau (2016). Calibrated ensemble forecasts using quantile regression
   forests and EMOS. *Monthly Weather Review*.
   https://bibliotheque.meteo.fr/pub/DOC00036367-calibrated-ensemble-forecasts-using-quantile-regre.html
   Non-parametric forest distribution that takes extra predictors; beat EMOS for temperature and wind
   on a 35-member ensemble. Fit: weak; a leaf with a few cold nights cannot estimate a 3.7% event.

### Frost and minimum temperature

6. Talsma, Solander, Mudunuru, Crawford, Powell (2023). Frost prediction using machine learning and
   deep neural network models. *Frontiers in AI* 5, 963781. https://pmc.ncbi.nlm.nih.gov/articles/PMC9878450/
   Random forest, deep and convolutional networks predict the overnight minimum at 6-48 h (RMSE 1.7-3.2 C;
   bias-corrected HRRR 3.05 C at 6 h). One station, about 10 years of hourly data, no event count.
   Fit: recent observed temperature carried most of the short-range signal, which supports using
   the previous morning's observed minimum. Single site, so weak evidence.
7. Barooni, Ziarati, Barooni (2024). Frost prediction using machine learning methods in Fars
   Province. https://arxiv.org/abs/2401.11462v1
   GRU, TCN and XGBoost forecast next-day minimum temperature; XGBoost best, all beat FAO empirical
   formulas. Data size not on the abstract page. Fit: supports trying boosting; no calibration shown.
8. Snyder, de Melo-Abreu (2005). Frost protection: fundamentals, practice and economics, vol. 1,
    forecasting chapter. FAO. https://www.fao.org/4/y7223e/y7223e07.htm
    Radiation frost is a clear, calm night; cooling is fastest around sunset and slows after; night-time
    dew-point change is highly variable. It gives no forecast formula. Fit: justifies cloud, wind and
    dew-point terms; nothing ready to test.

No peer-reviewed study of North Indian minimum temperature or fog-driven cold nights could be opened,
so none is relied on. That is a gap, not a solved problem. Our own failure: on fog and radiation
nights the forecast ran about 4 C warm.

### Fog and rare events

9. Kneringer, Dietz, Mayr, Zeileis (2017 working paper). Probabilistic nowcasting of low-visibility
    procedure states at Vienna airport in the cold season. https://econpapers.repec.org/RePEc:inn:wpaper:2017-21
    Ordered logistic regression beat persistence and human forecasters on ranked probability score, 30 min
    to 2 h ahead. Data size not on the page. Fit: a simple logistic model handles rare fog well; lead too short.
10. Messner, Mayr, Wilks, Zeileis (2013 working paper). Extending extended logistic regression for
    ensemble post-processing. https://econpapers.repec.org/RePEc:inn:wpaper:2013-32
    Threshold as a predictor gives a full distribution; censored regression gave the best full
    distributions; two European sites, ECMWF ensemble. Fit: good; nearby thresholds add events.
11. King, Zeng (2001). Logistic regression in rare events data. *Political Analysis* 9(2), 137-163.
    https://econpapers.repec.org/RePEc:cup:polals:v:9:y:2001:i:02:p:137-163_00
    Standard logistic regression can underestimate rare-event probabilities. Fit: expect and check
    under-forecasting of the 4 C event by any logistic model.
12. Niculescu-Mizil, Caruana (2005). Predicting good probabilities with supervised learning. *ICML*,
    625-632. https://mlanthology.org/icml/2005/niculescumizil2005icml-predicting
    Boosted trees distort probabilities; Platt scaling or isotonic regression repairs them. Mostly large
    benchmark sets. Fit: calibrate trees; with 248 events prefer Platt over isotonic.

### Scoring and verification

13. Gneiting, Ranjan (2011). Comparing density forecasts using threshold- and quantile-weighted scoring
    rules. *J. Business & Economic Statistics* 29(3), 411-422.
    https://econpapers.repec.org/RePEc:taf:jnlbes:v:29:y:2011:i:3:p:411-422
    Weighted CRPS that stresses a tail and stays proper. Fit: basis for fitting EMOS to the cold tail.
14. Siegert (2013 preprint). Variance estimation for Brier score decomposition.
    https://arxiv.org/abs/1303.6182
    Sampling variance of reliability, resolution and uncertainty. Fit: reliability in bins of 26 nights
    is very noisy, which shapes the decision rule.
### Where historical ensemble data can come from

15. Open-Meteo docs: Ensemble API (https://open-meteo.com/en/docs/ensemble-api), Ensemble Mean API
    (https://open-meteo.com/en/docs/ensemble-mean-api), Previous Runs API
    (https://open-meteo.com/en/docs/previous-runs-api). Members are kept three days; stored means and
    spreads are "most available since March 2026"; most previous-runs models start January 2024 and the
    page does not say ensembles are included. A live test (18 Dec 2026) for 2024 and 2025 dates returned
    "start_date out of allowed range from 2026-09-16". So no Open-Meteo ensemble exists for our four
    winters. The model table lists 51 members (ECMWF IFS) and 31 (GFS) and never 82; the 82 in our
    notes is probably 51 + 31 (unconfirmed).
16. NOAA GEFS on the AWS Open Data registry. https://registry.opendata.aws/noaa-gefs
    21 members, four runs a day, to 16 days, public bucket `noaa-gefs-pds`, no sign-in. The page gives
    no dates or format; a search result (not opened) says the archive starts in 2017 as GRIB2.
    Usable for all four winters at the cost of GRIB2 downloads. See C6.

## What we will test and why

Reference points: `emos-v1`, the rule "forecast minimum <= 5 C", and C0 (a two-parameter logistic model on
the forecast minimum alone, so any gain is measured against the simplest model that works). C0 is a
reference, not a candidate. Overfit risk is a judgment about 248 events (119 on today's source).

- **C1. EMOS with fog/radiation-night inputs.** Same Gaussian model and fit, plus the forecast 20:00
  temperature (for dew-point depression), the previous morning's observed official minimum, that
  morning's forecast error, and a "missing" flag; spread also depends on dew-point depression. Why: our
  failure is fog and radiation nights; Talsma et al. found recent observed temperature carried most of
  the short-range signal; the existing adaptive correction (off since December) used the same
  information with a fixed update rule, here the coefficient is learned from four winters. Risk: low
  to medium (3 added slopes).
- **C2. EMOS fitted with a threshold-weighted CRPS.** Same inputs and export; the loss counts only the
  part of the distribution at or below 8 C (Gneiting and Ranjan 2011). Why: the event is the tail, yet
  the current fit spends most of its weight on warm nights. Risk: low.
- **C3. Extended logistic regression at 4 C, pooled over thresholds 2, 3, 4, 5, 6 C**, threshold as a
  predictor, C1 inputs, L2 penalty 0.005. Why: Messner et al. and King and Zeng; no Gaussian assumption,
  and nearby thresholds add events. Risk: medium.
- **C4. `emos-v1` followed by Platt scaling** (two parameters, fitted on out-of-fold training
  predictions), plus a variant with isotonic regression (at most 12 steps). Why: red says about two
  thirds and delivers about half. Isotonic risk is high (26 red nights on today's source); expected to
  lose to Platt.
- **C5. Gradient-boosted trees, logistic loss at 4 C, monotone constraints.** C1 inputs plus coordinates.
  Fixed: depth 2, 150 trees, learning rate 0.05, at least 40 nights per leaf, subsample 0.7; the chance
  may not fall when forecast minimum, dew point or wind falls. Why: Barooni et al. and Schulz and Lerch;
  Niculescu-Mizil and Caruana say calibrate trees (so also reported with Platt). Risk: high. It is the
  machine-learning check.
- **C6. C1 plus GEFS spread** (run only if C1 is not worse than `emos-v1` on LOWO). Input: standard
  deviation over 21 GEFS members of the 18:00-08:00 minimum 2 m temperature at the nearest 0.5 degree
  point, from the 12 UTC run on D, entered in the mean and the spread. Why: the only way to test
  ensemble spread on all four winters (item 16). A gain would need a matching live feed before use,
  otherwise it is "research only". Risk: medium.

Not tested, and listed as "not run" in the results: Bayesian model averaging (needs several comparable
members), a neural distributional network (needs far more rows), quantile regression forests (leaf size
at a 3.7% event), analog methods (need a long reforecast), station partial pooling (Lerch and Baran, JRSS C 2017, https://arxiv.org/abs/1509.03521; our designs hold the
station out, so a station effect can never be estimated for it and the test cannot reward it).

## Pre-registered protocol

Registered 18 Dec 2026, 19:31 IST, before any candidate was fitted.

### Data and inputs

- Existing files only: `data/raw/station_nights.csv` from `training/download.py` and `fetch_truth.py`:
  20 stations, winters 2022-23 to 2025-26, 6,780 station-nights, 248 cold; truth is the official 08:30
  IST SYNOP minimum (Meteostat for 86 nights); event is minimum <= 4.0 C. No change to truth, labels,
  stations or dates. "Today's forecast source" = nights from 20 Jan 2024 on (about 4,420 nights, 119 cold).
- New download, C6 only: GEFS 2 m temperature from the public `noaa-gefs-pds` bucket, 12 UTC run, 20
  grid points, 1 Dec to 28 Feb of four winters, cached in `data/raw/gefs/`. C1, C3, C5 need none:
  20:00 temperature is in the hourly forecast already downloaded and `obs_tmin_same` is in the truth table.
- Allowed inputs are those known by 16:30 IST on evening D (target = official minimum on the morning of
  D+1): the existing previous-day forecast variables, forecast 20:00 temperature, coordinates, day-of-year
  terms, `src_gfs`; the official minimum observed on the morning of D and that morning's forecast error;
  for C6, GEFS runs initialised at or before 12 UTC on D.
- Not allowed: any observation dated D+1 or later, any forecast issued after 16:30 IST on D, a
  Meteostat value for D+1, anything fitted on December 2026. A unit test, written before fitting, must
  fail if a feature's source timestamp is later than evening D. A missing observation of D becomes zero
  plus flag 1, the same in every fold.

### Splits (identical to `emos-v1`)

- Leave one station out (20 folds), leave one winter out (4), and leave one station and winter out (the
  80 strips). Import the fold logic from `training/fit_emos.py` (`cross_validate`, `season_strips`).
- First reproduce `emos-v1` with the same code: Brier skill +0.22 (LOSO), +0.24 (LOWO), +0.24 (LOSO,
  today's source); 145 of 248 caught on the wall; 47 / 55 / 51 caught against the rule's 49 at 117
  alerts. If skill differs by more than 0.005 or any count differs, stop and fix the harness.
- Hyperparameters are the fixed values above; nothing is tuned on a test fold. The only inner fit
  allowed is Platt/isotonic on out-of-fold training predictions. Every candidate is scored on every
  design, on all nights and on the source subset. The decision uses LOSAW on the source subset.

### Primary metric and decision rule (fixed now)

Primary: Brier skill at 4.0 C on LOSAW, today's source, with the same reference as `emos-v1` (training
cold rate). Adopt a candidate only if all of 1-6 hold. Ties and anything unclear keep `emos-v1`.

1. Brier skill gain over `emos-v1` of at least +0.03. Reason: changing the L2 penalty tenfold moved
   the current skill by 0.03 (0.219 to 0.187), so a smaller gain is inside tuning noise.
2. The gain's one-sided 1% lower bound is above zero (bootstrap below). Six candidates are tried, so 5%
   is divided by six and rounded down.
3. At equal alerts (the rule's alert count on the same nights, 117 on the source subset; top chances,
   ties broken by station then date) it catches at least 3 more cold nights than both `emos-v1` and the
   rule. Three is about 6% of the 49 the rule catches.
4. Reliability not worse in the 15-50% bin and the 50%-and-above bin, pooled over the source subset:
   |said minus happened| for the candidate is at most that of `emos-v1` plus 0.03. If a candidate has
   fewer than 15 nights at 50% or above, use 30% or above for both models.
5. No harm elsewhere: skill gain not negative on LOSO and LOWO (source subset), and no fewer cold nights
   caught than `emos-v1` on the wall at the amber line.
6. It exports under the runtime limits below.

If two pass, take the one with fewer parameters, then the larger LOSAW gain. If none passes, `emos-v1`
stays and the null result is published.

### Uncertainty (one run, seed 20261218)

- Paired block bootstrap, 10,000 resamples. Block = station-winter (up to 80; fewer on the source
  subset). Resample blocks, recompute both models' Brier scores and the reference on the same blocks,
  take the difference in skill. Equal-alert catch differences use the same blocks with the alert set fixed.
- Sensitivity: block = calendar night (all stations together), because cold nights cluster on the same
  dates. Condition 2 must hold under both versions.
- Expect wide intervals: 119 cold nights from a handful of spells. Reliability bins of about 26 nights
  are noisy (item 14), hence the tolerance and fallback in condition 4.

### December 2026 check

`model/retro/2026-12.json` (1-17 Dec, 3 cold mornings) is scored once, for the chosen model and
`emos-v1` only, after the choice. It is never used to select, tune or break a tie. With no chosen
model, nothing new is scored on it.

### Runtime and export

Inference runs in AWS Lambda on the Python standard library (no numpy), from one JSON file, under 50 ms
per area (file load excluded). Export: C1, C2, C3 as coefficient JSON in the `emos-v1` schema with the
new feature names (C3 adds the threshold term; one `erf` or logistic per area); C4 adds two Platt numbers
or at most 12 breakpoints; C5 is a JSON list of trees (feature, split, left and right values), summed
and passed through a logistic (150 trees of depth 2 is under 1,000 comparisons); C6 is C1 plus a live
GEFS reader. The builder shows that the stdlib code reproduces the training code to 1e-6 and times 1,000 areas.

### What gets reported, whatever the outcome

- Every candidate run or considered, with settings, number of runs, seed, commit and all rows of the
  tables below, winners and losers, and those not run with the reason.
- If it happens: "We tried N published methods; none beat the simple model by our rule." Gains that
  missed the rule are shown but not called improvements.
- Any change to this protocol: date, reason, and whether before or after seeing test scores; changes
  after seeing test scores do not count towards adoption.
- Run log (dates, times, commit, seed) and the limits: 248 events (119 on today's source) from four winters; an archive missing 29 Dec 2023 to
  19 Jan 2024; air temperature at 1.5-2 m is not ground frost.

## Results

Run once on Fri 18 Dec 2026, 19:44:44 to 19:47:45 IST, seed 20261218, 10,000 bootstrap resamples, at
commit 4fb89fe (this protocol) with the benchmark code uncommitted in `training/experiments/`
(numpy 2.5.5, pandas 3.1.2, scipy 1.18.1, lightgbm 4.7.0, Python 3.12.16). Every number below is in
`training/experiments/results.json`. `python3 training/experiments/print_results.py` prints them
with stable `bench.*` labels, and the tables are the output of `training/experiments/results_tables.py`.
The leakage test (`tests/test_benchmark_leakage.py`) was written, and passed, at 19:40 IST, before
any candidate was fitted. Nothing in this section changes the protocol above.

### Baseline reproduced

The harness imports the data, truth, model and fold code from `fit_emos.py`. It reproduced `emos-v1`
exactly. Brier skill was +0.2190 (LOSO), +0.2346 (LOWO) and +0.2198 (LOSAW) on all nights, and
+0.2410 (LOSO) and +0.2552 (LOWO) on today's source, all equal to `model/accuracy.json` at four
decimals. On the wall it caught 145 of 248 with 480 alerts. At 117 alerts it caught 47 / 55 / 51,
against the rule's 49. LOSAW on today's source, the deciding test, had not been published before:
+0.2403. On every design, the harness's `emos-v1` predictions equal `fit_emos`'s to 1e-12.

### Decision

**C1 meets all six conditions and no other candidate does, so the rule picks C1** (clause: "Adopt a
candidate only if all of 1-6 hold". With one candidate passing, no tie-break is needed). C1 is
exported in `training/experiments/export/` but not deployed. `model/coefficients.json` and every
other file the app reads are unchanged. Switching is the lead's decision.

C1 on the deciding test (LOSAW, today's source):
1. Brier skill +0.353 against `emos-v1`'s +0.240, a gain of +0.113 (needs +0.03).
2. The gain's 1% lower bound is +0.008 with station-winter blocks and +0.047 with date blocks. Both
   are above zero, the first only just.
3. At the rule's 117 alerts it caught 65 cold nights, against 51 for `emos-v1` and 49 for the rule
   (needs 54).
4. Reliability: in the 15-50% bin it said 27% and 26% happened (gap 0.016, against `emos-v1`'s
   0.003). In the 50%+ bin it said 71% and 67% happened (gap 0.033, against 0.046). Both are inside
   the +0.03 tolerance.
5. The gain is +0.114 on LOSO and +0.105 on LOWO (today's source). On the wall at 15% it caught 175
   of 248, against 145.
6. Export: a 3,766-byte JSON file in the `emos-v1` schema. The standard-library inference matches
   the training code to within 4e-15 over all 6,780 nights, takes 0.004 ms per area over 1,000 areas, and
   `model/emos.py` `predict` reads the file unchanged.

Why the others failed (LOSAW, today's source):
- **C2** (tail-weighted CRPS): lost skill (-0.026) and caught fewer at equal alerts (46 against 51).
  It failed 1-5.
- **C3** (extended logistic): gain +0.070 and 63 caught, but it failed condition 4, as King and Zeng
  warn. In the 50%+ bin it said 61% and 79% happened (gap 0.18, against 0.05). In the 15-50% bin it
  said 25% and 34% happened.
- **C4** (Platt and isotonic recalibration of `emos-v1`): lost skill on every design (-0.041 and
  -0.034 here).
- **C5** (boosted trees): gain +0.051, but both 1% bounds were below zero (-0.042 and -0.028). It
  said 26% in the 15-50% bin when 33% happened, and caught 121 on the wall against 145. In-sample
  skill was +0.55 against +0.27 out of sample (all nights): it overfits.
- **C5 with Platt**: gain +0.029, under +0.03, with both bounds below zero.
- **C6**: not run (see deviation 11).
- Gains that missed the rule are shown in the tables but are not counted as improvements.

### Tables

All models, every design, all nights and today's source. Gains are in Brier skill, against
`emos-v1` on the same nights.

| Candidate | Design | Subset | Nights | Cold | Brier | Brier skill | Gain vs `emos-v1` | 1% bound, station-winter blocks | 1% bound, date blocks | AUC |
|---|---|---|---|---|---|---|---|---|---|---|
| `emos-v1` | LOSO | all | 6780 | 248 | 0.0277 | +0.219 | — | — | — | 0.912 |
| `emos-v1` | LOSO | source | 4420 | 119 | 0.0201 | +0.241 | — | — | — | 0.931 |
| `emos-v1` | LOWO | all | 6780 | 248 | 0.0272 | +0.235 | — | — | — | 0.920 |
| `emos-v1` | LOWO | source | 4420 | 119 | 0.0197 | +0.255 | — | — | — | 0.932 |
| `emos-v1` | LOSAW | all | 6780 | 248 | 0.0279 | +0.220 | — | — | — | 0.910 |
| `emos-v1` | LOSAW | source | 4420 | 119 | 0.0202 | +0.240 | — | — | — | 0.925 |
| 5 C rule | LOSO | all | 6780 | 248 | 0.0389 | -0.098 | -0.317 | -0.483 | -0.419 | 0.631 |
| 5 C rule | LOSO | source | 4420 | 119 | 0.0312 | -0.179 | -0.420 | -0.794 | -0.645 | 0.698 |
| 5 C rule | LOWO | all | 6780 | 248 | 0.0389 | -0.095 | -0.330 | -0.487 | -0.431 | 0.631 |
| 5 C rule | LOWO | source | 4420 | 119 | 0.0312 | -0.182 | -0.438 | -0.788 | -0.660 | 0.698 |
| 5 C rule | LOSAW | all | 6780 | 248 | 0.0389 | -0.089 | -0.309 | -0.470 | -0.410 | 0.631 |
| 5 C rule | LOSAW | source | 4420 | 119 | 0.0312 | -0.174 | -0.414 | -0.776 | -0.637 | 0.698 |
| C0 | LOSO | all | 6780 | 248 | 0.0297 | +0.163 | -0.056 | -0.117 | -0.110 | 0.836 |
| C0 | LOSO | source | 4420 | 119 | 0.0209 | +0.210 | -0.031 | -0.115 | -0.069 | 0.922 |
| C0 | LOWO | all | 6780 | 248 | 0.0302 | +0.150 | -0.084 | -0.165 | -0.145 | 0.789 |
| C0 | LOWO | source | 4420 | 119 | 0.0212 | +0.197 | -0.058 | -0.151 | -0.103 | 0.928 |
| C0 | LOSAW | all | 6780 | 248 | 0.0305 | +0.147 | -0.073 | -0.157 | -0.133 | 0.777 |
| C0 | LOSAW | source | 4420 | 119 | 0.0215 | +0.190 | -0.050 | -0.154 | -0.096 | 0.917 |
| Climatology | LOSO | all | 6780 | 248 | 0.0355 | +0.000 | -0.219 | -0.290 | -0.312 | n/a |
| Climatology | LOSO | source | 4420 | 119 | 0.0265 | +0.000 | -0.241 | -0.342 | -0.335 | n/a |
| Climatology | LOWO | all | 6780 | 248 | 0.0356 | +0.000 | -0.235 | -0.306 | -0.329 | n/a |
| Climatology | LOWO | source | 4420 | 119 | 0.0264 | +0.000 | -0.255 | -0.353 | -0.349 | n/a |
| Climatology | LOSAW | all | 6780 | 248 | 0.0358 | +0.000 | -0.220 | -0.294 | -0.314 | n/a |
| Climatology | LOSAW | source | 4420 | 119 | 0.0266 | +0.000 | -0.240 | -0.340 | -0.335 | n/a |
| C1 | LOSO | all | 6780 | 248 | 0.0217 | +0.388 | +0.169 | +0.084 | +0.112 | 0.960 |
| C1 | LOSO | source | 4420 | 119 | 0.0171 | +0.355 | +0.114 | +0.006 | +0.046 | 0.959 |
| C1 | LOWO | all | 6780 | 248 | 0.0215 | +0.395 | +0.161 | +0.084 | +0.106 | 0.960 |
| C1 | LOWO | source | 4420 | 119 | 0.0169 | +0.360 | +0.105 | +0.007 | +0.038 | 0.958 |
| C1 | LOSAW | all | 6780 | 248 | 0.0220 | +0.384 | +0.165 | +0.086 | +0.110 | 0.957 |
| C1 | LOSAW | source | 4420 | 119 | 0.0172 | +0.353 | +0.113 | +0.008 | +0.047 | 0.955 |
| C2 | LOSO | all | 6780 | 248 | 0.0279 | +0.214 | -0.005 | -0.031 | -0.028 | 0.914 |
| C2 | LOSO | source | 4420 | 119 | 0.0208 | +0.214 | -0.027 | -0.054 | -0.058 | 0.931 |
| C2 | LOWO | all | 6780 | 248 | 0.0271 | +0.238 | +0.003 | -0.030 | -0.024 | 0.925 |
| C2 | LOWO | source | 4420 | 119 | 0.0202 | +0.236 | -0.019 | -0.052 | -0.056 | 0.936 |
| C2 | LOSAW | all | 6780 | 248 | 0.0279 | +0.219 | -0.000 | -0.033 | -0.028 | 0.910 |
| C2 | LOSAW | source | 4420 | 119 | 0.0209 | +0.214 | -0.026 | -0.060 | -0.062 | 0.925 |
| C3 | LOSO | all | 6780 | 248 | 0.0227 | +0.359 | +0.140 | +0.064 | +0.082 | 0.959 |
| C3 | LOSO | source | 4420 | 119 | 0.0182 | +0.312 | +0.071 | -0.003 | +0.010 | 0.957 |
| C3 | LOWO | all | 6780 | 248 | 0.0228 | +0.357 | +0.123 | +0.052 | +0.062 | 0.960 |
| C3 | LOWO | source | 4420 | 119 | 0.0177 | +0.331 | +0.075 | +0.006 | +0.010 | 0.960 |
| C3 | LOSAW | all | 6780 | 248 | 0.0237 | +0.338 | +0.118 | +0.049 | +0.059 | 0.954 |
| C3 | LOSAW | source | 4420 | 119 | 0.0183 | +0.310 | +0.070 | +0.006 | +0.007 | 0.956 |
| C4-platt | LOSO | all | 6780 | 248 | 0.0278 | +0.217 | -0.002 | -0.019 | -0.020 | 0.908 |
| C4-platt | LOSO | source | 4420 | 119 | 0.0205 | +0.226 | -0.015 | -0.036 | -0.034 | 0.928 |
| C4-platt | LOWO | all | 6780 | 248 | 0.0277 | +0.222 | -0.013 | -0.048 | -0.046 | 0.922 |
| C4-platt | LOWO | source | 4420 | 119 | 0.0206 | +0.219 | -0.036 | -0.074 | -0.079 | 0.944 |
| C4-platt | LOSAW | all | 6780 | 248 | 0.0285 | +0.203 | -0.017 | -0.055 | -0.054 | 0.905 |
| C4-platt | LOSAW | source | 4420 | 119 | 0.0213 | +0.199 | -0.041 | -0.082 | -0.088 | 0.932 |
| C4-isotonic | LOSO | all | 6780 | 248 | 0.0277 | +0.219 | +0.000 | -0.018 | -0.014 | 0.892 |
| C4-isotonic | LOSO | source | 4420 | 119 | 0.0203 | +0.234 | -0.007 | -0.030 | -0.024 | 0.914 |
| C4-isotonic | LOWO | all | 6780 | 248 | 0.0279 | +0.214 | -0.020 | -0.043 | -0.048 | 0.899 |
| C4-isotonic | LOWO | source | 4420 | 119 | 0.0208 | +0.211 | -0.044 | -0.073 | -0.085 | 0.934 |
| C4-isotonic | LOSAW | all | 6780 | 248 | 0.0284 | +0.206 | -0.014 | -0.042 | -0.040 | 0.862 |
| C4-isotonic | LOSAW | source | 4420 | 119 | 0.0211 | +0.206 | -0.034 | -0.073 | -0.074 | 0.918 |
| C5 | LOSO | all | 6780 | 248 | 0.0225 | +0.365 | +0.146 | +0.062 | +0.089 | 0.955 |
| C5 | LOSO | source | 4420 | 119 | 0.0179 | +0.322 | +0.081 | +0.002 | +0.022 | 0.952 |
| C5 | LOWO | all | 6780 | 248 | 0.0243 | +0.317 | +0.082 | -0.021 | +0.011 | 0.945 |
| C5 | LOWO | source | 4420 | 119 | 0.0169 | +0.359 | +0.103 | -0.020 | +0.007 | 0.961 |
| C5 | LOSAW | all | 6780 | 248 | 0.0260 | +0.273 | +0.053 | -0.028 | -0.007 | 0.940 |
| C5 | LOSAW | source | 4420 | 119 | 0.0189 | +0.291 | +0.051 | -0.042 | -0.028 | 0.946 |
| C5-platt | LOSO | all | 6780 | 248 | 0.0226 | +0.364 | +0.145 | +0.053 | +0.088 | 0.956 |
| C5-platt | LOSO | source | 4420 | 119 | 0.0180 | +0.320 | +0.079 | -0.015 | +0.015 | 0.953 |
| C5-platt | LOWO | all | 6780 | 248 | 0.0239 | +0.327 | +0.093 | -0.012 | +0.024 | 0.944 |
| C5-platt | LOWO | source | 4420 | 119 | 0.0172 | +0.349 | +0.093 | -0.041 | +0.000 | 0.964 |
| C5-platt | LOSAW | all | 6780 | 248 | 0.0258 | +0.278 | +0.058 | -0.025 | +0.001 | 0.939 |
| C5-platt | LOSAW | source | 4420 | 119 | 0.0194 | +0.270 | +0.029 | -0.084 | -0.045 | 0.951 |
| C6 | — | — | — | — | — | not run | — | — | — | — |

Today's source only, where the rule's alert count is 117. Bootstrap: the 5th to 95th percentile of
the difference over station-winter blocks, with each model's alert set fixed.

| Candidate | Design | Alerts at 15% | Caught at 15% | False alarms per town-winter | Equal-alert count | Caught: candidate / `emos-v1` / 5 C rule | Difference vs best of the two (point, bootstrap) |
|---|---|---|---|---|---|---|---|
| `emos-v1` | LOSO | 206 | 69/119 | 2.28 | 117 | 47 / 47 / 49 | -2 (-11 to +0) |
| `emos-v1` | LOWO | 235 | 77/119 | 2.63 | 117 | 55 / 55 / 49 | +0 (-3 to +0) |
| `emos-v1` | LOSAW | 231 | 72/119 | 2.65 | 117 | 51 / 51 / 49 | +0 (-7 to +0) |
| 5 C rule | LOSO | 117 | 49/119 | 1.13 | 117 | 49 / 47 / 49 | +0 (-7 to +0) |
| 5 C rule | LOWO | 117 | 49/119 | 1.13 | 117 | 49 / 55 / 49 | -6 (-16 to +0) |
| 5 C rule | LOSAW | 117 | 49/119 | 1.13 | 117 | 49 / 51 / 49 | -2 (-12 to +0) |
| C0 | LOSO | 305 | 74/119 | 3.85 | 117 | 48 / 47 / 49 | -1 (-9 to +2) |
| C0 | LOWO | 354 | 82/119 | 4.53 | 117 | 49 / 55 / 49 | -6 (-16 to +0) |
| C0 | LOSAW | 364 | 83/119 | 4.68 | 117 | 49 / 51 / 49 | -2 (-14 to +3) |
| Climatology | LOSO | 0 | 0/119 | 0.00 | 117 | 0 / 47 / 49 | -49 (-75 to -29) |
| Climatology | LOWO | 0 | 0/119 | 0.00 | 117 | 10 / 55 / 49 | -45 (-71 to -23) |
| Climatology | LOSAW | 0 | 0/119 | 0.00 | 117 | 0 / 51 / 49 | -51 (-78 to -29) |
| C1 | LOSO | 223 | 85/119 | 2.30 | 117 | 66 / 47 / 49 | +17 (+4 to +28) |
| C1 | LOWO | 222 | 84/119 | 2.30 | 117 | 66 / 55 / 49 | +11 (-3 to +27) |
| C1 | LOSAW | 219 | 83/119 | 2.27 | 117 | 65 / 51 / 49 | +14 (-1 to +28) |
| C2 | LOSO | 128 | 50/119 | 1.30 | 117 | 46 / 47 / 49 | -3 (-10 to +0) |
| C2 | LOWO | 128 | 58/119 | 1.17 | 117 | 56 / 55 / 49 | +1 (-5 to +7) |
| C2 | LOSAW | 129 | 48/119 | 1.35 | 117 | 46 / 51 / 49 | -5 (-12 to -1) |
| C3 | LOSO | 222 | 85/119 | 2.28 | 117 | 62 / 47 / 49 | +13 (+1 to +23) |
| C3 | LOWO | 220 | 87/119 | 2.22 | 117 | 67 / 55 / 49 | +12 (-1 to +26) |
| C3 | LOSAW | 217 | 82/119 | 2.25 | 117 | 63 / 51 / 49 | +12 (-2 to +23) |
| C4-platt | LOSO | 235 | 71/119 | 2.73 | 117 | 47 / 47 / 49 | -2 (-11 to +0) |
| C4-platt | LOWO | 216 | 71/119 | 2.42 | 117 | 50 / 55 / 49 | -5 (-12 to +1) |
| C4-platt | LOSAW | 216 | 66/119 | 2.50 | 117 | 46 / 51 / 49 | -5 (-14 to +1) |
| C4-isotonic | LOSO | 179 | 67/119 | 1.87 | 117 | 45 / 47 / 49 | -4 (-15 to +3) |
| C4-isotonic | LOWO | 120 | 53/119 | 1.12 | 117 | 51 / 55 / 49 | -4 (-8 to -1) |
| C4-isotonic | LOSAW | 146 | 55/119 | 1.52 | 117 | 50 / 51 / 49 | -1 (-10 to +5) |
| C5 | LOSO | 198 | 79/119 | 1.98 | 117 | 63 / 47 / 49 | +14 (+2 to +24) |
| C5 | LOWO | 214 | 87/119 | 2.12 | 117 | 63 / 55 / 49 | +8 (-12 to +30) |
| C5 | LOSAW | 193 | 77/119 | 1.93 | 117 | 61 / 51 / 49 | +10 (-6 to +26) |
| C5-platt | LOSO | 234 | 83/119 | 2.52 | 117 | 62 / 47 / 49 | +13 (+1 to +23) |
| C5-platt | LOWO | 288 | 98/119 | 3.17 | 117 | 63 / 55 / 49 | +8 (-12 to +31) |
| C5-platt | LOSAW | 288 | 86/119 | 3.37 | 117 | 56 / 51 / 49 | +5 (-12 to +20) |
| C6 | — | not run | | | | | |

Today's source only. Conditions are judged on LOSAW only (P pass, F fail, - not checked because an
earlier condition failed). The 30%+ fallback applies when a model has fewer than 15 nights at 50%+.
"Train vs test skill" is the mean in-sample Brier skill over the training folds against the
out-of-sample skill, both on all nights.

| Candidate | Design | Bin 15-50%: nights, said, happened | Bin 50%+ (or 30%+): nights, said, happened | Gap minus `emos-v1` gap (both bins) | Minimum MAE (C) | Conditions 1-6 (pass/fail) | Export, file size, ms per area | Train vs test skill | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| `emos-v1` | LOSO | 180, 26%, 29% | 50%+: 26, 68%, 62% | +0.000 / +0.000 | 1.27 | — | — | +0.24 / +0.22 | — |
| `emos-v1` | LOWO | 205, 26%, 29% | 50%+: 30, 68%, 60% | +0.000 / +0.000 | 1.26 | — | — | +0.24 / +0.23 | — |
| `emos-v1` | LOSAW | 203, 26%, 27% | 50%+: 28, 69%, 64% | +0.000 / +0.000 | 1.30 | — | — | +0.24 / +0.22 | reference |
| 5 C rule | LOSO | 0 nights | 50%+: 117, 100%, 42% | n/a / +0.521 | n/a | — | — | -0.11 / -0.10 | — |
| 5 C rule | LOWO | 0 nights | 50%+: 117, 100%, 42% | n/a / +0.503 | n/a | — | — | -0.11 / -0.10 | — |
| 5 C rule | LOSAW | 0 nights | 50%+: 117, 100%, 42% | n/a / +0.535 | n/a | — | — | -0.11 / -0.09 | reference |
| C0 | LOSO | 289, 24%, 21% | 50%+: 16, 60%, 88% | +0.006 / +0.211 | n/a | — | — | +0.17 / +0.16 | — |
| C0 | LOWO | 339, 25%, 20% | 50%+: 15, 59%, 93% | +0.016 / +0.266 | n/a | — | — | +0.18 / +0.15 | — |
| C0 | LOSAW | 350, 24%, 20% | 30%+ (fallback): 90, 41%, 48% | +0.040 / +0.063 | n/a | — | — | +0.18 / +0.15 | reference |
| Climatology | LOSO | 0 nights | 30%+ (fallback): 0 nights | n/a / n/a | n/a | — | — | +0.00 / +0.00 | — |
| Climatology | LOWO | 0 nights | 30%+ (fallback): 0 nights | n/a / n/a | n/a | — | — | +0.00 / +0.00 | — |
| Climatology | LOSAW | 0 nights | 30%+ (fallback): 0 nights | n/a / n/a | n/a | — | — | +0.00 / +0.00 | reference |
| C1 | LOSO | 161, 27%, 28% | 50%+: 62, 70%, 65% | -0.020 / -0.008 | 1.05 | — | — | +0.40 / +0.39 | — |
| C1 | LOWO | 159, 27%, 26% | 50%+: 63, 72%, 68% | -0.013 / -0.043 | 1.05 | — | — | +0.40 / +0.40 | — |
| C1 | LOSAW | 155, 27%, 26% | 50%+: 64, 71%, 67% | +0.013 / -0.012 | 1.06 | 1:P 2:P 3:P 4:P 5:P 6:P | stdlib, 3766 B, 0.004 ms | +0.40 / +0.38 | **passes; chosen** |
| C2 | LOSO | 112, 24%, 34% | 50%+: 16, 64%, 75% | +0.066 / +0.046 | 1.50 | — | — | +0.24 / +0.21 | — |
| C2 | LOWO | 112, 25%, 41% | 50%+: 16, 65%, 75% | +0.133 / +0.027 | 1.47 | — | — | +0.24 / +0.24 | — |
| C2 | LOSAW | 114, 24%, 32% | 50%+: 15, 65%, 73% | +0.077 / +0.039 | 1.52 | 1:F 2:F 3:F 4:F 5:F 6:- | not checked | +0.24 / +0.22 | fails |
| C3 | LOSO | 202, 26%, 34% | 50%+: 20, 62%, 80% | +0.056 / +0.119 | n/a | — | — | +0.39 / +0.36 | — |
| C3 | LOWO | 199, 26%, 36% | 50%+: 21, 62%, 76% | +0.070 / +0.060 | n/a | — | — | +0.38 / +0.36 | — |
| C3 | LOSAW | 198, 25%, 34% | 50%+: 19, 61%, 79% | +0.083 / +0.133 | n/a | 1:P 2:P 3:P 4:F 5:P 6:- | not checked | +0.38 / +0.34 | fails |
| C4-platt | LOSO | 222, 24%, 27% | 30%+ (fallback): 58, 42%, 52% | +0.002 / +0.080 | 1.27 | — | — | +0.24 / +0.22 | — |
| C4-platt | LOWO | 210, 22%, 32% | 30%+ (fallback): 32, 41%, 53% | +0.064 / +0.103 | 1.26 | — | — | +0.22 / +0.22 | — |
| C4-platt | LOSAW | 213, 22%, 30% | 30%+ (fallback): 25, 40%, 60% | +0.076 / +0.191 | 1.30 | 1:F 2:F 3:F 4:F 5:F 6:- | not checked | +0.21 / +0.20 | fails |
| C4-isotonic | LOSO | 168, 30%, 35% | 30%+ (fallback): 85, 43%, 44% | +0.019 / -0.008 | 1.27 | — | — | +0.25 / +0.22 | — |
| C4-isotonic | LOWO | 109, 30%, 42% | 30%+ (fallback): 64, 45%, 44% | +0.087 / -0.007 | 1.26 | — | — | +0.23 / +0.21 | — |
| C4-isotonic | LOSAW | 135, 25%, 36% | 30%+ (fallback): 39, 47%, 49% | +0.098 / +0.008 | 1.30 | 1:F 2:F 3:F 4:F 5:F 6:- | not checked | +0.23 / +0.21 | fails |
| C5 | LOSO | 150, 28%, 31% | 50%+: 48, 65%, 67% | +0.008 / -0.041 | n/a | — | — | +0.53 / +0.36 | — |
| C5 | LOWO | 161, 26%, 31% | 50%+: 53, 72%, 70% | +0.016 / -0.056 | n/a | — | — | +0.55 / +0.32 | — |
| C5 | LOSAW | 151, 26%, 33% | 50%+: 42, 66%, 64% | +0.066 / -0.032 | n/a | 1:P 2:F 3:P 4:F 5:F 6:- | not checked | +0.55 / +0.27 | fails |
| C5-platt | LOSO | 174, 27%, 25% | 50%+: 60, 66%, 67% | -0.004 / -0.053 | n/a | — | — | +0.53 / +0.36 | — |
| C5-platt | LOWO | 228, 27%, 25% | 50%+: 60, 71%, 67% | -0.016 / -0.038 | n/a | — | — | +0.54 / +0.33 | — |
| C5-platt | LOSAW | 240, 25%, 25% | 50%+: 48, 60%, 54% | -0.001 / +0.016 | n/a | 1:F 2:F 3:P 4:P 5:P 6:- | not checked | +0.53 / +0.28 | fails |
| C6 | — | not run | | | | | | | not run |

Bootstrap intervals for the gain on the deciding test (LOSAW, today's source). Equal-alert
differences are taken against the better of `emos-v1` and the rule.

| Candidate | LOSAW source gain | Station-winter blocks: 1% bound; 5th-95th | Date blocks: 1% bound; 5th-95th | Equal-alert difference, 5th-95th (station-winter; date) |
|---|---|---|---|---|
| C1 | +0.113 | +0.008; +0.038 to +0.180 | +0.047; +0.067 to +0.164 | -1 to +28; +2 to +24 |
| C2 | -0.026 | -0.060; -0.052 to +0.010 | -0.062; -0.052 to +0.010 | -12 to -1; -12 to -2 |
| C3 | +0.070 | +0.006; +0.024 to +0.111 | +0.007; +0.025 to +0.122 | -2 to +23; +1 to +22 |
| C4-platt | -0.041 | -0.082; -0.070 to -0.008 | -0.088; -0.075 to +0.002 | -14 to +1; -13 to +0 |
| C4-isotonic | -0.034 | -0.073; -0.062 to -0.000 | -0.074; -0.063 to +0.003 | -10 to +5; -9 to +4 |
| C5 | +0.051 | -0.042; -0.017 to +0.115 | -0.028; -0.006 to +0.113 | -6 to +26; -3 to +20 |
| C5-platt | +0.029 | -0.084; -0.049 to +0.093 | -0.045; -0.021 to +0.081 | -12 to +20; -10 to +16 |

Blocks on the source subset: 60 station-winters, 221 dates.

### December 2026 check: result

Scored once, after the decision, for C1 and `emos-v1` only, on the same 320 evenings and official
minima as `model/retro/2026-12.json`. `emos-v1`'s recomputed calls equal the stored ones. C1 is the
exported model, fitted on the four training winters only.

| Final check, chosen model only | Evenings | Cold mornings | Caught | Alerts | False alarms | `emos-v1` caught | 5 C rule caught |
|---|---|---|---|---|---|---|---|
| December 2026 (C1) | 320 | 3 | 1 | 6 | 5 | 1 (alerts 5) | 0 (alerts 2) |

- Both caught 1 of 3: Amritsar, morning of 15 Dec (official 2.0 °C). C1 said 22% and `emos-v1` 17%.
- Ludhiana, morning of 17 Dec (3.6 °C): C1 4%, `emos-v1` 9%. Churu, morning of 14 Dec (4.0 °C): C1
  0.2%, `emos-v1` 1%. Both stayed green.
- C1 gave one more false alarm, and its Brier score was worse (0.0098 against 0.0088).
- Three cold mornings cannot tell the two models apart. This check was not used for anything.

### After the decision (not part of the rule)

- **Without the previous morning's reading, C1 is no better than `emos-v1`.** `diagnose_c1.py`
  scored every LOSAW test night on today's source as if the reading were missing (zero plus flag).
  C1's skill fell to +0.247 against `emos-v1`'s +0.240, and it caught 54 against 51 at 117 alerts.
  At 15% it made fewer alerts (160 against 231) and caught fewer cold nights (62 against 72). The
  gain comes from the station's own official minimum that morning. The live app's 0.25° areas only
  have that reading where one of the 20 SYNOP stations lies.
- **What C1 learned** (fitted on all nights, °C per standard deviation of each input):
  - the previous morning's minimum: +0.82;
  - the previous night's forecast error: -0.78, so a forecast that ran warm last night lowers
    tonight's predicted minimum;
  - the 20:00 temperature: +0.23;
  - the dew-point depression hardly changes the spread (+0.02 on log spread).

### Deviations from the protocol

All of these were fixed in code before the one full run at 19:44 IST, unless the item says
otherwise. The decision rule, margins, splits and alert count were not changed.

1. **Previous-morning minimum.** The protocol says "the official minimum observed on the morning of
   D", and also points to `obs_tmin_same`, which is Meteostat's calendar-day minimum. A calendar-day
   value can include hours after 16:30 IST, so only the official 03 UTC SYNOP minimum of morning D
   (`data/raw/synop_tn.csv`) was used. The 86 station-nights without one count as missing.
2. **One missing flag** covers both previous-morning inputs. If either the reading or the previous
   night's forecast is missing, then `prev_obs` = `prev_err` = 0 and `prev_missing` = 1. That covers
   the first night of each winter (80), 20 Jan 2024 after the archive gap (20) and the missing SYNOP
   minima (86): 186 station-nights, 92 of them on today's source.
3. **C1 inputs.** The 20:00 temperature enters the mean, and the dew-point depression (`t20` -
   `dew20`) enters the spread only. Since `dew20` is already in the mean, `t20` there is equivalent
   to the depression. `prev_err` is the forecast minus the observed value (positive means the
   forecast ran warm), the sign of `biasRawC`.
4. **C2** uses `emos-v1`'s inputs ("same inputs and export"). The weight is 1{z <= 8 °C}, in closed
   form (checked against numerical integration and finite-difference gradients).
5. **C3.** The threshold enters as (q - 4 °C), linearly. The L2 penalty applies to the input slopes,
   not to the intercept or the threshold term.
6. **Platt and isotonic.** The out-of-fold training predictions come from the same design applied
   inside each training fold: LOSO inside LOSO, LOWO inside LOWO, LOSAW strips inside LOSAW. Platt
   is plain maximum likelihood, without target smoothing. Isotonic is pool-adjacent-violators, then
   the closest adjacent levels are merged until at most 12 steps remain.
7. **C5.** LightGBM 4.7.0, with depth 2 set as `max_depth=2, num_leaves=4`, "40 nights per leaf" as
   `min_child_samples=40`, and a 0.7 row subsample on every tree. The inputs are C1's plus `dpd20`
   (coordinates were already in). The chance is non-increasing in `tmin_fc`, `dew20` and
   `wind_night`; one thread, deterministic, seed 20261218. lightgbm and scikit-learn were installed
   in the training virtualenv only; scikit-learn ended up unused.
8. **Condition 4** was judged on LOSAW, today's source (the decision design). The fallback replaces
   only the top bin (30%+ instead of 50%+); the 15-50% bin stays. The fallback applied to
   C4-Platt and C4-isotonic, which failed other conditions as well.
9. **LOSAW test rows** had their stored features rounded to 6 decimals before prediction for every
   model, as `season_strips` does for `emos-v1`. `season_strips` itself writes deployed files, so its
   loop was repeated without any file output.
10. **Condition 6** was checked only for C1, the only candidate passing 1-5. No other candidate was
    exported.
11. **C6 was not run.** Its gate was met: C1 beat `emos-v1` on LOWO (+0.161 all nights, +0.105
    today's source). There were three reasons not to run it:
    - It needs GEFS 2 m temperature for 4 winters, about 90 days each, from 21 members: on the order
      of 20,000 byte-range GRIB2 requests, plus a GRIB2 decoder. That does not fit the time box.
    - As written, it would use the 12 UTC run on D, which starts at 17:30 IST, after this protocol's
      own 16:30 IST cut-off. A conforming version needs the 00 or 06 UTC run. The leakage test
      includes this case and rejects it.
    - With no live GEFS feed, even a gain would be research only.
12. **The December check** used the same 320 evenings and SYNOP minima as the stored retro file. The
    evening of 17 Dec, whose 08:30 report on 18 Dec is now out, was not added, so this is the
    registered check. It ran after the decision.
13. **AUC.** Climatology has none (it is a per-fold constant). The 5 °C rule's AUC is for its 0/1
    alert.
14. **Run count: one full run.** Before it, the candidate code was checked only in-sample on all
    nights: the fits run, the twCRPS closed form, gradients, and the C1 model equal to `fit_emos.Emos`
    when given `emos-v1`'s inputs. The metrics code was checked on `emos-v1` alone. No held-out
    score of any candidate was looked at before the run. Afterwards, one dictionary in
    `run_benchmark.py`'s diagnostics was reformatted for the linter, with the same output.
    `finalize_decision.py`, `export/build_export.py`, `retro_december.py` and `diagnose_c1.py` ran
    after the run, and only the first two feed the decision (condition 6).

Not run by design (listed in `results.json` with the reasons above): Bayesian model averaging, a
neural distributional network, quantile regression forests, analog methods, station partial pooling.

### What was learned

- The previous morning's official minimum and that morning's forecast error carry information the
  forecast misses, and they helped on the nights the forecast ran warm. On today's source there were
  43 cold nights where the raw forecast was at least 3 °C too warm. At 15%, C1 flagged 19 of them,
  `emos-v1` 12 and the 5 °C rule 2. Most of those nights are still missed.
- Changing the loss (C2) or recalibrating `emos-v1` (C4) did not help on any design. The
  two-parameter logistic C0 came within 0.05 of `emos-v1`.
- C3 and C5 used the same new inputs and scored higher Brier skill than `emos-v1`, but C3 failed on
  calibration and C5 on stability. With 119 cold nights, the simplest model that uses the new inputs
  won.
- The margin is thinner than the point gain suggests. The station-winter bound is +0.008, the gain
  depends on a same-station morning reading, and December 2026 (3 cold mornings) shows no difference.

### Independent audit after the result (not part of the rule)

Written Fri 18 Dec 2026, 20:06 IST. A second reviewer, who did not run the benchmark, tried to break
the result using its own scripts on the saved predictions and features. None of the analyses in this
section were in the protocol, so they cannot change the decision above. They are here because they
change what the result means.

**What held**

- **No leak in the new input.** On all 6,594 nights that have it, the "previous morning" reading
  equals the previous calendar day's target, never the same night's. Ten nights were traced back to
  the raw station reports and forecast files.
- **Folds are clean.** C1 and `emos-v1` were refitted on the 60 deciding folds with independent
  masks and matched the saved predictions to 5e-9.
- **Like for like.** All three methods are scored on the same 4,420 nights, with no ties at the alert
  cut-off.
- **The numbers reproduce.** Brier skill +0.240 and +0.353; 51, 65 and 49 caught at 117 alerts.
- **The bound is thin but stable.** Over 11 seeds the station-winter 1% lower bound stayed between
  +0.0075 and +0.011, and was +0.0084 at 200,000 resamples. The chance of no gain is about 0.55%.
  With the 20 stations as blocks, which the protocol did not ask for, the bound is -0.012.

**What the gain is made of**

The gain is persistence inside cold spells. Of the 119 cold nights in the deciding test, 56 followed
a cold morning, 61 were the first cold morning of a spell and 2 had no reading.

| At 117 alerts | Caught | After a cold morning | First cold morning of a spell |
|---|---|---|---|
| C1 | 65 | 47 | 18 |
| `emos-v1` | 51 | 23 | 28 |
| 5 °C rule | 49 | 30 | 19 |

- All 24 nights that only C1 caught came after a cold morning. All 10 nights that only `emos-v1`
  caught were first cold mornings.
- A rule with no forecast at all, "alert if this morning's station minimum was 4.0 °C or below",
  catches 56 at 119 alerts.
- `emos-v1` plus only the previous-morning reading scores +0.352 and catches 66. The forecast error
  and the 20:00 temperature add nothing.
- Two stations, Hisar (+8) and Churu (+6), supply the whole net gain of 14 nights. Without them the
  skill gain is +0.030.
- Winter 2023-24 is unchanged: 1 of 20 caught by both.

**What this means**

C1 is better at saying "it will be cold again tonight" and worse at the first cold night of a spell,
which is the night a farmer does not already expect. It must not be described as warning earlier, as
helping areas without a station, or as robust across stations.

**If it were made live, the known risks are**

- Where there is no station reading it alerts less than `emos-v1` at the same line (160 alerts and 62
  caught against 231 and 72), so `emos-v1` would have to stay in use for those areas.
- It depends on the morning station fetch and on yesterday's stored forecast, and the exported
  function returns no usable chance when a reading is NaN rather than absent.
- On December 2026 it gave lower chances than `emos-v1` on both missed first cold mornings.

**Status.** `emos-v1` remains the live model.

