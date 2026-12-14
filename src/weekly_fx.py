"""Sensitivity checks for weekly FX and equity correlations."""

import numpy as np
import pandas as pd

from src.analyze import EQUITIES, correlation, sample

RESAMPLES = 5000
SEED = 42
BLOCK = 4


def block_interval(pair):
    rng = np.random.default_rng(SEED)
    values = pair.to_numpy()
    n = len(values)
    starts = rng.integers(0, n - BLOCK + 1, size=(RESAMPLES, (n + BLOCK - 1) // BLOCK))
    indices = (starts[:, :, None] + np.arange(BLOCK)).reshape(RESAMPLES, -1)[:, :n]
    samples = values[indices]
    centered = samples - samples.mean(axis=1, keepdims=True)
    x, y = centered.transpose(2, 0, 1)
    estimates = (x * y).sum(axis=1) / np.sqrt((x * x).sum(axis=1) * (y * y).sum(axis=1))
    return np.quantile(estimates, [0.025, 0.975])


def diagnostics(levels, returns, same_date, subperiods):
    fx = "usd_inr"
    fields = [fx, *EQUITIES]
    weekly = sample(returns["Weekly"])[fields]
    daily = sample(returns["Daily"])[fields]
    rolling = daily.rolling(5).sum()
    endpoints = {}
    for day in ("Thursday", "Friday"):
        frame = levels.loc[levels.index.day_name() == day, fields].copy()
        frame.index = frame.index.to_period("W-FRI")
        frame = frame.reindex(pd.period_range(frame.index.min(), frame.index.max(), freq="W-FRI"))
        endpoints[day] = np.log(frame).diff().dropna()
    match = endpoints["Friday"].index.intersection(endpoints["Thursday"].index)
    rows = []

    def add(test, frame, equity, lag=None, limits=(None, None), period="Full history"):
        r, p, n = correlation(frame, fx, equity)
        rows.append((test, period, equity, lag, r, p, n, *limits))

    for equity in EQUITIES:
        add("weekly_last_common", weekly, equity, limits=block_interval(weekly[[fx, equity]].dropna()))
        add("daily_aligned", daily, equity)
        add("daily_same_source_date_reference", sample(same_date), equity)
        add("rolling_5_sessions", rolling, equity)
        add("nonoverlapping_5_sessions", rolling.iloc[4::5], equity)
        for day in ("Thursday", "Friday"):
            add(f"{day.lower()}_weekly", endpoints[day], equity)
            add(f"{day.lower()}_weekly_matched", endpoints[day].loc[match], equity)
        for lag in range(5):
            add("daily_fx_lag", daily.assign(usd_inr=daily[fx].shift(lag)), equity, lag=lag)
        add("daily_fx_reverse_lag_reference", daily.assign(usd_inr=daily[fx].shift(-1)), equity, lag=-1)
        selected = subperiods.query("frequency == 'Weekly' and x == @fx and y == @equity")
        for item in selected.itertuples():
            rows.append(("weekly_subperiod", item.subperiod, equity, None, item.r, item.p, item.n, None, None))

    result = pd.DataFrame(rows, columns=["test", "period", "equity", "lag_sessions", "r", "p", "n", "ci_low", "ci_high"])
    result["bootstrap_resamples"] = pd.Series(RESAMPLES, index=result.index).where(result.ci_low.notna()).astype("Int64")
    result["bootstrap_seed"] = pd.Series(SEED, index=result.index).where(result.ci_low.notna()).astype("Int64")
    result["bootstrap_block_weeks"] = pd.Series(BLOCK, index=result.index).where(result.ci_low.notna()).astype("Int64")
    return result
