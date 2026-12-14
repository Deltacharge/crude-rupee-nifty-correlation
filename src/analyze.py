"""Generate the statistical CSVs from the frozen daily levels."""

import json
from itertools import combinations, product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import linregress, pearsonr

from src.build_dataset import START, read_eia_workbook, read_nifty_response, read_series

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = DATA / "analysis"
ASSETS = ("brent_usd", "usd_inr", "brent_inr", "nifty_50", "nifty_500")
GLOBAL = ASSETS[:3]
EQUITIES = ASSETS[3:]
PAIRS = list(product(GLOBAL, EQUITIES))
FREQUENCIES = {"Daily": None, "Weekly": "W-FRI", "Monthly": "M", "Annual": "Y"}
SAME_DATE = dict(zip(GLOBAL, ("same_date_brent_usd", "same_date_usd_inr", "same_date_brent_inr")))


def load_levels():
    frame = pd.read_csv(DATA / "compiled/daily_levels.csv", parse_dates=["date_ist"], float_precision="round_trip")
    return frame.set_index("date_ist")


def validate(levels):
    manifest = pd.read_csv(DATA / "source_manifest.csv").set_index("series_id")
    if manifest.retrieval_date_ist.eq("2026-12-13").all():
        expected_bounds = (pd.Timestamp("2016-04-01"), pd.Timestamp("2026-12-04"))
        assert len(levels) == 2491 and (levels.index.min(), levels.index.max()) == expected_bounds
    assert levels.index.is_unique and levels.index.is_monotonic_increasing
    assert levels["nifty_close_ist"].eq(levels.index.strftime("%Y-%m-%d") + "T15:30:00+05:30").all()
    assert np.isfinite(levels[list(ASSETS)]).all().all() and levels[list(ASSETS)].gt(0).all().all()
    assert np.allclose(levels.brent_inr, levels.brent_usd * levels.usd_inr, rtol=1e-12, atol=0)
    brent_id = "RBRTE" if "RBRTE" in manifest.index else "DCOILBRENTEU"
    brent_path = ROOT / manifest.loc[brent_id, "raw_file"]
    fx_path = ROOT / manifest.loc["DEXINUS", "raw_file"]
    brent = read_eia_workbook(brent_path) if brent_path.suffix == ".xls" else read_series(brent_path, "brent_usd")
    sources = (
        ("brent_source_date", "brent_usd", brent),
        ("fx_source_date", "usd_inr", read_series(fx_path, "usd_inr")),
    )
    calendar = set(brent)
    for date_column, value_column, records in sources:
        calendar.intersection_update(records)
        days = pd.DatetimeIndex(sorted(records))
        position = days.searchsorted(levels.index, side="left") - 1
        assert (position >= 0).all()
        assert (days[position] == pd.to_datetime(levels[date_column])).all()
        assert np.array_equal(levels[value_column], [records[d.date()] for d in days[position]])
        assert np.array_equal(levels[SAME_DATE[value_column]], [records[d.date()] for d in levels.index])
    for index in EQUITIES:
        path = ROOT / manifest.loc[index.upper().replace("_", " "), "raw_file"]
        raw = (read_nifty_response if path.suffix == ".json" else read_series)(path, index)
        calendar.intersection_update(raw)
        assert np.array_equal(levels[index], [raw[d.date()] for d in levels.index])
    assert list(levels.index.date) == sorted(day for day in calendar if day >= START)
    assert np.allclose(levels.same_date_brent_inr, levels.same_date_brent_usd * levels.same_date_usd_inr,
                       rtol=1e-12, atol=0)


def delayed_levels(levels):
    """Count five common-session rows back from the original FX source date."""
    anchors = levels.index.searchsorted(pd.to_datetime(levels.fx_source_date), side="right") - 1
    rows = anchors - 5
    result = levels.copy()
    result["fx_shift_row_ist"] = pd.Series(levels.index.take(rows.clip(min=0)), index=levels.index).where(rows >= 0)
    result["usd_inr"] = result.fx_shift_row_ist.map(levels.usd_inr)
    result["brent_inr"] = result.brent_usd * result.usd_inr
    return result


