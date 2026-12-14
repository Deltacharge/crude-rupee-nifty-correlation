import { useEffect, useState, type CSSProperties } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity, ArrowDownRight, ArrowUpRight, BarChart3, CalendarDays, ChevronDown, CircleCheck,
  Clock3, Database, Grid2X2, House, IndianRupee, Landmark, Lightbulb, Menu, Target, X,
} from "lucide-react";
import { Heatmap, LeadChart, Panel, RegimeChart, RollingChart, Sparkline, TimingChart } from "./charts";
import { coefficient, count, date, fmt, labels, loadDashboard, palette, type Asset, type Dashboard, type Frequency } from "./data";
import "./styles.css";

const pages = [
  { id: "overview", title: "Overview", icon: House },
  { id: "correlation", title: "Correlation Lab", icon: Grid2X2 },
  { id: "dynamics", title: "Market Dynamics", icon: Activity },
  { id: "lead-lag", title: "Lead-Lag Analysis", icon: Clock3 },
  { id: "investment", title: "Investment View", icon: Lightbulb },
  { id: "methodology", title: "Data & Methodology", icon: Database },
] as const;
const kpis = [
  { id: "brent_usd", label: "Brent (USD)", icon: Database, prefix: "$", suffix: "/bbl" },
  { id: "brent_inr", label: "Brent (INR)", icon: Database, prefix: "₹", suffix: "/bbl" },
  { id: "usd_inr", label: "USD/INR", icon: IndianRupee, prefix: "₹", suffix: "/USD" },
  { id: "nifty_50", label: "Nifty 50", icon: Activity, prefix: "", suffix: "pts" },
  { id: "nifty_500", label: "Nifty 500", icon: Landmark, prefix: "", suffix: "pts" },
] as const satisfies readonly { id: Asset; label: string; icon: typeof Database; prefix: string; suffix: string }[];
const readPage = () => pages.find((p) => p.id === location.hash.slice(1))?.id ?? "overview";

