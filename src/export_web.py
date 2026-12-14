"""Write the React dashboard's precomputed data and explanatory copy."""

from datetime import datetime
from zoneinfo import ZoneInfo

import json
import pandas as pd

from src.analyze import ASSETS, DATA, ROOT, betas, correlation, lead_lag, regimes, sample
from src.findings import RECOMMENDATION, headline_inference, headline_sentence, lag_sentence, robustness_sentence, shock_sentence

DESTINATION = ROOT / "web/public/data"


def records(table):
    return table.astype(object).where(pd.notna(table), None).to_dict(orient="records")


def lag_panel(table, equity):
    chosen = table.query("y == @equity and x in ['brent_inr','usd_inr']")
    candidates = chosen.loc[chosen.lag.ne(0) & chosen.r.notna()]
    peak = candidates.loc[candidates.r.abs().idxmax()] if len(candidates) else None
    if peak is not None and not peak.q < 0.05:
        peak = None
    return {"rows": records(chosen), "peak": records(peak.to_frame().T)[0] if peak is not None else None}


def export_web(levels, returns, shifted, outputs, headline, fx_diagnostics):
    DESTINATION.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
    first, last = (levels.index[i].date().isoformat() for i in (0, -1))
    ranges = {"full": (first, last)}
    for key, start, end in (
        ("early", first, "2019-12-31"),
        ("middle", "2020-01-01", "2022-12-31"),
        ("recent", "2023-01-01", last),
    ):
        calendar = levels.loc[start:end].index
        if len(calendar):
            ranges[key] = tuple(day.date().isoformat() for day in (calendar[0], calendar[-1]))

    def write(name, payload, n, coverage=(first, last)):
        document = {"n": n, "range": dict(zip(("start", "end"), coverage)), "generatedAt": generated, "data": payload}
        (DESTINATION / f"{name}.json").write_text(
            json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )

    def pair_row(table, x, y):
        return table.loc[table.x.eq(x) & table.y.eq(y)].iloc[0]

    per_range = {name: {} for name in ("correlations", "rolling", "leadlag", "regimes", "betas")}
    for key, (start, end) in ranges.items():
        date_range = {"start": start, "end": end}
        selections = {freq: sample(frame, start, end) for freq, frame in returns.items()}
        daily = selections["Daily"]
        late = sample(shifted["Daily"], start, end)
        per_range["correlations"][key] = {}
        for freq, frame in selections.items():
            cells = []
            for y in ASSETS:
                for x in ASSETS:
                    r, _, n = correlation(frame, x, y) if x != y else (
                        (1.0 if frame[x].nunique() > 1 else float("nan")), None, int(frame[x].count())
                    )
                    cells.append({"x": x, "y": y, "r": None if pd.isna(r) else float(r), "n": n})
            per_range["correlations"][key][freq] = {"n": len(frame), "range": date_range, "cells": cells}
        roll = outputs["rolling"].query("window == 60 and y == 'nifty_500' and x in ['brent_usd', 'brent_inr']")
        roll = roll.loc[roll.date_ist.between(start, end)].copy()
        roll["date_ist"] = roll.date_ist.dt.strftime("%Y-%m-%d")
        per_range["rolling"][key] = {"n": int(roll.date_ist.nunique()), "range": date_range, "rows": records(roll)}
        lag = outputs["lead_lag"] if key == "full" else lead_lag(daily)
        per_range["leadlag"][key] = {
            "n": len(daily), "range": date_range, **lag_panel(lag, "nifty_50"),
            "broad": lag_panel(lag, "nifty_500"),
        }
        regime = outputs["regimes"] if key == "full" else regimes(daily)
        chosen_regimes = regime.query("x == 'brent_inr'")
        per_range["regimes"][key] = {"n": len(daily), "range": date_range, "rows": records(chosen_regimes)}
        per_range["betas"][key] = {
            "n": len(daily), "range": date_range,
            "baseline": records(outputs["betas"] if key == "full" else betas(daily)),
            "shifted": records(outputs["betas_shifted_fx"] if key == "full" else betas(late)),
        }

    daily_count = len(sample(returns["Daily"]))
    for name, payload in per_range.items():
        write(name, payload, payload["full"]["n"] if name == "rolling" else daily_count)
    spark = levels.tail(60)[list(ASSETS)].reset_index()
    spark["date_ist"] = spark.date_ist.dt.strftime("%Y-%m-%d")
    rolling_summary = outputs["rolling_kpi"]
    write("latest", {"brentDate": levels.brent_source_date.iat[-1], "fxDate": levels.fx_source_date.iat[-1],
                     "levels": records(outputs["levels_kpi"]), "spark": records(spark), "sparkN": len(spark),
                     "rollingSummary": records(rolling_summary)}, len(spark),
          (spark.date_ist.iloc[0], spark.date_ist.iloc[-1]))
    events = pd.read_csv(DATA / "verified_events.csv")
    write("events", records(events), len(events))
    manifest = pd.read_csv(DATA / "source_manifest.csv")
    cleaning = pd.read_csv(DATA / "cleaning_log.csv")
    spot = pd.read_csv(DATA / "brent_spot_check.csv")
    n_dropped = int(cleaning.action.eq("dropped").sum())
    n_fallback = int(cleaning.action.eq("prior-date fallback").sum())
    n_flagged = int(levels.outlier_fields.notna().sum())
    n_pending = int(spot.match.isna().sum())
    matched_spot = int(spot.match.eq("yes").sum())
    mismatched_spot = int(spot.match.eq("no").sum())
    timing_cases = [
        ("Prior-date daily", "daily_aligned"),
        ("Same-date daily", "daily_same_source_date_reference"),
        ("Weekly", "weekly_last_common"),
    ]
    timing_keys = [key for _, key in timing_cases]
    fx_timing = fx_diagnostics.query(
        "equity == 'nifty_500' and test in @timing_keys"
    ).set_index("test")
    beta = pair_row(outputs["betas"], "usd_inr", "nifty_500")
    beta_late = pair_row(outputs["betas_shifted_fx"], "usd_inr", "nifty_500")
    segment = outputs["subperiods"].query("frequency == 'Weekly' and x == 'brent_inr' and y == 'nifty_500'")
    earlier = segment.loc[segment.subperiod.eq("2020–2022")].iloc[0]
    later = segment.loc[segment.subperiod.eq("2023 onward")].iloc[0]
    fx_weekly = fx_timing.loc["weekly_last_common"]
    ix_gap = headline["checks"]["intervals"]["indexDiff"]
    write("meta", {
        "title": "Crude, Rupee & Nifty Correlation Dashboard",
        "heading": headline_sentence(outputs["correlations"]),
        "headlineInference": headline_inference(headline),
        "headline": headline, "robustness": robustness_sentence(headline),
        "coverage": f"{levels.index[0]:%d %b %Y} – {levels.index[-1]:%d %b %Y} IST",
        "ranges": [{"id": k, "start": a, "end": b} for k, (a, b) in ranges.items()],
        "refresh": f"{pd.Timestamp(manifest.retrieval_date_ist.max()):%d %b %Y} IST",
        "takeaways": [
            shock_sentence(headline) + " These are simple returns. The top tenth was defined using the entire sample.",
            f"Weekly USD/INR correlation with Nifty 500 was {fx_weekly.r:+.3f} (95% block bootstrap interval {fx_weekly.ci_low:+.3f} to {fx_weekly.ci_high:+.3f}).",
            f"Weekly Nifty 500 correlation with INR Brent moved from {earlier.r:+.3f} in 2020–2022 (n = {earlier.n}) to {later.r:+.3f} from 2023 onward (n = {later.n}).",
            f"Nifty 500’s daily USD/INR beta moved from {beta.beta:+.3f} (n = {beta.n:,}) to {beta_late.beta:+.3f} (n = {beta_late.n:,}) after the FX delay check.",
            f"Weekly INR Brent correlations were similar for the two indices. Nifty 500 minus Nifty 50 was {ix_gap['r']:+.3f} (95% block interval {ix_gap['low']:+.3f} to {ix_gap['high']:+.3f}).",
        ],
        "recommendation": RECOMMENDATION,
        "limits": "The estimates describe historical co-movement. The Brent assessment time is unverified, the H.10 series is released with a delay, and correlations vary across periods. These estimates cannot establish causality.",
        "identity": "INR Brent log returns equal USD Brent plus USD/INR log returns. Its correlations are statistically dependent on those inputs.",
        "timing": "Nifty price indices measure price sensitivity and exclude dividends. We use the regular 15:30 IST close convention. Global prices use their latest observation strictly before the Indian session date. Earlier fallback dates are logged.",
        "publication": "The Federal Reserve H.10 release publishes daily USD/INR observations the following week. The robustness variant moves the aligned FX input five common rows back from the original prior FX observation, using the last common session on or before that date as the anchor.",
        "cleaning": f"{len(levels):,} common sessions retained, {n_dropped} dates dropped, {n_fallback:,} earlier global observations logged, and {n_flagged} flagged rows retained.",
        "brentCheck": (f"FRED Brent spot check: {matched_spot} matches, {mismatched_spot} mismatches, "
                       f"and {n_pending} pending in the audit file."),
        "timingCases": [{"label": label, "r": float(fx_timing.loc[key, "r"]), "n": int(fx_timing.loc[key, "n"])}
                        for label, key in timing_cases],
        "timingNote": ("Same-date FX is fixed at New York noon, after the Indian close, and is excluded from the "
                       "primary alignment. FX-leading lags 1–4 are near zero. Weekly aggregation changes the measured "
                       "association, and the diagnostics do not identify why it is stronger or establish an FX lead."),
        "rollingNote": "Each window spans 60 returns and may start before the selected period. Event dates give context without implying cause.",
        "lagNote": "Positive lags put the global return first. Negative lags put equities first. Zero compares the same aligned row. Peak labels require Benjamini–Hochberg q < 0.05.",
        "lagSensitivity": lag_sentence(headline),
        "regimeNote": "Oil and rupee groups use 20-session changes in USD Brent and USD/INR. A rising USD/INR means a weaker rupee. Volatility splits at the median 20-session Nifty 50 standard deviation.",
        "sources": records(manifest),
    }, len(levels))
