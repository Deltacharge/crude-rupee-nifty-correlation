# AI use and verification

OpenAI Codex helped implement the Python data pipeline, statistical analysis, React dashboard and automated tests. It also proposed event annotations and drafted the committee brief and presentation. The four archived market data files supply the observations. The analysis runs locally without an AI service.

## Could the currency move have given advance warning?

Codex proposed a way to challenge the hedge recommendation. Compare Nifty 500 returns during the largest weekly USD/INR increases with returns in the immediately following week.

The [timing tests](../tests/test_robustness.py) reconstruct weekly returns from the daily levels. They check that the code selects the next calendar week before filtering for large currency moves. Filtering first would compare one shock with the next shock.

Across the 56 largest weekly USD/INR increases, Nifty 500 averaged **−1.04% that week** and **+0.20% the next week**. The index fell in 28 of the 56 following weeks. The brief recommends a risk review. A threshold selected from the full history cannot establish a profitable trading rule.

## Did the dashboard show the intended observations?

The lag chart and daily heatmap initially disagreed on USD/INR versus Nifty 50. At lag zero the chart used a same-date FX observation taken after the Indian close (−0.325). The heatmap used the most recent observation from an earlier date (−0.086).

The corrected chart uses the aligned observations throughout. The [dashboard checks](../web/scripts/check-data.mjs) require lag zero to match the daily heatmap for both indices in all four periods. Separate [source checks](../tests/test_dataset.py) trace all 2,491 compiled rows to the archived inputs.

## Which event suggestions were retained?

The event search asked Codex to find primary records and distinguish announcement dates from effective dates. The [OPEC release](https://www.opec.org/pr-detail/310-12-apr-2020.html) confirms that the production cut announced on 12 April 2020 took effect on 1 May. The [timeline](../data/verified_events.csv) marks the announcement.

A suggested futures contract rollover explanation for the April 2020 Brent spot moves lacked supporting evidence and was excluded. The five published markers provide context only.

## Check the timing comparison in a spreadsheet

Open [returns_primary_weekly.csv](../data/analysis/returns_primary_weekly.csv) without sorting it. Row 2 has no prior endpoint. Column C contains USD/INR returns and column F contains Nifty 500 returns.

**Same week**   `=CORREL(C3:C559,F3:F559)` gives −0.327 across 557 pairs.

**FX one week earlier**   `=CORREL(C3:C558,F4:F559)` gives −0.030 across 556 pairs.