def return_series(levels, frequency, fields=ASSETS, input_field=""):
    data = levels[list(fields)].copy()
    if frequency is None:
        endpoints = data
        partial = np.zeros(len(endpoints), dtype=bool)
    else:
        grouped = data.groupby(data.index.to_period(frequency))
        last_days = grouped.apply(lambda group: group.index[-1])
        endpoints = data.loc[last_days.to_numpy()]
        periods = endpoints.index.to_period(frequency)
        partial = np.zeros(len(endpoints), dtype=bool)
        # An observed later period confirms interior periods have ended.
        partial[-1] = endpoints.index[-1] < periods[-1].end_time.normalize()
    returns = np.log(endpoints).diff()
    returns["period_start_ist"] = endpoints.index.to_series().shift()
    returns["partial"] = partial
    returns.iloc[0, returns.columns.get_loc("partial")] = True
    returns["unit"] = "log return"
    if input_field:
        returns["fx_shift_row_ist"] = levels[input_field].reindex(returns.index)
    return returns


def sample(frame, start=None, end=None):
    selected = frame.loc[~frame.partial]
    if start is not None:
        selected = selected.loc[selected.period_start_ist >= pd.Timestamp(start)]
    if end is not None:
        selected = selected.loc[:pd.Timestamp(end)]
    return selected


def paired(frame, x, y):
    return frame[[x, y]].dropna()


def correlation(frame, x, y):
    values = paired(frame, x, y)
    if len(values) < 3 or values[x].nunique() < 2 or values[y].nunique() < 2:
        return np.nan, np.nan, len(values)
    result = pearsonr(values[x], values[y])
    return result.statistic, result.pvalue, len(values)


def matrices(returns):
    records = []
    for frequency, frame in returns.items():
        for x, y in combinations(ASSETS, 2):
            r, p, n = correlation(sample(frame), x, y)
            records.append((frequency, x, y, r, p, n))
    return pd.DataFrame(records, columns=["frequency", "x", "y", "r", "p", "n"])


def rolling(frame):
    records = []
    for (x, y), window in product(PAIRS, (60, 180)):
        r = frame[x].rolling(window).corr(frame[y]).dropna()
        low, high = r.quantile([0.05, 0.95])
        records.append(pd.DataFrame({
            "date_ist": r.index, "x": x, "y": y, "window": window,
            "r": r.to_numpy(), "n": window, "band_low": low, "band_high": high,
            "outside_band": (~r.between(low, high)).to_numpy(),
        }))
    return pd.concat(records, ignore_index=True)


def lead_lag(frame, max_lag=20):
    records = []
    for (x, y), lag in product(PAIRS, range(-max_lag, max_lag + 1)):
        pair = frame[[x, y]].copy()
        pair[x] = pair[x].shift(lag)
        r, p, n = correlation(pair, x, y)
        records.append((x, y, lag, r, p, n))
    table = pd.DataFrame(records, columns=["x", "y", "lag", "r", "p", "n"])
    tested = table.loc[table.lag.ne(0), "p"].dropna().sort_values()
    rank = np.arange(1, len(tested) + 1)
    q = np.minimum.accumulate((tested * len(tested) / rank).to_numpy()[::-1])[::-1]
    table["q"] = np.nan
    table.loc[tested.index, "q"] = q.clip(0, 1)
    return table


def betas(frame):
    records = []
    for x, y in PAIRS:
        values = paired(frame, x, y)
        if len(values) < 3 or values[x].nunique() < 2:
            records.append((x, y, np.nan, np.nan, np.nan, np.nan, len(values)))
            continue
        fit = linregress(values[x], values[y])
        records.append((x, y, fit.slope, fit.intercept, fit.stderr, fit.pvalue, len(values)))
    return pd.DataFrame(records, columns=["x", "y", "beta", "intercept", "stderr", "p", "n"])


def regimes(frame):
    oil = frame.brent_usd.rolling(20).sum()
    fx = frame.usd_inr.rolling(20).sum()
    vol = frame.nifty_50.rolling(20).std()
    median = vol.median()
    conditions = {
        "Crude rising": oil.gt(0), "Crude falling": oil.lt(0),
        "Rupee weakening": fx.gt(0), "Rupee strengthening": fx.lt(0),
        "High volatility": vol.ge(median), "Low volatility": vol.lt(median),
    }
    records = []
    for (name, mask), (x, y) in product(conditions.items(), PAIRS):
        r, p, n = correlation(frame.loc[mask], x, y)
        records.append((name, x, y, r, p, n, median))
    return pd.DataFrame(records, columns=["regime", "x", "y", "r", "p", "n", "daily_volatility_cutoff"])


