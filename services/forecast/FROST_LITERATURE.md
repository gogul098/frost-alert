# Frost prediction elsewhere: what was predicted, with what data, and how well

Written 18 Dec 2026, 21:03 to 21:25 IST. A literature and data search only: nothing here was built,
trained or changed. It builds on `RESEARCH.md` ("Related work"), which already covers Talsma et al.
2023 (New Mexico), Barooni et al. 2024 (Fars, Iran) and the FAO handbook's forecasting overview;
those are not repeated. It sits beside `GROUND_CHECK.md`, which found no usable frost record for
our own stations.

## Summary

- **Most "frost prediction" papers do what we do.** They predict an air temperature at a weather
  station and call it frost when it crosses a line, usually 0 °C. Only a few use a real
  ground-level label: observed frost (South Korea), a grass-level thermometer (Hisar in India,
  Pietermaritzburg in South Africa) or leaf temperature (a 2026 Korean preprint).
- **The honest accuracy figures are modest and look like ours.** Next-morning minimum temperature
  is predicted to about 1.2–1.9 °C. With a real observed-frost label and an evening forecast, the
  Korean system caught 84 % of frost mornings, and 63 % of its alerts were false alarms.
- **Many headline numbers shrink under a fair test.** Balanced test sets, synthetic oversampling,
  "accuracy" where no-frost is nearly always right, and one-hour-ahead forecasts of a slowly
  changing series all inflate results. Details are in the table.
- **Open data with a grass-level or frost label exists, but not for India.** Germany's weather
  service publishes daily 5 cm minimum temperature and observed hoar-frost days for over a
  thousand stations, with no account. The Netherlands publishes a 10 cm minimum, and the US
  Climate Reference Network publishes surface temperature and a wetness sensor every 5 minutes.
  These can measure how much colder the ground runs than the screen. They cannot train or score
  a North India model.
- **Before the code freeze: nothing to build.** Cite this note and state the limit. The useful
  work (a pre-declared gap study on the open data, and a data request to Hisar and Ludhiana) is
  for afterwards.

## Papers

"Opened" says what was actually read. Abstract-only rows give no numbers beyond the abstract.

