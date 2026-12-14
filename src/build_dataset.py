"""Build historical levels and a source audit from dated official exports."""

import argparse
from bisect import bisect_left
import csv
from datetime import date, datetime, time, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
START = date(2016, 4, 1)
FRED = "https://fred.stlouisfed.org"
NSE = "https://www.niftyindices.com/reports/historical-data"
SOURCES = {
    "brent_usd": ("DCOILBRENTEU", "EIA Europe Brent Spot Price FOB via FRED", FRED + "/series/DCOILBRENTEU", "Source date; assessment time unverified", "USD/barrel"),
    "usd_inr": ("DEXINUS", "Federal Reserve H.10 via FRED", FRED + "/series/DEXINUS", "New York noon; 21:30 or 22:30 IST; weekly publication delay", "INR/USD"),
    "nifty_50": ("NIFTY 50", "NSE Indices Historical Data", NSE, "Regular equity close 15:30 IST", "index points"),
    "nifty_500": ("NIFTY 500", "NSE Indices Historical Data", NSE, "Regular equity close 15:30 IST", "index points"),
}
GLOBAL_FIELDS = ("brent_usd", "usd_inr")


def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d-%b-%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported observation date: {value!r}")


def read_series(path, field):
    series_id = SOURCES[field][0]
    values = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for source_row in reader:
            row = {key.strip().lower(): value for key, value in source_row.items() if key}
            index_name = row.get("index name", row.get("index"))
            if index_name and index_name.strip().casefold() != series_id.casefold():
                raise ValueError(f"{path.name}: unexpected index {index_name!r}")
            day = parse_date(row.get("observation_date") or row.get("date") or row.get("index date") or "")
            raw_value = row.get(series_id.lower()) if field in GLOBAL_FIELDS else row.get("close") or row.get("closing index value")
            if raw_value is None:
                raise ValueError(f"{path.name}: missing expected value column for {series_id}")
            if raw_value.strip() in ("", ".", "-", "NA", "N/A"):
                continue
            value = float(raw_value.replace(",", ""))
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{path.name}: invalid level for {day}: {value}")
            if day in values and values[day] != value:
                raise ValueError(f"{path.name}: conflicting observations for {day}")
            values[day] = value
    if not values:
        raise ValueError(f"No valid observations in {path}")
    return values


def read_nifty_response(path, field):
    expected_index = SOURCES[field][0]
    values = {}
    with path.open(encoding="utf-8-sig") as handle:
        rows = json.load(handle)
    for row in rows:
        if row["INDEX_NAME"].strip().casefold() != expected_index.casefold():
            raise ValueError(f"{path.name}: unexpected index {row['INDEX_NAME']!r}")
        day = parse_date(row["HistoricalDate"])
        value = float(row["CLOSE"].replace(",", ""))
        if not math.isfinite(value) or value <= 0 or (day in values and values[day] != value):
            raise ValueError(f"{path.name}: invalid or conflicting close for {day}")
        values[day] = value
    if not values:
        raise ValueError(f"No valid observations in {path}")
    return values


def read_eia_workbook(path):
    import xlrd

    workbook = xlrd.open_workbook(path)
    sheet = workbook.sheet_by_name("Data 1")
    if not any("Europe Brent Spot Price FOB" in str(value) for value in sheet.row_values(2)):
        raise ValueError(f"{path.name}: unrecognized Brent worksheet")
    values = {}
    for index in range(3, sheet.nrows):
        date_cell, price_cell = sheet.row(index)[:2]
        if date_cell.ctype != xlrd.XL_CELL_DATE or price_cell.ctype != xlrd.XL_CELL_NUMBER:
            continue
        day = xlrd.xldate_as_datetime(date_cell.value, workbook.datemode).date()
        value = price_cell.value
        if not math.isfinite(value) or value <= 0 or day in values:
            raise ValueError(f"{path.name}: invalid or duplicate Brent observation for {day}")
        values[day] = value
    if not values:
        raise ValueError(f"No valid observations in {path}")
    return values


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        writer.writerows(rows)


