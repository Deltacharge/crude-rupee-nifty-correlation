"""Independent checks on CSV exports, web values and the submitted documents."""

import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd
import pymupdf
from pptx import Presentation
from scipy.stats import false_discovery_control

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "data/analysis"
ASSETS = ["brent_usd", "usd_inr", "brent_inr", "nifty_50", "nifty_500"]


def web(name):
    return json.loads((ROOT / f"web/public/data/{name}.json").read_text(encoding="utf-8"))["data"]


class ExportChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = pd.read_csv(ROOT / "data/compiled/daily_levels.csv", parse_dates=["date_ist"],
                                 index_col="date_ist", float_precision="round_trip")
        levels = cls.levels[ASSETS]
        cls.returns = {"Daily": np.log(levels / levels.shift()).dropna()}
        for name, freq in (("Weekly", "W-FRI"), ("Monthly", "ME"), ("Annual", "YE")):
            ends = levels.resample(freq).last().loc[:levels.index[-1]]
            cls.returns[name] = np.log(ends / ends.shift()).dropna()

    def test_four_matrices(self):
        matrix = pd.read_csv(TABLES / "correlations.csv")
        self.assertEqual(len(matrix), 40)
        dashboard = web("correlations")["full"]
        for name, returns in self.returns.items():
            expected = returns.corr()
            for item in matrix.loc[matrix.frequency == name].itertuples():
                self.assertAlmostEqual(item.r, expected.loc[item.x, item.y], places=10)
                self.assertEqual(item.n, len(returns))
            for item in dashboard[name]["cells"]:
                self.assertAlmostEqual(item["r"], expected.loc[item["x"], item["y"]], places=10)

    def test_betas_lags_and_returns(self):
        for name, df in self.returns.items():
            np.testing.assert_allclose(df.brent_usd + df.usd_inr, df.brent_inr, atol=1e-12)
        daily = self.returns["Daily"]
        for fit in pd.read_csv(TABLES / "betas.csv").itertuples():
            np.testing.assert_allclose(np.polyfit(daily[fit.x], daily[fit.y], 1),
                                       [fit.beta, fit.intercept], atol=1e-12)
        lag = pd.read_csv(TABLES / "lead_lag.csv")
        tests = lag.loc[lag.lag != 0]
        np.testing.assert_allclose(tests.q, false_discovery_control(tests.p), atol=1e-12)
        for item in lag.itertuples():
            expected = daily[item.x].shift(item.lag).corr(daily[item.y])
            self.assertAlmostEqual(item.r, expected, places=10)

    def test_delay(self):
        rows = pd.read_csv(TABLES / "returns_shifted_fx_daily.csv")
        days = self.levels.index.to_list()
        anchors = {d: k for k, d in enumerate(days)}
        import bisect
        expected = []
        for source in pd.to_datetime(self.levels.fx_source_date):
            anchor = bisect.bisect_right(days, source) - 1
            expected.append(days[anchor-5].date().isoformat() if anchor >= 5 else "")
        self.assertEqual(rows.fx_shift_row_ist.fillna("").tolist(), expected)
        delayed = pd.Series([self.levels.usd_inr.iloc[anchors[pd.Timestamp(d)]] if d else np.nan for d in expected])
        np.testing.assert_allclose(np.log(delayed / delayed.shift()), rows.usd_inr, atol=1e-12, equal_nan=True)

    def test_rolling_and_ytd(self):
        latest = web("latest")
        daily = self.returns["Daily"]
        cutoff = daily.index[-1] - pd.DateOffset(years=10)
        summary = pd.read_csv(TABLES / "rolling_kpi.csv").set_index(["x", "y"])
        for row in latest["rollingSummary"]:
            x, y = row["x"], row["y"]
            windows = np.lib.stride_tricks.sliding_window_view(daily[[x, y]].to_numpy(), 60, axis=0)
            r = np.array([np.corrcoef(pair)[0, 1] for pair in windows])
            tail = r[daily.index[59:] > cutoff]
            self.assertEqual(row["n_windows"], len(tail))
            self.assertAlmostEqual(row["latest_r"], tail[-1], places=10)
            self.assertAlmostEqual(row["average_r"], tail.mean(), places=10)
            self.assertAlmostEqual(summary.loc[(x, y), "average_r"], tail.mean(), places=10)
        for row in latest["levels"]:
            asset = self.levels[row["asset"]]
            base = asset.loc[asset.index.year < asset.index[-1].year].iloc[-1]
            self.assertAlmostEqual((asset.iloc[-1]/base-1)*100, row["ytd_pct"])

    def test_ai_note_spreadsheet_check(self):
        # The sheet has one header and one initial row without a prior endpoint.
        weekly = pd.read_csv(TABLES / "returns_primary_weekly.csv")
        self.assertEqual(list(weekly.columns[[2, 5]]), ["usd_inr", "nifty_500"])
        self.assertEqual(len(weekly), 558)
        self.assertTrue(weekly.partial.iloc[0] and not weekly.partial.iloc[1:].any())
        with pymupdf.open(ROOT / "deliverables/ai_usage_note.pdf") as note:
            self.assertEqual(note.page_count, 1)
            text = note[0].get_text().replace("−", "-")
        fx, equity = weekly.usd_inr.iloc[1:].to_numpy(), weekly.nifty_500.iloc[1:].to_numpy()
        for offset in (0, 1):
            pairs = len(fx) - offset
            result = np.corrcoef(fx[:pairs], equity[offset:])[0, 1]
            self.assertIn(f"=CORREL(C3:C{559-offset},F{3+offset}:F559)", text)
            self.assertIn(f"{result:.3f} across {pairs} pairs", text)

    def test_documents(self):
        with pymupdf.open(ROOT / "deliverables/insight_brief.pdf") as brief:
            self.assertEqual(brief.page_count, 1)
            content = brief[0].get_text()
            for figure in ("-1.04%", "+0.20%", "-0.327", "+0.082"):
                self.assertIn(figure, content)
        deck = Presentation(ROOT / "deliverables/committee_presentation.pptx")
        self.assertEqual(len(deck.slides), 8)
        self.assertTrue(all(s.has_notes_slide and len(s.notes_slide.notes_text_frame.text) > 250 for s in deck.slides))
        self.assertIn("10:00", deck.slides[-1].notes_slide.notes_text_frame.text)


if __name__ == "__main__":
    unittest.main()
