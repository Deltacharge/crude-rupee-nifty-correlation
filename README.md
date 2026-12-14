# Crude, rupee and Nifty correlation dashboard

**[Open the interactive dashboard](https://deltacharge.github.io/crude-rupee-nifty-correlation/)** · [Read the one-page brief](deliverables/insight_brief.pdf) · [View the slides](deliverables/committee_presentation.pdf) · [Download the project](https://github.com/Deltacharge/crude-rupee-nifty-correlation/archive/refs/heads/main.zip)

**Should the investment committee hedge or rebalance when the rupee weakens or oil rises sharply?** Across 557 complete weeks the Nifty 500 return correlation was **−0.327 with USD/INR**, **+0.116 with dollar Brent** and **+0.082 with rupee Brent**. Moving FX one week earlier reduced its correlation to **−0.030**. Review currency and oil exposure when risk rises. The evidence offers little support for an automatic next-week hedge.

[![Dashboard overview with five price cards, the weekly heatmap, rolling correlations and lead-lag chart](docs/overview.png)](https://deltacharge.github.io/crude-rupee-nifty-correlation/)

## Open the submission

Start in [Investment View](https://deltacharge.github.io/crude-rupee-nifty-correlation/#investment). In the 56 weeks of sharpest rupee weakness, the Nifty 500 lost 1.04% on average. In the following weeks it averaged +0.20% and fell 28 times. Open [Correlation Lab](https://deltacharge.github.io/crude-rupee-nifty-correlation/#correlation) to compare frequencies and periods.

For offline review, extract the project ZIP and open `deliverables/dashboard.html` in a browser with JavaScript enabled. The charts and data work without a server or an internet connection. External source links require internet access.

| Material | Where to look |
| --- | --- |
| One-page investment memo | [Insight brief](deliverables/insight_brief.pdf) |
| Ten-minute presentation | [PowerPoint with timed speaker notes](deliverables/committee_presentation.pptx) and [PDF backup](deliverables/committee_presentation.pdf) |
| Daily levels and field definitions | [Compiled data](data/compiled/daily_levels.csv) and [dictionary](data/data_dictionary.csv) |
| Raw sources, URLs, access methods and checksums | [Manifest](data/source_manifest.csv) and [snapshots](data/raw/) |
| Cleaning, extreme observations and events | [Calendar log](data/cleaning_log.csv), [raw flags](data/flagged_observations.csv), [review](data/outlier_review.csv) and [timeline](data/verified_events.csv) |
| Statistical results | [Analysis CSVs](data/analysis/) and [summary](data/analysis/headline.json) |
| AI assistance and checks | [One-page AI note](deliverables/ai_usage_note.pdf) and [verification links](deliverables/ai_usage_note.md) |
| Rebuild code | [Python](src/), [React and TypeScript](web/src/), [tests](tests/) |

## 1. Compile and align

The snapshots were collected on **13 December 2026 IST**. The four source calendars overlap from **1 April 2016 to 4 December 2026**, giving 2,491 sessions. This is a historical snapshot. The dashboard's data refresh date refers to retrieval, while its observation dates identify the quotes used.

| Input | Public record | Last quote in snapshot | Basis |
| --- | --- | --- | --- |
| Brent | [EIA daily RBRTE](https://www.eia.gov/dnav/pet/hist/rbrteD.htm) | 8 Dec 2026 | Europe Brent spot FOB, USD/barrel. Excel workbook, Data 1 sheet. |
| USD/INR | [FRED DEXINUS](https://fred.stlouisfed.org/series/DEXINUS) | 4 Dec 2026 | Federal Reserve H.10 New York noon buying rate, INR per USD. CSV. |
| Nifty 50 and Nifty 500 | [NSE Indices historical reports](https://www.niftyindices.com/reports/historical-data) | 11 Dec 2026 | Price-index closes in points from the report service's JSON responses. The decision concerns price exposure, so dividend reinvestment is excluded. |

The original direct FRED CSV requests failed. The [EIA workbook](https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls) supplied the underlying Brent series and the FRED series page supplied the FX export. The [Brent spot check](data/brent_spot_check.csv) records matches on 11 dates for both the same-date and prior observations against the [FRED republication](https://fred.stlouisfed.org/data/DCOILBRENTEU). They share a provider, so this verifies consistency between feeds.

1. Parse the series identifier, date and close or rate. Skip missing markers. Reject invalid, nonpositive or conflicting observations. Dates with no quote anywhere fall outside the candidate calendar.
2. Intersect all four calendars. Of 303 dropped dates, 298 are inside the shared span and five fall beyond its end. The most common missing combinations inside the span were both indices (130), FX alone (89) and Brent alone (35). Different holidays and unavailable quotes can both create gaps. No missing same-date quote was filled.
3. Keep the two Indian closes on the common date. Use the latest observation strictly before that date for Brent and FX independently, including pre-April warm-up quotes. The log records 1,006 cases where the previous calendar day had no quote, including weekends. In 119 rows the global dates differ. Each series uses distinct quote dates in this snapshot.
4. Store both source dates and the same-date alternatives. The [regular NSE close](https://www.nseindia.com/static/market-data/market-timings) is represented by 15:30 IST. The index files omit special-session times. New York noon follows the Indian close and [H.10 is published the following week](https://www.federalreserve.gov/releases/h10/). Brent's exact assessment time is unconfirmed. A prior observation date does not establish availability for execution.
5. Multiply USD/barrel by INR/USD. For 4 Dec 2026, both global observations come from 3 Dec. The calculation is 99.52 × 92.87 = 9,242.4224 INR/barrel. The same-date comparison uses 96.89 × 92.97. Only the first calculation feeds the primary estimates.
6. Compute raw log changes on each complete source history. Flag absolute deviations from the median above eight times 1.4826 times the median absolute deviation. Of 27 flagged field observations from April 2016, 24 supplied values for 19 aligned rows. Three fell outside the selected quotes. All 19 rows remain in the baseline. The raw flags file includes the original change and date. The review file shows rounded changes between aligned rows, which can span several raw observations. Proposed explanations in it remain hypotheses unless verified explicitly.

## 2. Transform

The analysis uses natural log returns, ln(end / start). This makes changes comparable across units and avoids interpreting shared trends in price levels as a return relationship. INR Brent log return equals USD Brent log return plus the USD/INR log return. Positive USD/INR means rupee depreciation.

| Frequency | Endpoint | Complete returns | Nifty 500 vs USD/INR | vs USD Brent | vs INR Brent |
| --- | --- | ---: | ---: | ---: | ---: |
| Daily | Consecutive common dates | 2,490 | −0.090 | +0.009 | +0.00024 |
| Weekly | Last common session in a week ending Friday | 557 | −0.327 | +0.116 | +0.082 |
| Monthly | Last common session in a calendar month | 127 | −0.526 | +0.221 | +0.173 |
| Annual | Last common session in a calendar year | 9 | −0.861 | +0.512 | +0.370 |

Each frequency uses its own endpoint levels. The first period lacks a starting observation. An unfinished final calendar period is flagged conservatively. Partial rows remain in the return files and are excluded from correlations. The nine annual returns cover 2017–2025 and carry substantial sampling uncertainty. Both endpoints must fall within the selected range. This excludes two year-crossing weeks from the sum of the three subperiod counts.

The five YTD changes compare aligned levels to the last common session of the prior calendar year. YTD and the shock tables use **simple percentage changes**, 100 × (end / start − 1).

## 3. Analyse the decision

### How much warning is there?

The [weekly shock table](data/analysis/weekly_shocks.csv) defines sharp increases as the top tenth of each driver's weekly changes, separately. The results below are averages of simple Nifty 500 returns. The full-sample average is +0.26%.

| Driver | Approximate 90th percentile | Weeks | Same week | Following week |
| --- | ---: | ---: | ---: | ---: |
| USD/INR | +0.79% | 56 | −1.04% | +0.20% |
| INR Brent | +6.08% | 56 | +0.49% | +0.24% |
| USD Brent | +5.83% | 56 | +0.47% | +0.08% |

The next week is found before filtering shock dates. After the largest FX increases, the Nifty 500 fell in 28 of 56 following weeks. Groups can overlap. Cutoffs use the entire sample and are descriptive. There is no backtest of profits, hedge costs or execution.

For each of three drivers and two indices, compare the driver at t − k with equities at t. A positive lag puts the driver earlier. Zero uses the aligned daily observations. The separate [same-date comparison](data/analysis/same_date_reference.csv) pairs later US observations with earlier Indian closes. The strong negative FX peak at lag −1 is sensitive to calendar alignment and cannot establish a direction of causation.

- [Daily scan](data/analysis/lead_lag.csv) covers ±1–20 sessions. Benjamini–Hochberg adjustment covers 240 nonzero tests. Eight of the 120 positive lags meet q < 0.05, all for oil and all with absolute correlations below 0.065. Another 48 hits are in the reverse direction.
- [Sensitivity scan](data/analysis/lead_lag_masked.csv) masks all series' returns on the 19 flagged dates, keeping row distances intact. Zero positive lags survive a fresh adjustment. This is a sensitivity check. Removing extremes would understate the risks the committee faces.
- [Weekly scan](data/analysis/lead_lag_weekly.csv) covers ±1–4 weeks with a separate adjustment over 48 tests. Zero of 24 positive lags clear the same threshold. The one-week FX lead vs Nifty 500 gives −0.030 over 556 pairs. Serial dependence, overlapping observations and clustered volatility can distort conventional p-values. These checks cannot rule out other predictive relationships.

### Stability, anomalies and broad versus large caps

| Weekly correlation with Nifty 500 | 2016–2019 | 2020–2022 | 2023 onward |
| --- | ---: | ---: | ---: |
| USD/INR | −0.334 | −0.360 | −0.324 |
| USD Brent | −0.029 | +0.360 | −0.219 |
| INR Brent | −0.082 | +0.335 | −0.244 |
| Weeks | 195 | 156 | 204 |

- [Rolling estimates](data/analysis/rolling.csv) cover 60 and 180 daily returns for six driver/index pairs. The 60-session INR Brent–Nifty 500 correlation ranged from −0.545 on 24 Mar 2026 to +0.375 on 11 Jun 2025. The empirical 5th and 95th percentiles flag unusual windows. They provide no formal test of a break. The [ten-year benchmark](data/analysis/rolling_kpi.csv) averages 2,331 overlapping windows ending after 4 Dec 2016. The full chart contains 2,431 windows.
- [Regime groups](data/analysis/regimes.csv) use the sign of trailing 20-session USD Brent or USD/INR returns. Zero changes are excluded from those groups. High volatility means the trailing 20-session sample standard deviation of Nifty 50 returns meets or exceeds the selected sample's median. The initial 19 returns lack a full window. For Nifty 500 vs INR Brent the high/low results are +0.006 and −0.028. The current return contributes to each regime, limiting predictive interpretation.
- The Nifty 50 weekly correlations with USD/INR, USD Brent and INR Brent were −0.331, +0.119 and +0.084. The corresponding Nifty 500 figures were −0.327, +0.116 and +0.082. The [paired 95% range](data/analysis/weekly_intervals.csv) for the broad-minus-large INR Brent correlation difference is −0.024 to +0.019. Both indices contain large companies and their own weekly correlation is +0.975. The comparison cannot isolate small caps.
- [Daily slopes](data/analysis/betas.csv) come from separate one-factor ordinary least squares fits with intercepts. A one percentage point higher USD/INR log return is associated with about 0.289 percentage points less Nifty 500 log return in the fitted sample. The coefficients measure overlapping exposures and cannot be added. The reported standard errors are conventional.

### Does converting Brent improve the comparison?

For Nifty 500 the absolute INR-minus-USD correlation gap is −0.034. The nominal weekly Pearson p-values of 0.053 for INR and 0.006 for USD each refer to a zero correlation. They do not test a difference. The [paired block calculation](data/analysis/weekly_intervals.csv) resamples all relevant assets together in consecutive four-week blocks, 5,000 times with seed 42. Its exploratory 95% percentile range for the gap is −0.042 to +0.039. Absolute values near zero and the choice of block length limit interpretation. There is no convincing currency advantage.

The timing stress uses the last common session on or before each FX source date as an anchor, moves back five more common rows and uses that row's aligned FX. This is a conservative proxy for stale data. It does not reconstruct actual historical releases. On 555 matched weeks the gap changes from −0.034 to −0.006. The summary's optional magnitude check requires the sign to hold and the shift to be within half the original magnitude. The result fails that illustrative check. With delayed FX the daily Nifty 500 currency beta changes from −0.289 to −0.080, with six fewer returns.

The [weekly currency diagnostics](data/analysis/weekly_fx_diagnostics.csv) include exact adjacent Thursday or Friday endpoints, common endpoint weeks and overlapping and disjoint five-session sums. For Nifty 500 the weekly FX block interval is −0.386 to −0.262. Exact Fridays yield −0.315 and exact Thursdays −0.296. Prior-date daily FX gives −0.090, while same-date FX gives −0.324. Timing matters even where the weekly sign persists.

## 4. Use and check AI

The [AI note](deliverables/ai_usage_note.md) documents Codex’s contribution to implementation, tests, event research and committee materials. It explains how a lag-zero mismatch was corrected, why a proposed event explanation was excluded and how to reproduce the two weekly correlations in a spreadsheet. The [event register](data/verified_events.csv) links each published marker to its primary record.

## 5. Present and reproduce

Use **Overview** for the decision and aligned levels, **Correlation Lab** for four frequencies and the rolling chart, **Market Dynamics** for regime splits and event sources, **Lead-Lag Analysis** for both equity indices, **Investment View** for betas and shock comparisons, and **Data & Methodology** for provenance. The range selector offers the full period and three fixed subperiods. Frequency affects the heatmap. The rolling chart switches between both Brent denominations or either one. Rolling windows can start before the displayed range. The headline, latest levels, historical summaries and shock comparisons stay fixed.

The packaged HTML is self-contained. To rebuild from the included raw files, use a fresh Python 3.13 environment and Node.js 22 with npm. Run from the project root. Installation requires network access. After installation the frozen build reads local files.

```bash
python -m pip install -r requirements.txt
python -m src.build_dataset --retrieval-date 2026-12-13
python -m src.analyze
python -m src.build_brief
python -m src.build_presentation
python -m src.build_ai_note
python -m unittest discover -s tests -v
cd web
npm ci
npm run build
```

The build validates the eight JSON exports, checks TypeScript, builds the React app in `web/dist` and creates `deliverables/dashboard.html`. Use `npm run dev` for editing or `npm run preview` to serve the production build. To regenerate the optional PDF backup from the project root with LibreOffice, run `libreoffice --headless --convert-to pdf --outdir deliverables deliverables/committee_presentation.pptx`.

### Run or deploy the web app

The dashboard reads the eight checked-in JSON exports in `web/public/data/`. To run just the web app, use Node.js 22 from the repository root.

```bash
cd web
npm ci
npm run dev
```

For a production preview, run `npm run build` followed by `npm run preview` from `web/`. Any static host can serve the contents of `web/dist/`. Relative URLs support hosting under a project path. The deployed app requires no backend, credentials or live market requests.

The [GitHub Pages workflow](.github/workflows/dashboard.yml) tests the submitted snapshot and builds the app on pull requests and pushes to `main`. Successful builds on `main` deploy only `web/dist/`. To redeploy the same version, select **Actions → Verify and publish dashboard → Run workflow** on `main`. For a fork, enable **Settings → Pages → GitHub Actions** and update the links above.

Deployment uses the saved historical data. To change the sample, rebuild and commit the data, analysis outputs, web exports and deliverables together before pushing.

### Refreshing later

Keep the dated submission intact. In a working copy use PowerShell with `pwsh -File src/fetch_data.ps1 -RetrievalDate YYYY-MM-DD` using the real retrieval date in IST. The public services can change. If the automatic FX request fails, use the official FRED Download menu, starting 1 March 2016. If the NSE service is unavailable, combine per-year official exports with one header for each index and retain the original pieces for provenance. Use the dated filenames in the script and rerun the compilation with the new date.

Tests, the manual outlier review, Brent spot checks, interpretations in the presentation and quoted numbers in this README describe the frozen sample. Review them and the event tags against any refreshed data before distributing a new version.