def subperiods(returns):
    periods = {
        "2016–2019": ("2016-04-01", "2019-12-31"),
        "2020–2022": ("2020-01-01", "2022-12-31"),
        "2023 onward": ("2023-01-01", returns["Daily"].index[-1]),
    }
    records = []
    for (label, (start, end)), (name, frame), (x, y) in product(periods.items(), returns.items(), PAIRS):
        r, p, n = correlation(sample(frame, start, end), x, y)
        records.append((label, name, x, y, r, p, n))
    return pd.DataFrame(records, columns=["subperiod", "frequency", "x", "y", "r", "p", "n"])


def headline_check(weekly, shifted_weekly):
    base = sample(weekly)
    shifted = sample(shifted_weekly)
    overlap = shifted[list(ASSETS)].dropna().index.intersection(base.index)
    metrics = {}
    for label, frame in (("full", base), ("matched", base.loc[overlap]), ("shifted", shifted.loc[overlap])):
        usd, _, n = correlation(frame, "brent_usd", "nifty_500")
        inr, _, n_inr = correlation(frame, "brent_inr", "nifty_500")
        assert n == n_inr
        metrics[label] = {"usd": usd, "inr": inr, "gap": abs(inr) - abs(usd), "n": n}
    gap = metrics["matched"]["gap"]
    shifted_gap = metrics["shifted"]["gap"]
    # A fixed absolute tolerance can classify an almost vanished small gap as unchanged.
    metrics["survives"] = bool(
        np.sign(gap) == np.sign(shifted_gap) and abs(shifted_gap - gap) <= 0.5 * abs(gap)
    )
    return metrics


def key_metrics(levels, roll):
    records = []
    for asset in ASSETS:
        level = levels[asset].iloc[-1]
        year = levels.index[-1].year
        baseline = levels.loc[levels.index.year < year, asset].tail(1)
        records.append((asset, level, (level / baseline.iloc[0] - 1) * 100, 2))
    cutoff = levels.index[-1] - pd.DateOffset(years=10)
    last = roll.loc[roll.window.eq(60) & roll.date_ist.gt(cutoff)].groupby(["x", "y"], sort=False).agg(
        latest_r=("r", "last"), average_r=("r", "mean"), n_windows=("r", "size"), n=("n", "last")
    ).reset_index()
    return pd.DataFrame(records, columns=["asset", "latest", "ytd_pct", "n"]), last


def main():
    levels = load_levels()
    validate(levels)
    delayed = delayed_levels(levels)
    returns = {name: return_series(levels, freq) for name, freq in FREQUENCIES.items()}
    shifted = {name: return_series(delayed, freq, input_field="fx_shift_row_ist") for name, freq in FREQUENCIES.items()}
    daily = returns["Daily"]
    adjusted = shifted["Daily"]
    same = return_series(
        levels.rename(columns={**{x: f"aligned_{x}" for x in GLOBAL}, **{v: k for k, v in SAME_DATE.items()}}), None
    )
    roll = rolling(daily)
    levels_kpi, rolling_kpi = key_metrics(levels, roll)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for label, tables in (("primary", returns), ("shifted_fx", shifted)):
        for freq, frame in tables.items():
            frame.to_csv(OUTPUT / f"returns_{label}_{freq.lower()}.csv", index_label="date_ist")
    outputs = {
        "correlations": matrices(returns), "same_date_reference": matrices({"Daily": same}),
        "rolling": roll, "lead_lag": lead_lag(daily), "lead_lag_shifted_fx": lead_lag(adjusted),
        "betas": betas(daily), "betas_shifted_fx": betas(adjusted),
        "regimes": regimes(daily), "regimes_shifted_fx": regimes(adjusted),
        "subperiods": subperiods(returns), "levels_kpi": levels_kpi, "rolling_kpi": rolling_kpi,
    }
    for name, table in outputs.items():
        table.to_csv(OUTPUT / f"{name}.csv", index=False)
    headline = headline_check(returns["Weekly"], shifted["Weekly"])
    from src.robustness import run_checks
    headline["checks"] = run_checks(levels, returns, outputs["lead_lag"])
    (OUTPUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")
    from src.weekly_fx import diagnostics
    from src.export_web import export_web

    fx_diagnostics = diagnostics(levels, returns, same, outputs["subperiods"])
    fx_diagnostics.to_csv(OUTPUT / "weekly_fx_diagnostics.csv", index=False)
    export_web(levels, returns, shifted, outputs, headline, fx_diagnostics)
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
