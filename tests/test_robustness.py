"""Independent checks of the timing, bootstrap and shock results on the frozen sample."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from src import analyze, robustness


class RobustnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = analyze.load_levels()
        daily = analyze.return_series(cls.levels, None)
        weekly = analyze.return_series(cls.levels, "W-FRI")
        with TemporaryDirectory() as directory, patch.object(robustness, "OUTPUT", Path(directory)):
            cls.summary = robustness.run_checks(
                cls.levels, {"Daily": daily, "Weekly": weekly}, analyze.lead_lag(daily)
            )
            json.dumps(cls.summary, allow_nan=False)
            cls.tables = {p.stem: pd.read_csv(p) for p in Path(directory).glob("*.csv")}
        # Independently use simple changes between successive last common sessions.
        endpoints = cls.levels[list(analyze.ASSETS)].resample("W-FRI").last()
        cls.pct = endpoints.pct_change(fill_method=None).iloc[1:] * 100
        cls.weekly = np.log1p(cls.pct / 100)

    def test_weekly_lags(self):
        table = self.tables["lead_lag_weekly"]
        tested = table.loc[table.lag.ne(0)]
        self.assertEqual(len(tested), 48)
        np.testing.assert_allclose(tested.q, false_discovery_control(tested.p), atol=1e-12)
        self.assertTrue(table.loc[table.lag.eq(0), "q"].isna().all())
        stats = self.summary["weekly"]
        expected = np.corrcoef(self.weekly.usd_inr.iloc[:-1], self.weekly.nifty_500.iloc[1:])[0, 1]
        self.assertAlmostEqual(stats["fxNext"], expected)
        self.assertEqual((stats["fxNextN"], stats["positiveHits"], stats["positiveTests"]), (556, 0, 24))

    def test_mask_preserves_lag_distance(self):
        stats = self.summary["daily"]
        self.assertEqual((stats["maskedDates"], stats["positiveHits"], stats["maskedPositiveHits"]), (19, 8, 0))
        table = self.tables["lead_lag_masked"]
        row = table.query("x == 'brent_inr' and y == 'nifty_500' and lag == 13").iloc[0]
        daily = np.log(self.levels[["brent_inr", "nifty_500"]]).diff()
        keep = self.levels.outlier_fields.isna().to_numpy()
        valid = keep[:-13] & keep[13:] & daily.brent_inr.notna().to_numpy()[:-13]
        self.assertEqual(row.n, valid.sum())
        self.assertAlmostEqual(row.r, np.corrcoef(
            daily.brent_inr.to_numpy()[:-13][valid], daily.nifty_500.to_numpy()[13:][valid]
        )[0, 1])

    def test_paired_comparisons(self):
        matrix = self.weekly.corr()
        usd = matrix.loc["brent_usd", "nifty_500"]
        inr = matrix.loc["brent_inr", "nifty_500"]
        intervals = self.tables["weekly_intervals"].set_index("metric")
        self.assertAlmostEqual(intervals.loc["gap", "r"], abs(inr) - abs(usd))
        self.assertAlmostEqual(intervals.loc["indexDiff", "r"], inr - matrix.loc["brent_inr", "nifty_50"])
        np.testing.assert_allclose(
            intervals.loc[["usd", "inr", "gap", "indexDiff"], ["low", "high"]],
            [[-0.121623, 0.334134], [-0.153327, 0.303738], [-0.041658, 0.038689], [-0.023973, 0.019157]],
            atol=1e-6,
        )

    def test_shocks_use_immediately_following_week(self):
        self.assertEqual(len(self.tables["weekly_shocks"]), 6)
        for driver, indices in self.summary["shocks"].items():
            values = self.pct[driver].to_numpy()
            hits = np.flatnonzero(values >= np.percentile(values, 90))
            next_rows = hits[hits + 1 < len(values)] + 1
            for index, row in indices.items():
                equity = self.pct[index].to_numpy()
                self.assertEqual((row["n"], row["nextN"]), (len(hits), len(next_rows)))
                self.assertAlmostEqual(row["samePct"], equity[hits].mean())
                self.assertAlmostEqual(row["nextPct"], equity[next_rows].mean())
                self.assertEqual(row["nextDownN"], (equity[next_rows] < 0).sum())
                self.assertAlmostEqual(row["allPct"], equity.mean())


if __name__ == "__main__":
    unittest.main()
