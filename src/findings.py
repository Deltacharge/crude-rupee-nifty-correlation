"""Committee wording shared by the dashboard and the one-page brief."""

import json

from src.analyze import OUTPUT


def read_findings():
    return json.loads((OUTPUT / "headline.json").read_text(encoding="utf-8"))


def headline_sentence(correlations):
    pairs = correlations.query("frequency == 'Weekly' and y == 'nifty_500'").set_index("x")
    fx, oil = pairs.loc["usd_inr"], pairs.loc["brent_inr"]
    return (f"Weekly Nifty 500 returns had a stronger link to USD/INR ({fx.r:+.2f}) "
            f"than to rupee-priced Brent ({oil.r:+.2f}).")


def headline_inference(metrics):
    weekly = metrics["checks"]["weekly"]
    return (f"With FX one week earlier, correlation was {weekly['fxNext']:+.2f}. "
            "Use rupee weakness to prompt a risk review. An automatic hedge lacks support.")


def shock_sentence(metrics):
    shock = metrics["checks"]["shocks"]["usd_inr"]["nifty_500"]
    return (f"In the {shock['n']} weeks with the largest USD/INR increases, Nifty 500 averaged "
            f"{shock['samePct']:+.2f}% that week and {shock['nextPct']:+.2f}% the following week "
            f"({shock['nextN']} follow-ups).")


def lag_sentence(metrics):
    day, week = (metrics["checks"][name] for name in ("daily", "weekly"))
    return (f"Across both indices and all three drivers, {day['positiveHits']} of {day['positiveTests']} "
            f"positive daily lags met q < 0.05. Excluding returns on {day['maskedDates']} flagged dates left "
            f"{day['maskedPositiveHits']}. At 1–4 weeks, {week['positiveHits']} of {week['positiveTests']} met the threshold.")


def robustness_sentence(metrics):
    base, shifted = metrics["matched"], metrics["shifted"]
    return (f"On {base['n']} matched weeks, the difference in absolute correlations "
            f"(INR Brent minus USD Brent, both vs Nifty 500) changed from {base['gap']:+.3f} "
            f"to {shifted['gap']:+.3f} when we used older FX observations.")


RECOMMENDATION = (
    "Review both equity exposures when the rupee weakens sharply. Stress-test a weaker rupee alone "
    "and alongside higher oil prices. Consider a hedge or rebalance only if the portfolio’s estimated "
    "loss breaches its risk limit and the benefit justifies the cost."
)