| # | Paper and link opened | Place and setting | How frost was defined or labelled | Inputs and lead time | Method | Data size, reported accuracy, and how it was tested | Data public? |
|---|---|---|---|---|---|---|---|
| 1 | Noh, Doh, Kim, Kim, Shin, Lee (2021), *Atmosphere* 12(7), 846. https://www.mdpi.com/2073-4433/12/7/846 (full text) | South Korea, spring orchards; temperate monsoon | **Observed frost**: a night is 1 if frost was recorded at a staffed station between 17:00 and 06:00. Orchard frost read from camera images. The paper notes frost was sometimes observed with the daily air minimum above 0 °C | Hourly forecast values from the 17:00 forecast (temperature, hours below zero, rain, wind, humidity); that night | Random forest and SVM (also logistic regression, trees) | About 19 stations, March–April 2000–2019; held-out March–April 2020: 139 frost and 959 other mornings. **Held-out season: caught 84 % (117 of 139), false-alarm ratio 0.63, CSI 0.56.** On a 50:50 balanced random split the same model scored 0.95 accuracy. Orchard cameras: caught 35 of 37, false-alarm ratio 0.48, accuracy 0.59 | No ("Not applicable") |
| 2 | Kim, Shim, Jung, Choi (2017), *Korean J. Agric. Forest Meteorol.* 19(3), 86–92. https://agris.fao.org/search/en/records/6473b0a313d110e4e7a9889c (abstract only) | South Korea | Frost and frost-free days; the abstract does not say how they were labelled | Forecast minimum temperature, wind, humidity, dew point | Neural network, random forest, SVM | "Greater than 70 % accuracy". No event counts or test design in the abstract | Not stated |
| 3 | Kim, Yi, Seo (2026 preprint), arXiv:2611.20114. https://arxiv.org/abs/2611.20114 (abstract page) | South Korea, 19 stations | Freezing judged against **observed leaf temperature**; exact labelling not on the abstract page | Station series, with and without leaf sensors; 12 hourly leads | Transformer with an energy-balance module; LightGBM baseline | Five frost seasons. Held-out season 2025-26: CSI 0.516 against 0.478 for LightGBM. Held-out stations: 0.468 against 0.437. Tested on an unseen season and unseen stations | No link given |
| 4 | Diedrichs, Bromberg, Dujovne, Brun-Laguna, Watteyne (2018), *IEEE Internet of Things J.* 5(6), 4589–4597, doi:10.1109/JIOT.2018.2867333. Abstract via https://api.semanticscholar.org/graph/v1/paper/DOI:10.1109/JIOT.2018.2867333?fields=abstract (abstract only; the open copy on HAL refused automated access) | Mendoza, Argentina; vineyards and orchards; arid | "Frost events" from station temperature; threshold not in the abstract | Past temperature and humidity at the station and its neighbours; lead time not in the abstract | Random forest, logistic regression, regressions; synthetic oversampling (SMOTE) | Five stations. Neighbour stations and SMOTE lowered regression error at all five sites and helped random forest at four; logistic regression inconclusive. No recall or precision in the abstract | Not stated |
| 5 | Pérez Tárraga, Castillo-Cara, Arias-Antúnez, Dujovne (2025), *Earth Science Informatics*, doi:10.1007/s12145-025-01710-6. Abstract via https://api.crossref.org/works/10.1007/s12145-025-01710-6 (abstract only) | Not stated in the abstract | Frost event in the next 24 h; threshold not in the abstract | Station data; 24 h | KNN, Extra Trees and others, with SMOTE | Extra Trees AUC 0.9909; SMOTE raised recall from 55 % to 82 %. **Flag:** the abstract gives no event count and no test design, and SMOTE on a time series can leak near-copies into the test set. Treat as unverified | Not stated |
| 6 | Lira, Martí, Sanchez-Pi (2022), *Sensors* 22(4), 1486. https://pmc.ncbi.nlm.nih.gov/articles/PMC8879445/ (full text) | Experimental orchard, central Chile | **Air temperature below 0 °C** | In-field sensors at four heights plus 10 public stations; 6, 12, 24, 48 h | Graph neural network with attention | 4 Sep 2020 to 5 Apr 2021 only. Precision 0.89 / 0.88 / 0.85 and recall 0.90 / 0.88 / 0.85 at 6 / 12 / 24 h, chronological split. **Flag:** seven months at one site, with SMOTE; too short to generalise | No statement |
| 7 | Fuentes, Campos, García-Loyola (2018), *Chilean J. Agric. Res.* 78(3), 327–338, doi:10.4067/S0718-58392018000300327. https://oes.chileanjar.cl/files/V78i3Y2018id4589.pdf (full text) | Maule and Biobío valleys, Chile; Mediterranean | Frost counted from the station's **minimum air temperature** (the paper's stated definition is 0 °C or below) | Station temperature, humidity, radiation, wind, rain, dew point; next day | Feed-forward neural network | 10 stations, 2010–2017; trained on 2010–2015, tested on 2016 to mid-2017, about 44 frosts per station. **Recall 0.86, precision 0.82, F1 0.84**; 38 caught, 6 missed, 8 false per station on average. **Flag:** the headline "98 % accuracy" is mostly no-frost days. Later-period test, same stations | Source network named (agromet.cl); not opened |
| 8 | Guillén-Navarro, Martínez-España, Bueno-Crespo, Morales-García, Ayuso, Cecilia (2020), *Sensors* 20(24), 7129. https://www.mdpi.com/1424-8220/20/24/7129 (full text) | Cieza, Murcia, Spain; stone fruit; semi-arid | No frost label. Sprinklers start when the predicted minimum for the next hour is 1.5 °C or lower | One station's hourly series; **1 hour ahead** | LSTM | RMSE 0.64 °C, R² 0.97, first 90 % train and last 10 % test. **Flag:** one hour ahead, the last reading already tells most of the story | Source portal named (siam.imida.es); not opened |
| 9 | Zhou, Lipman, Abolhasan, Shariati (2022 preprint, revised 2023), arXiv:2204.08465. https://arxiv.org/pdf/2204.08465 (full text) | New South Wales and ACT, Australia | Predicted minimum **below 0 °C** at a station | Neighbouring stations, elevation, vegetation index; next hour, for a site with no sensor of its own | Ensemble of neural networks with spatial interpolation | 75 Bureau of Meteorology stations; tested on held-out stations and a later year. **Flag, stated by the authors:** the headline 92.55 % detection rate comes with a false discovery rate above 90 % | Bureau data cited; not opened |
| 10 | Eccel, Ghielmi, Granitto, Barbiero, Grazzini, Cesari (2007), *Nonlinear Processes in Geophysics* 14, 211–222. https://npg.copernicus.org/articles/14/211/2007/npg-14-211-2007.pdf (full text) | Apple-growing valley, Trentino, Italian Alps | No frost label: 2 m air temperature at 06:00 UTC, used for the local frost forecast | Numerical forecasts (ECMWF, a limited-area model) at nearby grid points; next morning | Bias correction, linear regression, neural network, random forest | Five years (2001–2005). Mean absolute error: raw model output 6.94 °C (the model's terrain is not the valley floor), plain bias correction 2.47 °C, random forest at one grid point 1.87 °C, best set-up (random forest on nine grid points) about **1.2 °C**. "The advantage of using non-linear algorithms was small if not negligible." How test nights were held out was not confirmed by us. **Closest to our setup, and in line with our 1.3–1.4 °C** | Not stated |
| 11 | Smith, Hoogenboom, McClendon (2009), *Computers and Electronics in Agriculture* 68(1), 52–61. https://agris.fao.org/search/en/records/65df49616eef00c2cea257b4 (abstract record) | Georgia, USA; state farm-weather network | No frost label: air temperature | Recent station readings; 1–12 h | Neural networks | Mean absolute error 0.52 °C at 1 h rising to 1.87 °C at 12 h | Not stated |
| 12 | Savage (online 2015), *Int. J. Biometeorology* 60, 183–194. https://pmc.ncbi.nlm.nih.gov/articles/PMC4735264/ (full text) | Pietermaritzburg, South Africa, plus sites in the USA and central Africa; subtropical | **Grass temperature** (thermocouple 25–50 mm above soil, touching the grass) and infrared grass-surface temperature | The night's own sub-hourly readings; 2 or 4 h before sunrise | Exponential and square-root cooling curves | Air minimum: RMSE under 1 °C at 2 h. **Grass minimum: 1.35 °C at 2 h, 1.86 °C at 4 h.** One season (2011) reported | No formal statement |
| 13 | Wu, Li, Yuan, Zhang, Zhou, Chen, Wei (2022), *Phyton* 91(10), doi:10.32604/phyton.2022.022607. https://techscience.com/phyton/v91n10/48001/html (full text) | Tea gardens, Beijing and Hangzhou, China | Tea frost-damage levels from a Chinese industry standard (QX/T 410-2017): as the paper describes it, the line is **4 °C**, graded by lowest temperature and duration | A small on-site station plus the nearest station's 24 h forecast | Fourier fit, slope extrapolation, KNN | Two winters at one site; field test on three events at another. "98.46 %" for duration. **Flag:** tuned and scored on the same site; the field test is three events | No statement |
| 14 | Satyawan, Ram Niwas, Khichar (2008), *Annals of Arid Zone* 47(2), 117–120. https://epubs.icar.org.in/index.php/AAZ/article/download/64849/27197/163178 (full text) | **Hisar, Haryana** (agricultural university observatory); mustard belt | **Grass minimum temperature below 0 °C** | Previous day's minimum and vapour pressure; next day | Regression | Winters 1982-83 to 2001-02. **Frost days per winter: mean 26.9** (December 8.5, January 12.7, February 5.7), from 6 to 67. Previous-day minimum or morning vapour pressure each explained up to 76 % of next-day grass minimum. No held-out test | Not public (observatory record) |
| 15 | Singh, Dube, Srivastava, Ashrit, George, Prasad (2026), *Environmental Science: Advances*, doi:10.1039/D6VA00077K. https://api.semanticscholar.org/graph/v1/paper/DOI:10.1039/D6VA00077K?fields=abstract (first line of abstract only; publisher page refused access) | India; heat-wave and cold-wave warnings | No frost label: station maximum and minimum temperature | A national numerical forecast, corrected | Machine-learning bias correction | A search summary says 179 IMD stations, 2019–2024; **not confirmed by us**. Listed so it can be read later | Not checked |