def flag_source_changes(values):
    """Map raw observation dates to the changes that exceed eight scaled MADs."""
    days = sorted(values)
    changes = {
        current: math.log(values[current] / values[previous])
        for previous, current in zip(days, days[1:])
    }
    if not changes:
        return {}
    center = median(changes.values())
    mad = median(abs(change - center) for change in changes.values())
    if mad == 0:
        return {}
    return {
        day: (previous, values[previous], values[day], changes[day], (changes[day] - center) / (1.4826 * mad))
        for previous, day in zip(days, days[1:])
        if abs(changes[day] - center) > 8 * 1.4826 * mad
    }


def manifest_row(field, path, days, retrieval_date):
    """Separate the human-readable source page from the download endpoint."""
    series_id, source, page_url, timing, unit = SOURCES[field]
    if path.suffix == ".xls":
        series_id = "RBRTE"
        source = "U.S. EIA Europe Brent Spot Price FOB"
        page_url = "https://www.eia.gov/dnav/pet/hist/rbrteD.htm"
        url = "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls"
        method = "EIA Excel workbook (.xls), Data 1 worksheet"
    elif path.suffix == ".json":
        url = "https://www.niftyindices.com/BackPage/getHistoricaldatatabletoString"
        method = "NSE Indices historical report (POST, JSON response)"
    elif field in GLOBAL_FIELDS:
        url = f"{FRED}/graph/fredgraph.csv?id={series_id}&cosd=2016-03-01"
        method = "FRED CSV export"
    else:
        url = page_url
        method = "NSE Indices historical report (CSV export)"
    return (
        series_id, source, url, days[0], days[-1], retrieval_date, timing, unit,
        path.relative_to(ROOT).as_posix(), method, page_url, sha256(path.read_bytes()).hexdigest(),
    )


