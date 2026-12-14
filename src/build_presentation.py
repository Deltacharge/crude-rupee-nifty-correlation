"""Build the editable eight-slide committee presentation and its timed speaker notes."""

from datetime import datetime, timezone

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Pt

from src.analyze import ROOT, OUTPUT, load_levels
from src.findings import read_findings

NAVY, WHITE, PAPER, TEAL = "102B43", "FFFFFF", "F6F9FA", "086B65"
MINT, AMBER, MUTED, LINE, RED = "62E0C5", "FFCA75", "456175", "CDDBE0", "AE4827"


def text(slide, x, y, width, height, value, size=16, color=NAVY, bold=False, align="left"):
    shape = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(width), Pt(height))
    tf = shape.text_frame
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.word_wrap = True
    tf.margin_top = tf.margin_bottom = tf.margin_left = tf.margin_right = 0
    tf.text = str(value)
    for p in tf.paragraphs:
        p.alignment = {"right": PP_ALIGN.RIGHT, "left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER}[align]
        p.space_before = p.space_after = Pt(0)
        p.line_spacing = 1.04
        p.font.name = "Arial"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = RGBColor.from_string(color)


def rect(slide, x, y, w, h, color):
    block = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(y), Pt(w), Pt(h))
    block.fill.solid()
    block.fill.fore_color.rgb = RGBColor.from_string(color)
    block.line.fill.background()
    block.shadow.inherit = False


def slide(deck, section, title, source, notes, dark=False):
    s = deck.slides.add_slide(deck.slide_layouts[6])
    n = len(deck.slides)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = RGBColor.from_string(NAVY if dark else PAPER)
    ink, accent, muted = (WHITE, MINT, "B9CFDC") if dark else (NAVY, TEAL, MUTED)
    text(s, 45, 25, 750, 20, "INDIA EQUITIES     /     " + section.upper(), 11, accent, True)
    text(s, 835, 25, 80, 20, f"{n:02d}   /   08", 11, muted, True, "right")
    rect(s, 45, 54, 870, 1, "436079" if dark else LINE)
    text(s, 45, 68, 875, 55, title, 29, ink, True)
    rect(s, 45, 485, 870, 1, "436079" if dark else LINE)
    text(s, 45, 491, 875, 29, source, 10.5, muted)
    s.notes_slide.notes_text_frame.text = notes
    return s


def table(s, y, widths, rows, highlight=1, row_h=44, size=17):
    for i, row in enumerate(rows):
        accent = i == highlight
        rect(s, 45, y, sum(widths), row_h, NAVY if i == 0 else "DDF2ED" if accent else WHITE)
        x = 45
        for j, (width, value) in enumerate(zip(widths, row, strict=True)):
            text(s, x+13, y, width-26, row_h, value, 13 if not i else size,
                 WHITE if not i else TEAL if accent else NAVY, not i or accent or j == 0,
                 "right" if j else "left")
            x += width
        y += row_h
        rect(s, 45, y-0.8, sum(widths), 0.8, LINE)


def signed(value, digits=3):
    return f"{value:+.{digits}f}".replace("-", "−")