function Metrics({ latest }: { latest: Dashboard["latest"] }) {
  const session = latest.spark[latest.spark.length - 1].date_ist;
  return <>
    <p className="metric-caption">
      <strong>Aligned levels · {date(session)}</strong>
      <span>Brent observed {date(latest.brentDate)} · USD/INR observed {date(latest.fxDate)} · Sparklines cover {latest.sparkN} sessions</span>
    </p>
    <div className="metrics-grid">
    {kpis.map(({ id, label, icon: Icon, prefix, suffix }) => {
      const item = latest.levels.find((row) => row.asset === id);
      if (!item) return null;
      const positive = item.ytd_pct >= 0;
      return <section className="metric" key={id} style={{ "--accent": palette[id] } as CSSProperties}
        title={`${latest.sparkN} sparkline sessions · YTD uses ${item.n} aligned levels`}>
        <div className="metric-icon"><Icon size={21} /></div>
        <div className="metric-content">
          <h2>{label}</h2>
          <strong>{prefix}{item.latest.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong>
          <div className="metric-change" data-positive={positive}>
            {positive ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
            <b>{positive ? "+" : ""}{item.ytd_pct.toFixed(1)}%</b><span>YTD</span>
            <small>{suffix}</small>
          </div>
        </div>
        <Sparkline id={id} rows={latest.spark} />
      </section>;
    })}
    </div>
  </>;
}

function formatBeta(value: number | null) {
  return value && Math.abs(value) < 0.001 ? value.toPrecision(2) : coefficient(value, 3);
}

function Investment({ meta, betas, compact = false }: { meta: Dashboard["meta"]; betas: Dashboard["betas"][string]; compact?: boolean }) {
  return <Panel title="Investment view" icon={<Lightbulb />} detail="Full-history recommendation" className={compact ? "investment-compact" : ""}>
    <p className="investment-copy">{meta.recommendation}</p>
    <p className="robustness">{meta.robustness}</p>
    <p className="card-note">{meta.limits}</p>
    {compact ? <a className="subpage-link" href="#investment">Compare daily betas →</a> : <div className="table-scroll">
      <table className="data-table">
        <caption>Daily OLS betas · {date(betas.range.start)} – {date(betas.range.end)}</caption>
        <thead><tr><th>Global series</th><th>Equity index</th><th>Baseline</th><th>Delayed FX</th></tr></thead>
        <tbody>{betas.baseline.map((baseline) => {
          const delayed = betas.shifted.find((item) => item.x === baseline.x && item.y === baseline.y);
          return <tr key={`${baseline.x}-${baseline.y}`}><td>{labels[baseline.x]}</td><td>{labels[baseline.y]}</td>
            <td>{formatBeta(baseline.beta)} <small>{count(baseline.n)}</small></td>
            <td>{formatBeta(delayed?.beta ?? null)} <small>{count(delayed?.n ?? 0)}</small></td></tr>;
        })}</tbody>
      </table>
      <p className="card-note">Each beta estimates the change in the index’s daily log return, in percentage points,
        associated with a one percentage point rise in the global return. Each row is a separate regression with an intercept.
        The overlapping exposures cannot be added.</p>
    </div>}
  </Panel>;
}

function Shocks({ meta }: { meta: Dashboard["meta"] }) {
  const { shocks, weekly, intervals } = meta.headline.checks;
  const pct = (v: number) => (v > 0 ? "+" : "") + v.toFixed(2) + "%";
  const fx = shocks.usd_inr.nifty_500;
  const gap = intervals.gap;
  return <Panel title="What followed a sharp move?" icon={<Activity />} detail="Full history · Mean simple equity returns">
    <p className="investment-copy">Nifty 500 fell in {fx.nextDownN} of {fx.nextN} weeks after the largest USD/INR increases.
      Across the full sample, the correlation between USD/INR and the next week’s Nifty 500 return was {coefficient(weekly.fxNext, 3)} ({count(weekly.fxNextN)}).</p>
    <p className="card-note">Each group covers the largest 10% of weekly increases in that series. Cutoffs use the full history and are rounded for display.</p>
    {(["nifty_500", "nifty_50"] as const).map(index => <div key={index} className="table-scroll">
      <table className="data-table compact-table">
        <caption>{labels[index]} · All {fx.allN} weeks averaged {pct(shocks.usd_inr[index].allPct)}</caption>
        <thead><tr><th>Driver</th><th>Cutoff</th><th>Same week</th><th>Next week</th></tr></thead>
        <tbody>{(["usd_inr", "brent_inr", "brent_usd"] as const).map(driver => {
          const row = shocks[driver][index];
          return <tr key={driver}><th scope="row">{labels[driver]}</th><td>{pct(row.thresholdPct)}</td>
            <td>{pct(row.samePct)}<small>{count(row.n)}</small></td>
            <td>{pct(row.nextPct)}<small>{count(row.nextN)}</small></td></tr>;
        })}</tbody>
      </table>
    </div>)}
    <p className="robustness">For Nifty 500, converting Brent to rupees changed the absolute weekly correlation by {gap.r.toFixed(3)}.
      The 95% paired block bootstrap range ({gap.low.toFixed(3)} to {gap.high.toFixed(3)}) spans zero.</p>
    <p className="card-note">These groups can overlap. The comparison describes past outcomes and ignores trading costs. The bootstrap uses 5,000 draws of four-week blocks.</p>
  </Panel>;
}

function Methodology({ meta }: { meta: Dashboard["meta"] }) {
  return <div className="method-grid">
    <Panel title="Sources" icon={<Database />} className="method-sources">
      <div className="table-scroll"><table className="data-table">
        <thead><tr><th>Series</th><th>Coverage</th><th>Retrieved (IST)</th><th>Timestamp convention</th></tr></thead>
        <tbody>{meta.sources.map((item) => <tr key={item.series_id}>
          <td><a href={item.page_url} target="_blank" rel="noreferrer">{item.series_id}</a><small>{item.source} · {item.access_method}</small></td>
          <td>{date(item.date_start)} – {date(item.date_end)}</td><td>{date(item.retrieval_date_ist)}</td>
          <td>{item.timestamp_convention}</td></tr>)}</tbody>
      </table></div>
    </Panel>
    <Panel title="How to read the figures" icon={<Activity />}>
      <p className="investment-copy">Pearson correlation measures how two log returns move together. Values near +1 move together, values near −1 move in opposite directions and values near zero show little linear association.</p>
      <p className="card-note">Both Nifty series use price indices to compare market moves without reinvested dividends. A rise in USD/INR means the rupee weakens. Brent in rupees equals the dollar price multiplied by USD/INR.</p>
    </Panel>
    <Panel title="Returns and periods" icon={<CalendarDays />}>
      <p className="investment-copy">For each return, divide the ending level by the starting level and take the natural logarithm. Weeks end Friday. Each week, month and year uses its last common session.</p>
      <p className="card-note">Complete returns require both endpoints in the selected period. Rolling charts can use earlier observations to complete their windows. YTD is the simple percentage change since the last common session of the previous year.</p>
    </Panel>
    <Panel title="Timing and publication" icon={<Clock3 />}><p className="investment-copy">{meta.timing}</p><p className="card-note">{meta.publication}</p></Panel>
    <Panel title="Cleaning and coverage" icon={<CircleCheck />}><p className="investment-copy">{meta.cleaning}</p><p className="card-note">{meta.brentCheck}</p><p className="card-note">{meta.identity}</p></Panel>
  </div>;
}

function Workspace({ data }: { data: Dashboard }) {
  const { meta } = data;
  const [page, setPage] = useState(readPage);
  const [range, setRange] = useState("full");
  const [frequency, setFrequency] = useState<Frequency>("Weekly");
  const [crude, setCrude] = useState<"both" | "brent_usd" | "brent_inr">("both");
  const [equity, setEquity] = useState<"nifty_50" | "nifty_500">("nifty_500");
  const [menu, setMenu] = useState(false);
  useEffect(() => {
    const sync = () => { setPage(readPage()); setMenu(false); };
    addEventListener("hashchange", sync);
    return () => removeEventListener("hashchange", sync);
  }, []);
  useEffect(() => { window.scrollTo(0, 0); }, [page]);
  const overview = page === "overview";
  const subtitle = page === "overview" ? meta.coverage : `${pages.find((item) => item.id === page)?.title} · ${meta.coverage}`;
  const periodControl = <label className="period-control">
    <CalendarDays size={15} /><span>{page === "investment" ? "Beta period" : page === "lead-lag" ? "Lag period" : "Analysis period"}</span>
    <select aria-label="Period" value={range} onChange={(event) => setRange(event.target.value)}>
      {meta.ranges.map((item) => <option value={item.id} key={item.id}>
        {date(item.start)} – {date(item.end)}
      </option>)}
    </select><ChevronDown size={13} />
  </label>;
  return <div className="layout">
    <aside className={`sidebar ${menu ? "sidebar-open" : ""}`}>
      <a href="#overview" className="brand" aria-label="Market Pulse overview" onClick={() => setMenu(false)}>
        <span className="brand-mark"><BarChart3 /></span><span>Market<br />Pulse</span>
        <small>India Macro &amp; Equity</small>
      </a>
      <nav aria-label="Dashboard pages">
        {pages.map(({ id, title, icon: Icon }) => <a href={`#${id}`} key={id} aria-current={id === page ? "page" : undefined}
          onClick={() => setMenu(false)}><Icon size={17} /><span>{title}</span></a>)}
      </nav>
      <div className="side-footer"><span /> Historical co-movement</div>
    </aside>
    <main className="main">
      <header className="topbar">
        <button className="menu-button" type="button" aria-label={menu ? "Close navigation" : "Open navigation"} aria-expanded={menu}
          onClick={() => setMenu(!menu)}>{menu ? <X /> : <Menu />}</button>
        <div className="top-title"><h1>{meta.title}</h1><p>{subtitle}</p></div>
        {!overview && page !== "methodology" && periodControl}
      </header>

      {overview && <>
        <section className="insight">
          <div className="insight-icon"><Lightbulb size={32} /></div>
          <div className="insight-text"><p>Key insight · Full history</p><h2 data-testid="headline">{meta.heading}</h2>
            <small>{fmt.format(meta.headline.full.n)} complete weekly returns · {meta.headlineInference}</small></div>
          <div className="insight-stat"><span>USD/INR vs Nifty 500</span>
            <strong>{coefficient(data.correlations.full.Weekly.cells.find((cell) => cell.x === "usd_inr" && cell.y === "nifty_500")?.r ?? null)}</strong>
            <small>Weekly Pearson r</small></div>
        </section>
        <Metrics latest={data.latest} />
        <div className="analysis-controls">
          {periodControl}
          <span>Filters the heatmap, rolling correlations, lead–lag analysis and market regimes.</span>
        </div>
      </>}

      <div className={overview ? "dashboard-grid" : "page-grid"}>
        {(overview || page === "correlation") && <Heatmap scope={data.correlations[range][frequency]} frequency={frequency} onFrequency={setFrequency} identity={meta.identity} />}
        {(overview || page === "correlation" || page === "dynamics") &&
          <RollingChart scope={data.rolling[range]} events={data.events} note={meta.rollingNote} crude={crude} onCrude={setCrude} />}
        {(overview || page === "lead-lag") &&
          <LeadChart scope={data.leadlag[range]} note={meta.lagNote} sensitivity={meta.lagSensitivity} equity={equity} onEquity={setEquity} />}
        {overview && <Panel title="Key takeaways" icon={<Target />} detail="Full history and subperiod comparisons" className="takeaways">
          <ul>{meta.takeaways.map((takeaway) => <li key={takeaway}><CircleCheck size={16} /><span>{takeaway}</span></li>)}</ul>
        </Panel>}
        {(overview || page === "dynamics") && <RegimeChart scope={data.regimes[range]} note={meta.regimeNote} />}
        {(overview || page === "investment") && <Investment meta={meta} betas={data.betas[range]} compact={overview} />}
        {page === "investment" && <Shocks meta={meta} />}
        {(overview || page === "lead-lag") && <TimingChart rows={meta.timingCases} note={meta.timingNote} />}
        {overview && <Panel title="Current 60-session correlation" icon={<Activity />} detail="Latest estimate vs trailing 10-year average · Full history">
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Series pair</th><th>Current</th><th>10-year mean</th></tr></thead>
            <tbody>{data.latest.rollingSummary.map((row) => <tr key={`${row.x}-${row.y}`}>
              <td>{labels[row.x]} · {labels[row.y]}</td>
              <td>{coefficient(row.latest_r, 3)}<small>{count(row.n)} returns</small></td>
              <td>{coefficient(row.average_r, 3)}<small>{fmt.format(row.n_windows)} windows</small></td>
            </tr>)}</tbody>
          </table></div>
        </Panel>}
      </div>
      {page === "methodology" && <Methodology meta={meta} />}

      <footer className="footer"><span>{meta.coverage}</span><span>Last data refresh · {meta.refresh}</span></footer>
    </main>
  </div>;
}

function App() {
  const [data, setData] = useState<Dashboard>();
  const [error, setError] = useState(false);
  useEffect(() => { loadDashboard().then(setData).catch(() => setError(true)); }, []);
  if (error) return <main className="status" role="alert">Dashboard data could not be loaded. Run the Python analysis to regenerate the exports.</main>;
  if (!data) return <main className="status" role="status">Loading dashboard…</main>;
  return <Workspace data={data} />;
}

createRoot(document.getElementById("root")!).render(<App />);
