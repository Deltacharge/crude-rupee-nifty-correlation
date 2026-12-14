"""Check oil comparisons, timing and large moves on the common-session sample."""

import numpy as np
import pandas as pd

from src.analyze import ASSETS, EQUITIES, GLOBAL, OUTPUT, lead_lag, sample
from src.weekly_fx import BLOCK, RESAMPLES, SEED


def _oil_estimates(values):
    """Compute each statistic within each draw, preserving the shared observations."""
    centered = values - values.mean(axis=1, keepdims=True)
    unit = centered / np.linalg.norm(centered, axis=1, keepdims=True)
    usd, inr, large, broad = unit.transpose(2, 0, 1)
    usd_r = (usd * broad).sum(axis=1)
    inr_r = (inr * broad).sum(axis=1)
    return np.column_stack((
        usd_r, inr_r, np.abs(inr_r) - np.abs(usd_r), inr_r - (inr * large).sum(axis=1)
    ))


def _weekly_intervals(weekly):
    """Paired moving-block bootstrap, using the same settings as the FX check."""
    values = weekly[["brent_usd", "brent_inr", "nifty_50", "nifty_500"]].to_numpy()
    n = len(values)
    rng = np.random.default_rng(SEED)
    starts = rng.integers(0, n - BLOCK + 1, size=(RESAMPLES, (n + BLOCK - 1) // BLOCK))
    # Use batches to avoid holding thousands of full multivariate histories in memory.
    estimates = []
    for batch in np.array_split(starts, range(250, RESAMPLES, 250)):
        indices = (batch[:, :, None] + np.arange(BLOCK)).reshape(len(batch), -1)[:, :n]
        estimates.append(_oil_estimates(values[indices]))
    low, high = np.quantile(np.vstack(estimates), [0.025, 0.975], axis=0)
    return pd.DataFrame({
        "metric": ["usd", "inr", "gap", "indexDiff"],
        "definition": [
            "USD Brent vs Nifty 500", "INR Brent vs Nifty 500",
            "Nifty 500 absolute correlation with INR Brent minus that with USD Brent",
            "INR Brent correlation with Nifty 500 minus that with Nifty 50",
        ],
        "r": _oil_estimates(values[None, :, :])[0], "low": low, "high": high,
        "n": n, "bootstrap_resamples": RESAMPLES, "bootstrap_seed": SEED,
        "bootstrap_block_weeks": BLOCK,
    })


def _weekly_shocks(weekly):
    """Retrospective top-decile increases and mean simple equity returns in percent."""
    pct = 100 * np.expm1(weekly[list(ASSETS)])
    rows = []
    for x in GLOBAL:
        threshold = pct[x].quantile(0.90)
        shock = pct[x].ge(threshold)
        for y in EQUITIES:
            same = pct.loc[shock, y]
            # Shift before filtering, so this is the next week, not the next shock.
            following = pct[y].shift(-1).loc[shock].dropna()
            rows.append({
                "x": x, "y": y, "thresholdPct": threshold, "n": len(same),
                "samePct": same.mean(), "nextPct": following.mean(), "nextN": len(following),
                "allPct": pct[y].mean(), "allN": len(pct),
                "downN": same.lt(0).sum(), "nextDownN": following.lt(0).sum(),
            })
    return pd.DataFrame(rows)


def _lag_counts(table):
    tested = table.loc[table.q.notna()]
    positive = tested.loc[tested.lag.gt(0)]
    return {
        "positiveHits": int(positive.q.lt(0.05).sum()),
        "positiveTests": len(positive), "tests": len(tested),
    }


def run_checks(levels, returns, baseline_lags):
    """Export diagnostic tables and return the full-sample results used in the brief."""
    weekly = sample(returns["Weekly"])
    if not np.all(np.diff(weekly.index.to_period("W-FRI").asi8) == 1):
        raise ValueError("Weekly leads require consecutive calendar weeks")
    weekly_lags = lead_lag(weekly, max_lag=4)
    fx_next = weekly_lags.query("x == 'usd_inr' and y == 'nifty_500' and lag == 1").iloc[0]

    # Mask the flagged return dates in every series. Dropping rows before shifting
    # would change the distances between sessions on opposite sides of a flag.
    daily = sample(returns["Daily"])[list(ASSETS)].copy()
    flagged = levels.outlier_fields.reindex(daily.index).fillna("").ne("")
    daily.loc[flagged, :] = np.nan
    masked_lags = lead_lag(daily)
    intervals = _weekly_intervals(weekly)
    shocks = _weekly_shocks(weekly)
    for name, table in (
        ("lead_lag_weekly", weekly_lags), ("lead_lag_masked", masked_lags),
        ("weekly_intervals", intervals), ("weekly_shocks", shocks),
    ):
        table.to_csv(OUTPUT / f"{name}.csv", index=False)

    return {
        "weekly": {**_lag_counts(weekly_lags), "fxNext": float(fx_next.r), "fxNextN": int(fx_next.n)},
        "daily": {**_lag_counts(baseline_lags), "maskedDates": int(flagged.sum()),
                  "maskedPositiveHits": _lag_counts(masked_lags)["positiveHits"]},
        "intervals": intervals.set_index("metric")[["r", "low", "high"]].to_dict("index"),
        "shocks": {
            asset: group.drop(columns="x").set_index("y").to_dict("index")
            for asset, group in shocks.groupby("x")
        },
    }
