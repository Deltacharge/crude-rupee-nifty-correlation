import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";

const directory = new URL("../public/data/", import.meta.url);
const expected = ["betas", "correlations", "events", "latest", "leadlag", "meta", "regimes", "rolling"];
const files = readdirSync(directory).filter((name) => name.endsWith(".json")).sort();
assert.deepEqual(files, expected.map((name) => `${name}.json`));
const date = /^\d{4}-\d{2}-\d{2}$/;
function checkScope(item, name) {
  assert.ok(Number.isInteger(item.n) && item.n >= 0, `${name}: sample size`);
  assert.ok(date.test(item.range.start) && date.test(item.range.end), `${name}: coverage dates`);
  assert.ok(item.range.start <= item.range.end, `${name}: chronological range`);
}
const docs = Object.fromEntries(files.map((name) => {
  const doc = JSON.parse(readFileSync(new URL(name, directory), "utf8"));
  checkScope(doc, name);
  assert.match(doc.generatedAt, /T\d{2}:\d{2}:\d{2}\+05:30$/);
  assert.ok(Number.isFinite(Date.parse(doc.generatedAt)));
  return [name.slice(0, -5), doc];
}));
assert.equal(new Set(Object.values(docs).map((doc) => doc.generatedAt)).size, 1);
const { meta, latest, correlations, rolling, leadlag, regimes, betas, events } = docs;
const groups = ["Crude rising", "Crude falling", "Rupee weakening", "Rupee strengthening", "High volatility", "Low volatility"];
const validCorrelation = (r) => Number.isFinite(r) && Math.abs(r) <= 1;
for (const period of meta.data.ranges) {
  const matrices = correlations.data[period.id];
  assert.deepEqual(Object.keys(matrices).sort(), ["Annual", "Daily", "Monthly", "Weekly"]);
  for (const [frequency, matrix] of Object.entries(correlations.data[period.id])) {
    checkScope(matrix, `${period.id}/${frequency}`);
    assert.equal(matrix.cells.length, 25);
    assert.ok(matrix.cells.every((cell) => cell.n === matrix.n &&
      (matrix.n < 3 && cell.x !== cell.y ? cell.r === null : validCorrelation(cell.r))));
  }
  for (const doc of [rolling, leadlag, regimes, betas]) checkScope(doc.data[period.id], period.id);
  const lags = leadlag.data[period.id];
  for (const [equity, series] of [["nifty_50", lags], ["nifty_500", lags.broad]]) {
    assert.equal(series.rows.length, 82);
    for (const x of ["brent_inr", "usd_inr"]) {
      const rows = series.rows.filter((row) => row.x === x);
      assert.deepEqual(rows.map((row) => row.lag), Array.from({length: 41}, (_, i) => i - 20));
      assert.ok(rows.every((row) => row.y === equity && row.n === matrices.Daily.n - Math.abs(row.lag) && validCorrelation(row.r)));
      const zero = rows.find((row) => row.lag === 0);
      const aligned = matrices.Daily.cells.find((cell) => cell.x === x && cell.y === equity);
      assert.equal(zero.q, null);
      assert.ok(Math.abs(zero.r - aligned.r) < 1e-9, "Lag zero must reproduce the aligned daily heatmap");
    }
    const largest = series.rows.filter((row) => row.lag !== 0).sort((a, b) => Math.abs(b.r) - Math.abs(a.r))[0];
    assert.deepEqual(series.peak, Number.isFinite(largest.q) && largest.q < 0.05 ? largest : null);
  }
  const regimeRows = regimes.data[period.id].rows;
  assert.equal(regimeRows.length, groups.length * 2);
  for (const regime of groups) {
    const pair = regimeRows.filter((row) => row.regime === regime && row.x === "brent_inr");
    assert.deepEqual(pair.map((row) => row.y).sort(), ["nifty_50", "nifty_500"]);
    assert.equal(pair[0].n, pair[1].n);
    assert.ok(pair.every((row) => validCorrelation(row.r)));
  }
  const roll = rolling.data[period.id];
  for (const asset of ["brent_usd", "brent_inr"]) {
    const rows = roll.rows.filter((row) => row.x === asset);
    assert.equal(rows.length, roll.n);
    assert.ok(rows.every((r) => r.window === 60 && r.y === "nifty_500" && validCorrelation(r.r) &&
      r.date_ist >= period.start && r.date_ist <= period.end));
  }
}
for (const day of [latest.data.brentDate, latest.data.fxDate]) {
  assert.match(day, date);
  assert.ok(day < latest.range.end);
}
assert.ok(meta.data.sources.every((s) => s.page_url.startsWith("https://")));
assert.ok(meta.data.lagSensitivity.length > 0);
assert.equal(latest.data.spark.length, latest.n);
assert.deepEqual(latest.data.levels.map((item) => item.asset).sort(), ["brent_inr", "brent_usd", "nifty_50", "nifty_500", "usd_inr"]);
assert.ok(latest.data.levels.every((item) => Number.isFinite(item.ytd_pct) && item.latest === latest.data.spark.at(-1)[item.asset]));
assert.equal(latest.data.rollingSummary.length, 6);
assert.ok(latest.data.rollingSummary.every((row) => row.n === 60 && row.n_windows > 0 &&
  Number.isFinite(row.latest_r) && Number.isFinite(row.average_r)));