def build(retrieval_date):
    ist = ZoneInfo("Asia/Kolkata")
    paths = {
        field: DATA / "raw" / f"{source[0].replace(' ', '_')}_{retrieval_date}.csv"
        for field, source in SOURCES.items()
    }
    if not paths["brent_usd"].exists():
        paths["brent_usd"] = DATA / "raw" / f"RBRTEd_{retrieval_date}.xls"
    raw = {}
    for field, path in paths.items():
        if field == "brent_usd" and path.suffix == ".xls":
            raw[field] = read_eia_workbook(path)
        elif field not in GLOBAL_FIELDS and not path.exists():
            paths[field] = path.with_suffix(".json")
            raw[field] = read_nifty_response(paths[field], field)
        else:
            raw[field] = read_series(path, field)
    days_by_field = {field: sorted(values) for field, values in raw.items()}
    common = set.intersection(*(set(values) for values in raw.values()))
    days = sorted(day for day in common if day >= START)
    if not days or days[0] >= date(2016, 5, 1):
        raise ValueError("Official inputs do not cover the requested April 2016 start")
    outliers = {field: flag_source_changes(values) for field, values in raw.items()}
    cleaning = []
    for day in sorted(set.union(*(set(values) for values in raw.values())) - common):
        if day >= START:
            missing = [field for field, values in raw.items() if day not in values]
            reason = "Outside latest common endpoint" if day > days[-1] else "No valid observation on candidate date"
            cleaning.append((day, "dropped", ", ".join(missing), reason))

    compiled = []
    selected_flags = {}
    for day in days:
        prior = {}
        for field in GLOBAL_FIELDS:
            available = days_by_field[field]
            position = bisect_left(available, day) - 1
            if position < 0:
                raise ValueError(f"No earlier {field} observation for {day}; extend raw coverage")
            previous = available[position]
            prior[field] = previous
            if previous != day - timedelta(days=1):
                cleaning.append((day, "prior-date fallback", field, f"Previous calendar date unavailable; used {previous}"))
        brent_day, fx_day = (prior[field] for field in GLOBAL_FIELDS)
        brent = raw["brent_usd"][brent_day]
        fx = raw["usd_inr"][fx_day]
        selected = {"brent_usd": brent_day, "usd_inr": fx_day, "nifty_50": day, "nifty_500": day}
        flags = [field for field, source_day in selected.items() if source_day in outliers[field]]
        for field in flags:
            selected_flags[field, selected[field]] = day
        compiled.append((
            day, datetime.combine(day, time(15, 30), ist).isoformat(),
            brent_day, fx_day, brent, fx, brent * fx,
            raw["nifty_50"][day], raw["nifty_500"][day], "|".join(flags),
            raw["brent_usd"][day], raw["usd_inr"][day],
            raw["brent_usd"][day] * raw["usd_inr"][day],
        ))

    brent_source = "EIA RBRTE workbook" if paths["brent_usd"].suffix == ".xls" else "FRED DCOILBRENTEU"
    dictionary = [
        ("date_ist", "All four source calendars", "ISO date", "Common source observation date used as the Indian session date"),
        ("nifty_close_ist", "NSE regular session convention", "ISO datetime +05:30", "Regular 15:30 IST close convention. The source exports omit special-session clock times."),
        ("brent_source_date", brent_source, "source calendar date", "Latest source date strictly earlier than date_ist"),
        ("fx_source_date", "DEXINUS", "source calendar date", "Latest source date strictly earlier than date_ist"),
        ("brent_usd", brent_source, "USD/barrel", "Official level on brent_source_date"),
        ("usd_inr", "DEXINUS", "INR/USD", "Official level on fx_source_date"),
        ("brent_inr", "Derived", "INR/barrel", "brent_usd multiplied by usd_inr"),
        ("nifty_50", "NSE Indices NIFTY 50", "index points", "Price index close on date_ist"),
        ("nifty_500", "NSE Indices NIFTY 500", "index points", "Price index close on date_ist"),
        ("outlier_fields", "Derived from raw series", "field names", "Pipe-delimited inputs retained when the raw log change is over 8 scaled MADs from its median. See flagged_observations.csv."),
        ("same_date_brent_usd", brent_source, "USD/barrel", "Level on date_ist for timing comparison only"),
        ("same_date_usd_inr", "DEXINUS", "INR/USD", "Level on date_ist for timing comparison only"),
        ("same_date_brent_inr", "Derived", "INR/barrel", "Product of the same-date Brent and FX levels for timing comparison only"),
    ]
    write_csv(DATA / "compiled" / "daily_levels.csv", [field[0] for field in dictionary], compiled)
    write_csv(DATA / "data_dictionary.csv", ("field", "source", "unit", "derivation"), dictionary)
    write_csv(DATA / "cleaning_log.csv", ("date_ist", "action", "series", "reason"), sorted(cleaning))
    # Keep flags on raw observations even if a calendar mismatch skips them.
    write_csv(
        DATA / "flagged_observations.csv",
        ("source_date", "field", "previous_source_date", "previous_level", "level",
         "raw_log_return", "robust_z", "aligned_date_ist"),
        sorted(
            (day, field, *details, selected_flags.get((field, day)))
            for field, changes in outliers.items()
            for day, details in changes.items()
            if day >= START or (field, day) in selected_flags
        ),
    )
    write_csv(
        DATA / "source_manifest.csv",
        ("series_id", "source", "url", "date_start", "date_end", "retrieval_date_ist",
         "timestamp_convention", "unit", "raw_file", "access_method", "page_url", "raw_file_sha256"),
        (manifest_row(field, path, days_by_field[field], retrieval_date) for field, path in paths.items()),
    )
    print(f"{len(compiled)} rows, {days[0]} through {days[-1]} IST")
    print(f"{sum(row[1] == 'dropped' for row in cleaning)} dropped dates")
    print(f"{sum(row[1] == 'prior-date fallback' for row in cleaning)} prior-date fallbacks")
    print(f"{sum(bool(row[9]) for row in compiled)} rows flagged for outlier review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval-date", type=date.fromisoformat, required=True)
    build(parser.parse_args().retrieval_date)