Three sources that define frost but do not predict it:

- **Bureau of Meteorology, "About frost".** https://www.bom.gov.au/climate/map/frost/what-is-frost.shtml
  The screen is about 1.2 m up. "An observed temperature of 2.2°C at screen level indicates that
  the temperature at the surface is approaching 0°C."
- **Crimp, Zheng, Khimashia, Gobbett, Chapman, Howden, Nicholls (2016), *Crop & Pasture Science*
  67(8), 801–811.** https://connectsci.au/cp/article/67/8/801/28311/Recent-changes-in-southern-Australian-frost
  Uses a screen temperature of 2 °C or below "as an indicator of frost at ground level".
- **Frederiks, Christopher, Sutherland, Borrell (2015), *J. Experimental Botany* 66(12),
  3487–3498.** https://era.dpi.qld.gov.au/id/eprint/4854/1/Post-head-emergence%20frost%20in%20wheat%20and%20barley.pdf
  In a radiation frost the screen reads higher than the air at the crop canopy, which reads higher
  than the plant. The plant is typically about 1 to 3 °C colder than the canopy air, and screen
  temperature "can be poorly correlated with plant temperatures".

## The FAO handbook's evening method

Snyder and de Melo-Abreu (2005), *Frost protection: fundamentals, practice and economics*, vol. 1,
chapter 5, "Frost forecasting and monitoring". https://www.fao.org/4/y7223e/y7223e0b.htm
(`RESEARCH.md` cites a different chapter, which has no formula. This one does.)

