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

Empty until run. One row per candidate, design (LOSO / LOWO / LOSAW) and subset (all / source).
Reference rows: `emos-v1`, the 5 C rule, C0, climatology.

| Candidate | Design | Subset | Nights | Cold | Brier | Brier skill | Gain vs `emos-v1` | 1% bound, station-winter blocks | 1% bound, date blocks | AUC |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |

| Candidate | Design | Alerts at 15% | Caught at 15% | False alarms per town-winter | Equal-alert count | Caught: candidate / `emos-v1` / 5 C rule | Difference vs best of the two (point, bootstrap) |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

| Candidate | Design | Bin 15-50%: nights, said, happened | Bin 50%+ (or 30%+): nights, said, happened | Gap minus `emos-v1` gap (both bins) | Minimum MAE (C) | Conditions 1-6 (pass/fail) | Export, file size, ms per area | Train vs test skill | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | |

| Final check, chosen model only | Evenings | Cold mornings | Caught | Alerts | False alarms | `emos-v1` caught | 5 C rule caught |
|---|---|---|---|---|---|---|---|
| December 2026 | | | | | | | |
