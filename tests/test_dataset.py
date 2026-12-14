"""Audit the submitted 13 Dec 2026 snapshot against its four local raw files."""

from bisect import bisect_left
import csv
from datetime import date, datetime
from hashlib import sha256
import json
from math import log
from pathlib import Path
from statistics import median
import unittest

import xlrd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
START = "2016-04-01"
SOURCE_DATES = {"brent_usd": "brent_source_date", "usd_inr": "fx_source_date"}


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


class DatasetAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = records(DATA / "compiled/daily_levels.csv")
        cls.manifest = {row["series_id"]: row for row in records(DATA / "source_manifest.csv")}
        paths = {name: ROOT / row["raw_file"] for name, row in cls.manifest.items()}
        # Read the provider formats independently of the pipeline's parsers.
        book = xlrd.open_workbook(paths["RBRTE"])
        sheet = book.sheet_by_name("Data 1")
        cls.raw = {
            "brent_usd": {
                xlrd.xldate_as_datetime(sheet.cell_value(i, 0), book.datemode).date().isoformat():
                sheet.cell_value(i, 1)
                for i in range(3, sheet.nrows) if sheet.cell_type(i, 1) == xlrd.XL_CELL_NUMBER
            },
            "usd_inr": {
                r["observation_date"]: float(r["DEXINUS"])
                for r in records(paths["DEXINUS"]) if r["DEXINUS"]
            },
        }
        for name in ("NIFTY 50", "NIFTY 500"):
            rows = json.loads(paths[name].read_text(encoding="utf-8-sig"))
            cls.raw[name.lower().replace(" ", "_")] = {
                datetime.strptime(r["HistoricalDate"], "%d %b %Y").date().isoformat(): float(r["CLOSE"])
                for r in rows if r["INDEX_NAME"].upper() == name
            }

    def test_provenance(self):
        formats = {
            "RBRTE": ("RBRTEd.xls", "Excel", "eia.gov"),
            "DEXINUS": ("fredgraph.csv?id=DEXINUS", "CSV", "fred.stlouisfed.org"),
            "NIFTY 50": ("getHistoricaldatatabletoString", "JSON", "niftyindices.com"),
            "NIFTY 500": ("getHistoricaldatatabletoString", "JSON", "niftyindices.com"),
        }
        self.assertEqual(self.manifest.keys(), formats.keys())
        for name, (endpoint, kind, host) in formats.items():
            row = self.manifest[name]
            self.assertIn(endpoint, row["url"])
            self.assertIn(kind, row["access_method"])
            self.assertIn(host, row["page_url"])
            self.assertEqual(sha256((ROOT / row["raw_file"]).read_bytes()).hexdigest(), row["raw_file_sha256"])
        dictionary = records(DATA / "data_dictionary.csv")
        self.assertEqual([d["field"] for d in dictionary], list(self.levels[0]))
        self.assertTrue(all(all(d.values()) for d in dictionary))

    def test_calendar_and_levels(self):
        calendars = [set(series) for series in self.raw.values()]
        common = sorted(d for d in set.intersection(*calendars) if d >= START)
        self.assertEqual((len(common), common[0], common[-1]), (2491, START, "2026-12-04"))
        self.assertEqual([r["date_ist"] for r in self.levels], common)
        missing = {d for d in set.union(*calendars) if d >= START} - set(common)
        log_rows = records(DATA / "cleaning_log.csv")
        self.assertCountEqual([r["date_ist"] for r in log_rows if r["action"] == "dropped"], missing)
        fallback = []
        for field, values in self.raw.items():
            dates = sorted(values)
            for row in self.levels:
                session = row["date_ist"]
                src = session
                if field in SOURCE_DATES:
                    src = dates[bisect_left(dates, session) - 1]
                    self.assertLess(src, session)
                    self.assertEqual(row[SOURCE_DATES[field]], src)
                    self.assertEqual(float(row["same_date_" + field]), values[session])
                    if (date.fromisoformat(session) - date.fromisoformat(src)).days > 1:
                        fallback.append((session, field, src))
                self.assertEqual(float(row[field]), values[src])
        logged = [(r["date_ist"], r["series"], r["reason"][-10:]) for r in log_rows if r["action"] == "prior-date fallback"]
        self.assertCountEqual(logged, fallback)
        for row in self.levels:
            for prefix in ("", "same_date_"):
                converted = float(row[prefix + "brent_usd"]) * float(row[prefix + "usd_inr"])
                self.assertEqual(float(row[prefix + "brent_inr"]), converted)

    def test_extreme_changes(self):
        flags = records(DATA / "flagged_observations.csv")
        expected = []
        linked = []
        for field, prices in self.raw.items():
            dates = sorted(prices)
            changes = [log(prices[d]) - log(prices[p]) for p, d in zip(dates, dates[1:])]
            center = median(changes)
            scale = 1.4826 * median(abs(c - center) for c in changes)
            selected = {r[SOURCE_DATES.get(field, "date_ist")]: r["date_ist"] for r in self.levels}
            for prior, day, change in zip(dates, dates[1:], changes):
                score = (change - center) / scale
                if day < START or abs(score) <= 8:
                    continue
                expected.append((field, day))
                flag = next(r for r in flags if (r["field"], r["source_date"]) == (field, day))
                self.assertEqual(flag["previous_source_date"], prior)
                self.assertEqual(float(flag["previous_level"]), prices[prior])
                self.assertEqual(float(flag["level"]), prices[day])
                self.assertAlmostEqual(float(flag["raw_log_return"]), change)
                self.assertAlmostEqual(float(flag["robust_z"]), score)
                self.assertEqual(flag["aligned_date_ist"], selected.get(day, ""))
                if day in selected:
                    linked.append((selected[day], field))
        self.assertCountEqual([(r["field"], r["source_date"]) for r in flags], expected)
        self.assertCountEqual([(r["date_ist"], f) for r in self.levels for f in r["outlier_fields"].split("|") if f], linked)


if __name__ == "__main__":
    unittest.main()