def main():
    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(960), Pt(540)
    deck.core_properties.title = "Crude, rupee and Nifty | Investment committee"
    # Replace the library template's unrelated editor and 2013 timestamps.
    deck.core_properties.author = "Market Pulse"
    deck.core_properties.last_modified_by = ""
    built = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    deck.core_properties.created = built
    deck.core_properties.modified = built
    levels = load_levels()
    metrics = read_findings()
    checks = metrics["checks"]
    weekly, daily = checks["weekly"], checks["daily"]
    corr = pd.read_csv(OUTPUT / "correlations.csv").set_index(["frequency", "x", "y"])
    periods = pd.read_csv(OUTPUT / "subperiods.csv").query(
        "frequency == 'Weekly' and y == 'nifty_500'").set_index(["subperiod", "x"])
    intervals = checks["intervals"]
    fx = checks["shocks"]["usd_inr"]["nifty_500"]
    n = metrics["full"]["n"]
    diag = pd.read_csv(OUTPUT / "weekly_fx_diagnostics.csv").query(
        "test == 'weekly_last_common' and equity == 'nifty_500'").iloc[0]
    def r(driver, equity="nifty_500", freq="Weekly"):
        return corr.loc[(freq, driver, equity), "r"]

    s = slide(deck, "Committee decision", "Should we hedge after a rupee or oil shock?",
              f"{levels.index[0]:%d %b %Y} – {levels.index[-1]:%d %b %Y}   /   NSE Indices, Federal Reserve H.10 and EIA   /   correlations.csv and lead_lag_weekly.csv",
              """0:00–0:50   •   Open with the decision
The portfolio question is whether we have enough warning to change Indian equity exposure when oil or the rupee moves sharply. I would put a weak rupee on the risk review list for both indices. I would leave the hedge decision to a portfolio stress test.
A higher USD/INR means more rupees per dollar. Nifty 500 usually moved the other way in aggregate. But there is little of that link left when we put the currency a week earlier. That distinction between a risk we face now and a warning for next week drives my recommendation.
Have the offline dashboard open in a second window.""", True)
    text(s, 45, 146, 845, 57, "Rupee weakness warrants a risk review. The evidence for an automatic hedge is weak.", 22, WHITE, True)
    for i, (name, value, desc) in enumerate((
        ("USD/INR", r("usd_inr"), "Same aligned week"),
        ("USD/INR", weekly["fxNext"], "FX one week earlier"),
        ("INR BRENT", r("brent_inr"), "Same aligned week"),
    )):
        x = 45+295*i
        rect(s, x, 246, 254, 2, MINT if i == 0 else "537087")
        text(s, x, 260, 260, 27, name, 13, MINT if i < 2 else AMBER, True)
        text(s, x, 286, 275, 77, signed(value), 51, WHITE, True)
        text(s, x, 365, 275, 27, desc, 16, "C8DDE7")
    text(s, 45, 426, 865, 34, f"Pearson correlations with Nifty 500 returns   /   {n} weeks   /   {weekly['fxNextN']} one-week pairs", 14, "C8DDE7")

    s = slide(deck, "Data and alignment", "One Indian session has several observation dates",
              "Sources and transformations   /   source_manifest.csv, compiled/daily_levels.csv and cleaning_log.csv",
              """0:50–2:00   •   Walk through the final row
The price indices measure market price changes without reinvested dividends. I kept the intersection of four source calendars and logged each dropped date. To avoid using a later New York observation for an earlier Indian close, the primary series take each global quote strictly before the Indian session date. The newest common session and the retrieval date therefore differ.
Read the last row aloud. Multiply dollars per barrel by rupees per dollar. The Fed publishes H.10 the following week and the exact Brent assessment time is uncertain. This is a historical alignment, not proof that the data were available in real time. We kept a separate same-date comparison and tested older FX inputs.""")
    last = levels.iloc[-1]
    text(s, 45, 128, 865, 42, f"{len(levels):,} common sessions from April 2016. Missing quotes stay missing.", 19, MUTED)
    rows = [("Source", "Observation", "Aligned level"),
            ("EIA Brent spot", pd.Timestamp(last.brent_source_date).strftime("%d %b %Y"), f"USD {last.brent_usd:.2f} / barrel"),
            ("Fed H.10 via FRED", pd.Timestamp(last.fx_source_date).strftime("%d %b %Y"), f"INR {last.usd_inr:.2f} / USD"),
            ("Nifty 50 and Nifty 500", levels.index[-1].strftime("%d %b %Y"), f"{last.nifty_50:,.2f}  /  {last.nifty_500:,.2f} pts")]
    table(s, 187, [330, 195, 345], rows, highlight=None)
    text(s, 45, 378, 870, 42, f"INR Brent    =    {last.brent_usd:.2f}   ×   {last.usd_inr:.2f}    =    INR {last.brent_inr:,.2f} per barrel", 22, TEAL, True)
    text(s, 45, 432, 870, 32, "Publication can lag observation. A prior quote alone does not guarantee a tradable signal.", 16, MUTED)

    s = slide(deck, "Dashboard • Correlation Lab", "The measured link changes with the horizon",
              "Pearson correlations of log returns   /   correlations.csv   /   Annual estimates use just nine complete calendar returns.",
              """2:00–3:25   •   Switch to the dashboard
Open Correlation Lab, choose the full period and select Weekly. Read the USD/INR and Nifty 500 cell. Change to Daily, Monthly and Annual. Return to Weekly before moving on.
Log returns compare relative changes and add across sessions. Trending levels can move together even if their changes do not. Weekly endpoints are the last common day of each Friday-ending week. There are only nine complete annual returns because the first and last calendar years are incomplete. A dramatic annual number therefore gets little weight.
Weekly is a useful committee horizon and less sensitive to the exact session pairing. The FX sign stayed negative using exact Thursday and Friday endpoints.""")
    rows = [("Horizon", "Returns", "USD/INR", "USD Brent", "INR Brent")]
    for interval in ("Daily", "Weekly", "Monthly", "Annual"):
        rows.append((interval, f"{corr.loc[(interval,'usd_inr','nifty_500'),'n']:,}",
                     *(signed(r(driver, freq=interval)) for driver in ("usd_inr","brent_usd","brent_inr"))))
    text(s, 45, 133, 870, 36, "Correlation with Nifty 500 returns", 18, MUTED)
    table(s, 182, [190,135,175,185,185], rows, highlight=2, row_h=42)
    text(s, 45, 405, 858, 64, f"The weekly USD/INR estimate ranges from {signed(diag.ci_low)} to {signed(diag.ci_high)} in a 95% block bootstrap interval. A higher USD/INR means a weaker rupee.", 17, TEAL, True)

    s = slide(deck, "Dashboard • Market Dynamics", "Oil changed direction across periods",
              "Weekly Pearson correlations   /   subperiods.csv   /   Each return must start and finish inside the same period.",
              """3:25–4:50   •   Show the change of sign
In Correlation Lab, leave the heatmap on Weekly. Switch between 2020–2022 and the most recent period. Select Brent INR in the rolling chart and read the low and high. The rolling chart uses 60 daily returns. These are different estimates from the weekly segment figures.
Reset to full history. Expand Verified events. The 4 June 2024 counting date coincides with two flagged equity returns. A dated public record provides context, not proof of the cause. The oil relationship could vary with demand, supply and broader risk sentiment. We did not identify their separate effects.
In Market Dynamics show that daily INR Brent correlations are small even in the volatility split.""")
    text(s, 45, 128, 870, 29, "Weekly correlations with Nifty 500", 17, MUTED)
    rect(s, 527, 174, 1.3, 220, LINE)
    for i, period in enumerate(("2016–2019","2020–2022","2023 onward")):
        y=176+i*76
        text(s, 45, y, 178, 26, period, 16, NAVY, True)
        text(s, 45, y+26, 178, 21, f"{int(periods.loc[(period,'usd_inr'),'n'])} weeks", 13, MUTED)
        for j, name in enumerate(("usd_inr","brent_inr")):
            value=periods.loc[(period,name),"r"]
            length=abs(value)*720
            origin=527-length if value < 0 else 528
            color=TEAL if not j else RED
            rect(s,origin,y+4+j*24,length,15,color)
            label_x = origin-72 if value < 0 else origin+length+7
            text(s,label_x,y+j*24-1,65,24,signed(value),14,color,True,"right" if value < 0 else "left")
    for i, (driver, color) in enumerate((("USD/INR",TEAL),("INR Brent",RED))):
        rect(s, 621+i*146, 139, 20, 10, color)
        text(s,649+i*146,130,115,26,driver,13,color,True)
    text(s, 45, 414, 875, 49, "USD/INR was negative in all three periods. A fixed oil hedge would assume a relationship that changed sign twice.", 17, NAVY, True)

    s = slide(deck, "Dashboard • Investment View", "Changing the oil currency added little",
              "Weekly correlations   /   correlations.csv, weekly_intervals.csv and headline.json   /   5,000 paired draws of four-week blocks",
              """4:50–6:00   •   Compare both indices and currencies
Both indices have similar correlations with each driver. The Nifty 500 includes large caps, so this is not a pure comparison of large versus small firms. A broad index result does not tell us how a specific airline or exporter behaves.
In log returns, rupee Brent equals dollar Brent plus USD/INR. We preserved that dependence in a block bootstrap by resampling the same weeks for every asset. A range crossing zero leaves the currency ranking uncertain. It does not prove equivalence.
In Investment View, point out separate daily slopes. The Nifty 500 currency slope changes from about −0.289 to −0.080 with older FX observations. We cannot add the three slopes.""")
    text(s,45,133,870,33,f"Weekly return correlations across {n} weeks",18,MUTED)
    drivers = [("USD/INR","usd_inr"), ("Brent in USD","brent_usd"), ("Brent in INR","brent_inr")]
    rows=[("Driver","Nifty 50","Nifty 500")]+[(label,signed(r(key,"nifty_50")),signed(r(key))) for label,key in drivers]
    table(s,181,[352,259,259],rows,highlight=3)
    gap = intervals["gap"]
    text(s,45,369,870,50,f"The absolute Nifty 500 correlation changed by {signed(gap['r'])} when Brent was priced in rupees. The paired 95% range spans zero ({signed(gap['low'])} to {signed(gap['high'])}).",17,TEAL,True)
    text(s,45,430,870,35,"INR Brent log return  =  USD Brent log return  +  USD/INR log return",17,MUTED)

    s=slide(deck, "Dashboard • Lead-Lag Analysis", "The apparent daily leads depend on extreme dates",
            "Sources   /   lead_lag.csv, lead_lag_masked.csv and lead_lag_weekly.csv   /   Benjamini–Hochberg adjustment within each scan",
            """6:00–7:20   •   Test whether we have advance warning
Open Lead-Lag Analysis. Choose Nifty 500. The right half puts the driver first. The largest FX spike sits on the other side. It pairs equities with FX mapped to the next aligned session. That is particularly sensitive to mismatched clocks.
The daily search covered 20 lags in both directions, three drivers and two indices. I corrected across 240 comparisons and counted only the 120 where the driver came first. All eight surviving positive lags involved oil. In a sensitivity check I left the time grid intact and masked the returns on the 19 flagged dates. No positive daily leads remained. Those dates are genuine risk observations, so they stay in the main results.
The weekly check used a separate correction over 48 tests.""")
    text(s,45,129,875,51,"Global moves first   /   Number of leads meeting the 5% false discovery threshold",17,MUTED)
    for i, (val,den,label,small) in enumerate((
        (daily["positiveHits"],daily["positiveTests"],"Daily, all returns","1–20 sessions ahead"),
        (daily["maskedPositiveHits"],daily["positiveTests"],"Daily, sensitivity check",f"{daily['maskedDates']} flagged dates masked"),
        (weekly["positiveHits"],weekly["positiveTests"],"Weekly, all returns","1–4 weeks ahead"))):
        x=45+i*294
        rect(s,x,207,264,3,RED if not i else TEAL)
        text(s,x,224,268,69,f"{val} / {den}",40,RED if not i else TEAL,True)
        text(s,x,300,274,37,label,16,NAVY,True)
        text(s,x,337,270,27,small,14,MUTED)
    text(s,45,398,870,64,"The primary analysis retains extreme dates. The second pass tests how much the apparent leads depend on them.",18,NAVY,True)

    s=slide(deck,"Dashboard • Investment View","What happened after a sharp currency move?",
            "Source   /   weekly_shocks.csv   /   Mean simple Nifty 500 returns. The top tenth of USD/INR increases was defined retrospectively.",
            """7:20–8:45   •   Show the practical implication
In Investment View point to the sharp-move table. I defined sharp as the top tenth of weekly increases in each driver. This is a retrospective comparison. The approximate 0.79% boundary was learned from the full sample and must not be used as a live entry rule.
The Nifty 500 lost about one percent on average during those FX weeks. What matters to a committee acting afterwards is the next column. The next week averaged plus 0.20% against an all-week mean of plus 0.26%. Half the follow-up weeks were negative. A positive average does not imply a reliable rebound, and the difference from the unconditional mean is descriptive.
Compare INR Brent in the same table. Its largest increases did not correspond to the same average weekly loss.""")
    text(s,45,132,875,45,f"Mean Nifty 500 return around the {fx['n']} largest weekly USD/INR rises (about +{fx['thresholdPct']:.2f}% or more)",17,MUTED)
    rect(s,582,187,1.4,185,LINE)
    for i,(label,val,color) in enumerate((("Same week",fx["samePct"],RED), ("Following week",fx["nextPct"],TEAL), ("All weeks",fx["allPct"],MUTED))):
        y=199+i*61
        text(s,45,y-3,170,38,label,17,NAVY,True)
        length=abs(val)*268
        start=582-length if val<0 else 583
        rect(s,start,y,length,31,color)
        text(s,start-94 if val<0 else start+length+10,y-3,88,38,signed(val,2)+"%",17,color,True,"right" if val<0 else "left")
    text(s,45,401,870,60,f"The index fell in {fx['nextDownN']} of {fx['nextN']} following weeks. Neither another decline nor a rebound was assured.",19,TEAL,True)

    s=slide(deck,"Committee action","Use a sharp move to review portfolio risk",
            "Decision standard   /   Portfolio-specific stress losses, hedge costs and risk limits   /   Historical analysis through "+levels.index[-1].strftime("%d %b %Y"),
            """8:45–10:00   •   Close with the decision
Ask the risk team to stress a weaker rupee on its own and together with higher oil. For example, an illustrative 10% dollar oil increase and a 2% rise in USD/INR produce a 12.2% increase in rupee oil cost, before local taxes and logistics. This is a scenario, not a market forecast or an equity loss estimate.
Next, look through both index exposures to actual holdings, import costs and natural hedges. Compare the stressed loss with the agreed limit and the cost of reducing it. A breach deserves a portfolio-specific response. This sample alone does not set a hedge size.
Codex helped write the analysis and dashboard code, tests and committee materials. One useful check caught a timing mismatch. The corrected lag-zero chart now agrees with the daily heatmap. A trading strategy would need timestamped tradable quotes, an out-of-sample test and costs.
Stop at ten minutes and invite questions.""",True)
    for i,(title,body) in enumerate((
        ("Run two scenarios", "Stress a weaker rupee alone, then combine it with higher oil. A 10% oil rise and 2% USD/INR rise imply 12.2% dearer INR Brent."),
        ("Inspect the holdings", "Check import exposure, foreign revenue and existing hedges across both portfolios. Index averages can hide these differences."),
        ("Apply the risk limit", "Compare the stressed loss with the portfolio mandate. Price the protection before choosing a hedge or rebalance."))):
        y=145+i*95
        text(s,45,y,59,55,f"0{i+1}",24,MINT,True)
        text(s,107,y,229,55,title,17,WHITE,True)
        text(s,338,y-6,575,71,body,16,"D8E6ED")
        if i<2:
            rect(s,45,y+75,870,0.8,"436079")
    text(s,45,426,870,39,"The example describes an oil cost scenario. Equity losses require portfolio data.",15,AMBER,True)
    path=ROOT/"deliverables/committee_presentation.pptx"
    path.parent.mkdir(exist_ok=True)
    deck.save(path)
    print(f"Wrote {len(deck.slides)} slides with notes to {path.name}")


if __name__ == "__main__":
    main()