assert.equal(meta.data.timingCases.length, 3);
assert.ok(meta.data.timingCases.every((row) => Number.isFinite(row.r) && row.n > 0));
assert.equal(events.data.length, events.n);
assert.ok(events.data.every((item) => item.primary_source_url.startsWith("https://") && date.test(item.verified_on_ist)));
const headline = meta.data.headline.full;
const weekly = correlations.data.full.Weekly;
for (const currency of ["usd", "inr"]) {
  const cell = weekly.cells.find((item) => item.x === `brent_${currency}` && item.y === "nifty_500");
  assert.ok(Math.abs(cell.r - headline[currency]) < 1e-9);
  assert.equal(cell.n, headline.n);
}
assert.equal(weekly.n, headline.n);
for (const asset of ["usd_inr", "brent_inr"]) {
  const cell = weekly.cells.find((item) => item.x === asset && item.y === "nifty_500");
  const signed = (cell.r >= 0 ? "+" : "") + cell.r.toFixed(2);
  assert.ok(meta.data.heading.includes(signed), `Headline must include ${asset} weekly r of ${signed}`);
}
const component = readFileSync(new URL("../src/main.tsx", import.meta.url), "utf8");
assert.match(component, /data-testid="headline">\{meta\.heading\}/);
assert.match(component, /fmt\.format\(meta\.headline\.full\.n\)/);
assert.match(component, /data\.correlations\.full\.Weekly\.cells\.find.*"usd_inr".*"nifty_500"/);
for (const item of latest.data.levels) assert.ok(component.includes(`id: "${item.asset}"`));
assert.ok(!component.includes(meta.data.heading), "Component must render the exported headline");
for (const display of [meta.data.heading, ...meta.data.takeaways, meta.data.recommendation, meta.data.limits, meta.data.robustness]) {
  assert.doesNotMatch(display, /\b(?:buy|sell|signal to trade)\b/i);
}
console.log(`Verified ${files.length} JSON exports, IST timestamps, aligned levels and lags, six regimes, rolling windows, verified events, adjusted peaks and headline bindings.`);

const { weekly: leads, shocks, intervals } = meta.data.headline.checks;
assert.equal(leads.fxNextN, weekly.n - 1);
assert.ok(validCorrelation(leads.fxNext));
for (const driver of ["usd_inr", "brent_inr", "brent_usd"]) {
  for (const equity of ["nifty_50", "nifty_500"]) {
    const group = shocks[driver][equity];
    assert.equal(group.allN, weekly.n);
    assert.ok(group.nextN <= group.n && group.n <= group.allN);
    assert.ok(group.nextDownN <= group.nextN);
    assert.ok([group.samePct, group.nextPct, group.thresholdPct, group.allPct].every(Number.isFinite));
  }
}
assert.ok(Math.abs(intervals.gap.r - headline.gap) < 1e-9);