- **The formula.** Predicted minimum = b1 × (air temperature two hours after sunset) + b2 ×
  (dew point at the same time) + a constant. It follows Allen (1957). The coefficients are fitted
  for each site from up to 50 past nights.
- **Its conditions.** Fit and use it only on clear, calm radiation nights: wind 2 m/s or less, no
  cloud, no fog. The chapter warns it can fail on nights with cold-air drainage or a passing front.
- **Its accuracy.** The worked example has an RMSE of 0.65 °C. That is the fitting sample at one
  site, not a test on new nights.
- **Other methods named.** Young (1920), long used by the US weather service after local
  calibration; energy-balance models (Sutherland 1980; Cellier 1982, 1993), one of which is quoted
  as within 2 °C 82 % of the time. Florida's farm-weather network runs a similar sunset-temperature
  and dew-point calculator based on the Brunt equation, and says actual minimums "can differ from
  the estimate by several degrees": https://fawn.ifas.ufl.edu/tools/minimum_temperature/about.php
- **Screen versus plant.** "Exposed leaves, buds, flowers, etc. will typically be colder than air
  temperature during a frost night."

## Datasets

"Reached" means the download itself answered from here on 18 Dec 2026, without an account.

| Dataset | What it holds | Size | Access | Reached? |
|---|---|---|---|---|
| **DWD (Germany) Climate Data Center, daily climate ("KL")**. https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/historical/ | Per station and day: screen minimum (`TNK`), **minimum 5 cm above the ground (`TGK`)**, mean wind, cloud, humidity, vapour pressure, sunshine, snow depth | 1,285 station archives; one sample (Großenkneten) runs 1969–2025 in 0.5 MB | Plain file listing, one zip per station, no account. Terms of use not opened | **Yes.** Two station files downloaded; the `TGK` column and its description were read |
| **DWD daily weather phenomena**. https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/weather_phenomena/historical/ | Per station and day: **`REIF` (hoar frost seen during the day)**, `TAU` (dew), `NEBEL` (fog), `GLATTEIS` (glaze) | 1,048 station archives; the sample runs 1971–2011, so check how far each station's observing continues | Same, no account | **Yes.** One station file downloaded; columns read |
| **KNMI (Netherlands) daily data**. https://cdn.knmi.nl/knmi/map/page/klimatologie/gegevens/daggegevens/etmgeg_260.zip (De Bilt) | Screen minimum (`TN`), **minimum 10 cm above the surface (`T10N`)** with its 6-hour window, wind, cloud, humidity | De Bilt: one 2.2 MB zip, daily up to yesterday; both minimums present for winters 1971 onwards | Direct link, no account. Other stations were not checked | **Yes.** File downloaded and read |
| **US Climate Reference Network (NOAA)**. Hourly: https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/ ; 5-minute: https://www.ncei.noaa.gov/pub/data/uscrn/products/subhourly01/ | Hourly: air temperature, **infrared ground-surface temperature** (with hourly minimum), humidity, solar radiation, soil temperature. 5-minute: the same plus a **wetness sensor** and wind at 1.5 m | Year folders 2000–2026; 159 station files in 2025. Includes dry-climate sites | Plain file listing, no account | **Yes.** Listings and column descriptions read; no station file downloaded |
| **UK Met Office MIDAS Open, daily temperature (CEDA)**. https://dap.ceda.ac.uk/badc/ukmo-midas-open/data/uk-daily-temperature-obs/ | Daily maximum, minimum, **grass minimum and concrete minimum** (variables as listed in the CEDA catalogue) | Releases up to `dataset-version-202607` are listed | **Account needed.** The top folder lists without one, but opening a release redirects to the CEDA login. Registration is free; none was created | Partly: folder list only |
| **Met Éireann (Ireland) historical data**. https://www.met.ie/climate/available-data/historical-data | Daily station files, reported to include a grass minimum (not confirmed) | Not confirmed | The page loads; the download host did not answer from here in three attempts | **No** |
| Networks named by papers: Korea's staffed-station frost observations (row 1), Chile's AGROMET (row 7), Murcia's SIAM (row 8), Australia's Bureau stations (row 9) | Real frost observations exist only in the Korean set | – | Not opened | No |
| **CCS HAU Hisar agromet observatory** (row 14) | Daily **grass minimum** at one of our own towns, at least 1982–2002 | 20 winters in the paper | Not published. `GROUND_CHECK.md` found no public download, and IMD's grass-minimum pages need a login | No |

