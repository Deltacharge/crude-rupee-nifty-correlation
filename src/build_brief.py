"""Render a single A4 investment memo using the same results as the dashboard."""

import pandas as pd
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from src.analyze import OUTPUT, ROOT, load_levels
from src.findings import RECOMMENDATION, headline_sentence, read_findings, shock_sentence

INK, TEAL, SOFT, MUTED = "#122B42", "#096C64", "#E8F5F2", "#425C70"


def main():
    results = read_findings()
    checks = results["checks"]
    weekly, daily = checks["weekly"], checks["daily"]
    fx_shock = checks["shocks"]["usd_inr"]["nifty_500"]
    dates = load_levels().index
    corr = pd.read_csv(OUTPUT / "correlations.csv")
    table = corr.query("frequency == 'Weekly'").set_index(["x", "y"])
    fx = pd.read_csv(OUTPUT / "weekly_fx_diagnostics.csv").query(
        "test == 'weekly_last_common' and equity == 'nifty_500'").iloc[0]
    segments = pd.read_csv(OUTPUT / "subperiods.csv").query(
        "frequency == 'Weekly' and y == 'nifty_500' and x == 'brent_inr'").set_index("subperiod")
    gap = checks["intervals"]["gap"]
    target = ROOT / "deliverables" / "insight_brief.pdf"
    target.parent.mkdir(exist_ok=True)
    page = Canvas(str(target), pagesize=A4)
    page.setTitle("Should the committee hedge after a rupee or oil shock?")
    w, h = A4
    left = 39
    right = w - left

    def text(x, y, value, size=10.4, color=INK, bold=False, align="left"):
        font = "Helvetica-Bold" if bold else "Helvetica"
        page.setFillColor(HexColor(color))
        page.setFont(font, size)
        draw = page.drawRightString if align == "right" else page.drawString
        draw(x, h-y, value)

    def block(y, value, size=10.6, step=14.1, color=INK, bold=False, inset=0):
        line = ""
        for word in value.split():
            new = (line + " " + word).strip()
            if stringWidth(new, "Helvetica-Bold" if bold else "Helvetica", size) > right-left-2*inset:
                text(left+inset, y, line, size, color, bold)
                y += step
                line = word
            else:
                line = new
        text(left+inset, y, line, size, color, bold)
        return y+step

    def bar(y, height, color):
        page.setFillColor(HexColor(color))
        page.rect(left, h-y-height, right-left, height, stroke=0, fill=1)

    def label(y, title):
        text(left, y, title, 12.3, TEAL, True)
        return y+17

    text(left, 40, "INVESTMENT COMMITTEE    /    INDIA EQUITIES", 9, TEAL, True)
    text(right, 40, f"{dates[0]:%d %b %Y} - {dates[-1]:%d %b %Y}   |   {len(dates):,} sessions", 9, MUTED, align="right")
    bar(50, 1.5, TEAL)
    text(left, 84, "Should we hedge after a rupee or oil shock?", 23.5, INK, True)
    y = block(109, headline_sentence(corr) + " With FX one week earlier, the correlation was "
              f"{weekly['fxNext']:+.2f}. The evidence supports a risk review, with no automatic change in equity exposure.",
              13.2, 17, TEAL, True)
    y += 5
    bar(y, 67, SOFT)
    for i, (name, value) in enumerate((
        ("SHOCK WEEK", fx_shock["samePct"]), ("FOLLOWING WEEK", fx_shock["nextPct"]),
        ("ALL WEEKS", fx_shock["allPct"]),
    )):
        x = left + 13 + i * (right-left)/3
        text(x, y+19, name, 8.8, TEAL, True)
        text(x, y+48, f"{value:+.2f}%", 22, INK, True)
    y = block(y+83, "Mean Nifty 500 simple returns. " + shock_sentence(results) +
              f" The top tenth started at about +{fx_shock['thresholdPct']:.2f}% in USD/INR. "
              f"Equities fell in {fx_shock['nextDownN']} of the {fx_shock['nextN']} following weeks. "
              "We identified these weeks retrospectively.")
    y = label(y+12, f"Weekly correlations across {int(fx.n)} complete weeks")
    for i, (name, key) in enumerate((("Driver", None), ("USD/INR", "usd_inr"),
                                      ("Brent in USD", "brent_usd"), ("Brent in INR", "brent_inr"))):
        if i == 0:
            bar(y-11, 19, INK)
        elif i == 1:
            bar(y-11, 19, SOFT)
        text(left+8, y+2, name, 10, "#FFFFFF" if not i else INK, i < 2)
        for x, eq, title in ((right-175, "nifty_50", "Nifty 50"), (right-14, "nifty_500", "Nifty 500")):
            val = f"{table.loc[(key, eq), 'r']:+.3f}" if i else title
            text(x, y+2, val, 10.3, "#FFFFFF" if not i else INK, i < 2, "right")
        y += 19
    bar(y-11, 0.7, "#C7D7DC")
    y = block(y+6, f"A rising USD/INR means a weaker rupee. Its weekly link with Nifty 500 stayed negative across "
              f"all three subperiods (full-sample 95% block interval {fx.ci_low:+.3f} to {fx.ci_high:+.3f}). "
              f"INR Brent changed sign, from {segments.loc['2020–2022','r']:+.3f} in 2020–2022 "
              f"to {segments.loc['2023 onward','r']:+.3f} from 2023 onward.")
    y = block(y+5, f"Converting oil to rupees showed no reliable advantage. The difference in absolute Nifty 500 "
              f"correlations (INR minus USD) was {gap['r']:+.3f}. Its exploratory 95% paired block range was "
              f"{gap['low']:+.3f} to {gap['high']:+.3f}. The two indices had similar oil sensitivity.")
    y = label(y+11, "How much warning did the moves give?")
    y = block(y, f"Across both indices and all three drivers, {daily['positiveHits']} of {daily['positiveTests']} "
              f"daily leads met the 5% false discovery threshold. Masking {daily['maskedDates']} flagged return dates "
              f"left {daily['maskedPositiveHits']}. At one to four weeks, {weekly['positiveHits']} of "
              f"{weekly['positiveTests']} leads met it. These checks provide little support for timing a hedge.")
    y = label(y+11, "Committee action")
    y = block(y, RECOMMENDATION)
    y = label(y+11, "Limits and sources")
    y = block(y, "We used log returns on NSE Indices price closes and earlier global observations on common dates. "
              "The Fed publishes its H.10 rates the following week. Brent’s exact assessment time is uncertain. "
              "Associations can reflect shared shocks. The analysis cannot establish causality or trading profits. "
              "Intervals use 5,000 resamples of four-week blocks.", 9.6, 12.8, MUTED)
    y = block(y+4, "The direct FRED downloads failed. We used EIA’s RBRTE workbook for Brent and the FRED DEXINUS "
              "page export for FX. The source manifest links all four raw files.", 9.6, 12.8, MUTED)
    if y > h-28:
        raise ValueError(f"Brief exceeds printable height at {y:.0f} pt")
    page.showPage()
    page.save()
    print(f"One A4 page written to {target.name}. Last line ends near {y:.0f} pt.")


if __name__ == "__main__":
    main()