No benchmark dataset shared by several frost papers was found. Each paper uses its own stations.

**Our own station reports.** The 08:30 report can carry a ground-state and grass-minimum group
(section 3, group 3). In the 28 cached test reports for Amritsar and Churu (`tests/data/`), section
3 holds only the maximum, the minimum, pressure change and cloud groups. No grass-minimum group
appears. That is a small sample, not a full check of all 20 stations.

**A sample read of the Dutch file (an illustration, not a result).** De Bilt, December–February,
1971–2026, the 5,040 days with both values:

- Screen minimum minus 10 cm minimum: median 1.1 °C, middle half 0.4 to 2.3 °C.
- On the 94 days with daily mean wind of 2 m/s or less and daily mean cloud of 2 eighths or less:
  median 2.7 °C, middle half 2.2 to 3.3 °C, nine in ten below 3.8 °C.
- Share of days with the 10 cm minimum at or below 0 °C, by screen minimum: 65 % at 0–1 °C, 41 %
  at 1–2 °C, 15 % at 2–3 °C, 3 % at 3–4 °C, none above 4 °C (about 400 days in each group).

Caveats: these are calendar-day values, not matched nights; the wind and cloud figures are daily
means; De Bilt is humid and maritime, unlike a dry North Indian winter night; and 10 cm above
grass is not a leaf. Nothing here was declared in advance, so it shows the data are usable and
no more.

## Three answers

### 1. Has anyone predicted frost accurately, and what did it take?

Yes, within limits, and the credible results share three things.

- **Sensors at or near the site, and a short lead.** One to twelve hours ahead from the station's
  own readings, the error is 0.5 to 1.9 °C (rows 8, 11, 12). This is a different job from ours:
  it tells a grower when to switch on sprinklers tonight, not whether to prepare this evening.
- **For the next morning, about 1.2 to 1.9 °C,** whether the input is a numerical forecast
  (row 10) or the station's own history (rows 7, 11). Our model's 1.3–1.4 °C is in that range,
  and row 10 found, as we did, that complex methods barely beat simple ones.
- **Frost is almost always an air-temperature line, like ours.** Rows 6 to 11 and 15 have no
  frost observation at all, and nothing in the abstracts of rows 4 and 5 suggests one. With a real observed label and an evening forecast (row 1), the
  result on an unseen season was 84 % caught with 63 % of alerts false. Our 15 % line caught
  140 of 248 cold nights with 426 alerts on unseen stations (`MODEL_CARD.md`): fewer caught, a
  similar share of false alerts, on an event about a third as common.

How many impressive numbers survive a fair test? Few. Row 1's 0.95 becomes 84 % caught with most
alerts false once the classes are not balanced. Row 9's 92.55 % comes with over 90 % false
discoveries, as its authors say. Row 7's 98 % is mostly no-frost days; its recall of 0.86 and
precision of 0.82 are the real result, at stations where frost is common. Rows 5 and 6 rely on
synthetic oversampling or seven months of data. Rows 1, 3, 7 and 9 tested on an unseen season,
a later period or unseen stations, and those are the ones to trust.

### 2. Is there an open time series with a real frost or grass-level label?

- **(a) To train or test a North India frost model: no.** Nothing open covers our region. The
  right record exists (Hisar's observatory has logged a daily grass minimum since at least 1982)
  but it is not published.
- **(b) To measure the screen-to-ground gap: yes.** The best candidate is the **DWD daily
  climate set joined to DWD daily weather phenomena**: screen minimum, 5 cm minimum, wind, cloud
  and humidity, plus observed hoar-frost days, for over a thousand stations and several decades,
  one small zip per station, no account. KNMI's 10 cm minimum and the US network's surface
  temperature and wetness sensor (which includes dry-climate sites) are good second sources.
- **What the evidence from elsewhere already says.** A screen line above 0 °C is normal practice:
  2.2 °C and 2 °C in Australia, frost observed with the air minimum above 0 °C in Korea, 4 °C in
  a Chinese tea standard. The Dutch sample points the same way and suggests 4 °C is a wide
  margin there. Hisar points the other way for our region: grass-level frost on about 27 days a
  winter in 1982–2002, against about 3 nights per station-winter at 4.0 °C or below in our four
  winters. Different decades and a farm observatory against town and airport stations make that
  comparison indicative only. It is consistent with `GROUND_CHECK.md` (frost reported nearby
  while stations stayed above 4 °C): in open fields the 4 °C line may miss frost rather than
  over-call it.

### 3. What is worth doing before the 19 Dec 2026 noon IST code freeze, and what comes after?

**Before: nothing to build.** No open dataset can score our calls against real frost by then, and
a gap estimate from Germany or the Netherlands would need careful matching to dry, clear, calm
nights before it could support or correct the 4 °C line. What can be said now, truthfully:

1. "Like most published frost forecasts, ours predicts a station air temperature, not frost
   itself."
2. "Weather services elsewhere also use a screen temperature above zero as the frost line:
   Australia's Bureau of Meteorology reads 2.2 °C at the screen as ground near 0 °C."
3. "At Hisar, the university observatory recorded grass-level frost on about 27 days a winter
   between 1982 and 2002."

Do not say the 4 °C line is validated, or that any outside dataset confirms our calls.

**After:**

1. Write the definitions first, then run a gap study on DWD (5 cm minimum and hoar-frost days
   against screen minimum on clear, calm, dry nights), with KNMI and the US network as checks.
2. Ask CCS HAU Hisar and PAU Ludhiana for their daily grass-minimum records. One station with
   20 winters would be the first real label for this region.
3. Keep collecting the morning "did frost hit your field?" answers. They are the only frost
   observations in our own area, and the Korean work shows such labels can be forecast.
4. Test the FAO evening formula (temperature and dew point two hours after sunset, fitted per
   station on clear, calm nights) as a baseline under the existing pre-registered rule.
5. Check all 20 stations' raw reports for a grass-minimum group before ruling it out.

## Could not verify

- Rows 2, 3, 4, 5, 11 and 15 were read as abstracts only. Row 15's station count comes from a
  search summary.
- Met Éireann's download, MIDAS Open's files (login), and the networks named by papers were not
  reached. The MIDAS variable list was read on the catalogue page of the full, restricted MIDAS
  set, not the open one. The DWD terms of use were not opened.
- Cadenas et al. (2020, Murcia), Ghielmi and Eccel (2006, Trentino), Zhou et al. (2022, *Array*)
  and a US highway report on bridge frost were found but could not be opened, so they are left
  out of the table.
- The Hisar paper is a scan. Its frost-day counts and R² values read cleanly; its regression
  coefficients did not, and are not quoted.

## Sources

Opened on 18 Dec 2026. Papers, the three definition sources, the FAO chapter and the Florida tool:
the links given where each is cited above. Data:

- DWD daily climate: https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/
- DWD daily weather phenomena: https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/weather_phenomena/
- KNMI daily data, De Bilt: https://cdn.knmi.nl/knmi/map/page/klimatologie/gegevens/daggegevens/etmgeg_260.zip
- US Climate Reference Network: https://www.ncei.noaa.gov/pub/data/uscrn/products/
- CEDA, MIDAS Open daily temperature: https://dap.ceda.ac.uk/badc/ukmo-midas-open/data/uk-daily-temperature-obs/
- CEDA catalogue, MIDAS daily temperature (variable list): https://catalogue.ceda.ac.uk/uuid/1bb479d3b1e38c339adb9c82c15579d8/
- Met Éireann historical data page: https://www.met.ie/climate/available-data/historical-data
