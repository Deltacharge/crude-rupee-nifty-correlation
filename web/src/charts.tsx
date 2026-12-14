import type { CSSProperties, ReactNode } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell as BarCell, LabelList, Legend, Line, LineChart,
  ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Activity, ChartNoAxesCombined, Clock3, Grid2X2 } from "lucide-react";
import {
  assets, coefficient, count, date, fmt, frequencies, labels, palette,
  type Asset, type Cell, type Dashboard, type Frequency, type MarketEvent, type Regime, type Rolling, type Scope, type Spark,
} from "./data";

const axis = { fill: "#96aacb", fontSize: 11 };
const grid = "#23344c";
const tooltipStyle = { background: "#0f1d34", border: "1px solid #2c425f", borderRadius: 10, color: "#e5efff" };
const legendStyle = { color: "#adbfda", fontSize: 11, paddingBottom: 8 };

export function Panel({ title, icon, detail, children, className = "" }: {
  title: string; icon: ReactNode; detail?: string; children: ReactNode; className?: string;
}) {
  return <section className={`panel ${className}`}>
    <header className="panel-heading">
      <span className="panel-icon">{icon}</span>
      <div><h2>{title}</h2>{detail && <p>{detail}</p>}</div>
    </header>
    {children}
  </section>;
}

export function Sparkline({ id, rows }: { id: Asset; rows: Spark[] }) {
  return <div className="sparkline" aria-hidden="true">
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <LineChart data={rows}>
        <YAxis hide domain={["dataMin", "dataMax"]} />
        <Line dataKey={id} stroke={palette[id]} strokeWidth={1.8} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  </div>;
}

export function Heatmap({ scope, frequency, onFrequency, identity }: {
  scope: Scope & { cells: Cell[] }; frequency: Frequency; onFrequency: (value: Frequency) => void; identity: string;
}) {
  return <Panel title="Correlation heatmap" icon={<Grid2X2 />} detail={`${frequency} returns · ${count(scope.n)}${frequency === "Annual" ? " · Indicative" : ""}`}>
    <div className="frequencies" role="group" aria-label="Heatmap return frequency">
      {frequencies.map((item) => <button key={item} type="button" aria-pressed={frequency === item}
        onClick={() => onFrequency(item)}>{item}</button>)}
    </div>
    {scope.n < 3 ? <p className="empty-state" role="status">At least three complete returns are needed for a correlation.
      Choose a longer period or a higher frequency.</p> : <div className="heatmap" role="table" aria-label={`${frequency} Pearson correlations`}>
      <div className="contents" role="row"><span role="columnheader" />
        {assets.map((x) => <span className="heat-label" key={x} role="columnheader">{labels[x]}</span>)}
      </div>
      {assets.map((y) => <div className="contents" key={y} role="row">
        <span className="heat-label side" role="rowheader">{labels[y]}</span>
        {assets.map((x) => {
          const cell = scope.cells.find((entry) => entry.x === x && entry.y === y);
          const r = cell?.r ?? null;
          const tone = r == null ? "#121f36" : r < 0 ? "#f09156" : "#25a7ff";
          const label = `${labels[y]} and ${labels[x]} · r ${coefficient(r, 3)} · ${count(cell?.n ?? 0)}`;
          return <span className="heat-cell" role="cell" key={x} title={label} aria-label={label}
            style={{ "--tone": tone, "--strength": `${r == null ? 0 : 10 + Math.abs(r) * 71}%` } as CSSProperties}>
            {coefficient(r, 3)}
          </span>;
        })}
      </div>)}
    </div>}
    <p className="card-note">{identity}</p>
  </Panel>;
}

type Crude = "both" | "brent_usd" | "brent_inr";

export function RollingChart({ scope, events, note, crude, onCrude }: {
  scope: Scope & { rows: Rolling[] }; events: MarketEvent[]; note: string; crude: Crude; onCrude: (value: Crude) => void;
}) {
  const byDate = new Map<string, { date: string; day: number; inr?: number | null; usd?: number | null }>();
  for (const row of scope.rows) {
    const point = byDate.get(row.date_ist) ?? { date: row.date_ist, day: Date.parse(row.date_ist) };
    point[row.x === "brent_inr" ? "inr" : "usd"] = row.r;
    byDate.set(row.date_ist, point);
  }
  const points = [...byDate.values()];
  const extremes = (["brent_inr", "brent_usd"] as const).filter((id) => crude === "both" || id === crude).map((id) => {
    const observations = scope.rows.filter((row) => row.x === id && row.r != null);
    if (!observations.length) return null;
    const low = observations.reduce((a, b) => (a.r! <= b.r! ? a : b));
    const high = observations.reduce((a, b) => (a.r! >= b.r! ? a : b));
    return <tr key={id}><th scope="row">{id === "brent_inr" ? "INR" : "USD"}</th>
      {[low, high].map((point, index) => <td key={index}>{coefficient(point.r, 3)}<small>{date(point.date_ist)}</small></td>)}
    </tr>;
  });
  const markers = events.filter((event) => event.event_date_ist >= scope.range.start && event.event_date_ist <= scope.range.end);
  return <Panel title="Rolling correlation" icon={<ChartNoAxesCombined />} detail={`Brent vs Nifty 500 · ${fmt.format(scope.n)} windows of 60 sessions`}>
    <div className="frequencies" role="group" aria-label="Rolling crude denomination">
      {([["both", "Both"], ["brent_usd", "Brent USD"], ["brent_inr", "Brent INR"]] as const).map(([id, label]) =>
        <button key={id} type="button" aria-pressed={crude === id} onClick={() => onCrude(id)}>{label}</button>)}
    </div>
    <div className="chart-shell">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={points} margin={{ top: 8, right: 10, bottom: 4, left: -21 }}>
          <CartesianGrid stroke={grid} strokeDasharray="3 4" vertical={false} />
          <XAxis dataKey="day" type="number" domain={[Date.parse(scope.range.start), Date.parse(scope.range.end)]}
            tickFormatter={(day: number) => date(new Date(day).toISOString(), { year: "numeric" })}
            tick={axis} tickCount={5} minTickGap={21} axisLine={false} tickLine={false} />
          <YAxis tick={axis} domain={[-1, 1]} ticks={[-1, -0.5, 0, 0.5, 1]} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} labelFormatter={(day: number) => `${date(new Date(day).toISOString())} IST`}
            formatter={(value: number, name: string) => [coefficient(value, 3), name]} />
          <Legend verticalAlign="top" wrapperStyle={legendStyle} iconType="plainline" />
          {markers.map((event, index) => <ReferenceLine key={event.event_date_ist} x={Date.parse(event.event_date_ist)}
            stroke="#a4bbdd" strokeOpacity={0.75} strokeDasharray="4 3"
            label={{ value: index + 1, position: "insideTop", fill: "#d3e4ff", fontSize: 11 }} />)}
          {crude !== "brent_usd" && <Line dataKey="inr" name="Brent (INR)" stroke={palette.brent_inr} strokeWidth={1.8} dot={false} isAnimationActive={false} />}
          {crude !== "brent_inr" && <Line dataKey="usd" name="Brent (USD)" stroke={palette.usd_inr} strokeWidth={1.45} dot={false} isAnimationActive={false} />}
        </LineChart>
      </ResponsiveContainer>
    </div>
    <table className="data-table compact-table" aria-label="Rolling correlation extremes in the selected period">
      <thead><tr><th>Brent</th><th>Low</th><th>High</th></tr></thead>
      <tbody>{extremes}</tbody>
    </table>
    <p className="card-note">{note}</p>
    {markers.length > 0 && <details className="event-list">
      <summary>Verified events ({markers.length})</summary>
      <ol>{markers.map((event) => <li key={event.event_date_ist}>
        <a href={event.primary_source_url} target="_blank" rel="noreferrer">{date(event.event_date_ist)} IST · {event.event}</a>
        <span>{event.description}</span>
      </li>)}</ol>
    </details>}
  </Panel>;
}

export function TimingChart({ rows, note }: { rows: { label: string; r: number; n: number }[]; note: string }) {
  return <Panel title="USD/INR timing sensitivity" icon={<Clock3 />} detail="Nifty 500 · Full history">
    <div className="chart-shell">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <BarChart data={rows} margin={{ top: 8, bottom: 4, left: -20, right: 8 }}>
          <CartesianGrid stroke={grid} strokeDasharray="3 4" vertical={false} />
          <XAxis dataKey="label" tick={axis} interval={0} axisLine={false} tickLine={false} />
          <YAxis tick={axis} domain={[-0.4, 0]} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} formatter={(value: number, _name: string, item) =>
            [`${coefficient(value, 3)} · ${count(item.payload.n)}`, "Pearson r"]} />
          <Bar dataKey="r" maxBarSize={48} isAnimationActive={false}>
            {rows.map((row, index) => <BarCell key={row.label} fill={index === 1 ? "#a8b7ce" : palette.usd_inr} />)}
            <LabelList dataKey="r" position="insideTop" fill="#fff" fontSize={11} formatter={(value: number) => coefficient(value)} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
    <p className="card-note">{note}</p>
  </Panel>;
}

type Equity = "nifty_50" | "nifty_500";

export function LeadChart({ scope, note, sensitivity, equity, onEquity }: {
  scope: Dashboard["leadlag"][string]; note: string; sensitivity: string; equity: Equity; onEquity: (value: Equity) => void;
}) {
  type Point = { lag: number; oil?: number | null; fx?: number | null; oilN?: number; fxN?: number };
  const { rows, peak } = equity === "nifty_50" ? scope : scope.broad;
  const points = new Map<number, Point>();
  for (const row of rows) {
    const point = points.get(row.lag) ?? { lag: row.lag };
    const oil = row.x === "brent_inr";
    point[oil ? "oil" : "fx"] = row.r;
    point[oil ? "oilN" : "fxN"] = row.n;
    points.set(row.lag, point);
  }
  const zero = points.get(0);
  return <Panel title="Lead–lag analysis" icon={<Clock3 />} detail={`${labels[equity]} · Daily returns · ${count(scope.n)} before lags`}>
    <div className="frequencies" role="group" aria-label="Lead–lag equity index">
      {(["nifty_50", "nifty_500"] as const).map((id) => <button key={id} type="button"
        aria-pressed={equity === id} onClick={() => onEquity(id)}>{labels[id]}</button>)}
    </div>
    <div className="chart-shell">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={[...points.values()].sort((a, b) => a.lag - b.lag)} margin={{ top: 8, right: 11, bottom: 4, left: -19 }}>
          <CartesianGrid stroke={grid} strokeDasharray="3 4" vertical={false} />
          <XAxis dataKey="lag" type="number" domain={[-20, 20]} ticks={[-20, -10, 0, 10, 20]} tick={axis}
            axisLine={false} tickLine={false} />
          <YAxis tick={axis} domain={["auto", "auto"]} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} labelFormatter={(lag: number) => lag === 0 ? "Aligned session" :
            `${lag > 0 ? "Global" : labels[equity]} first · ${Math.abs(lag)} session${Math.abs(lag) === 1 ? "" : "s"}`}
            formatter={(value: number, name: string, item) => [
              `${coefficient(value, 3)} · ${count(item.payload[String(item.dataKey).startsWith("oil") ? "oilN" : "fxN"])}`, name,
            ]} />
          <Legend verticalAlign="top" wrapperStyle={legendStyle} iconType="plainline" />
          <ReferenceLine x={0} stroke="#8298b8" strokeDasharray="4 4" />
          <Line name="Brent (INR)" dataKey="oil" stroke={palette.brent_inr} strokeWidth={1.8} dot={{ r: 2 }} isAnimationActive={false} />
          <Line name="USD/INR" dataKey="fx" stroke={palette.usd_inr} strokeWidth={1.8} dot={{ r: 2 }} isAnimationActive={false} />
          {peak?.r != null && <ReferenceDot x={peak.lag} y={peak.r} r={5} fill="#fff" stroke="#ffc36e" strokeWidth={2} />}
        </LineChart>
      </ResponsiveContainer>
    </div>
    {peak && <p className="peak-note">Largest nonzero correlation by magnitude · {labels[peak.x]} · lag {peak.lag > 0 ? "+" : ""}{peak.lag}
      {" "}· r {coefficient(peak.r, 3)} · q {peak.q?.toPrecision(2)} · {count(peak.n)}</p>}
    {zero && <p className="card-note">Aligned lag 0 · Brent {coefficient(zero.oil ?? null, 3)} · FX {coefficient(zero.fx ?? null, 3)}</p>}
    <p className="card-note">{note}</p>
    <p className="card-note"><strong>Full history</strong> · {sensitivity}</p>
  </Panel>;
}

export function RegimeChart({ scope, note }: { scope: Scope & { rows: Regime[] }; note: string }) {
  const regimes = [...new Set(scope.rows.map((row) => row.regime))];
  return <Panel title="Market regimes" icon={<Activity />} detail={`Daily correlation with Brent (INR) · ${count(scope.n)} before splits`}>
    <table className="data-table compact-table" aria-label="Daily correlation of rupee Brent with both indices by regime">
      <thead><tr><th>Regime</th><th>Nifty 50</th><th>Nifty 500</th><th>n</th></tr></thead>
      <tbody>
        {regimes.map((name) => {
          const large = scope.rows.find((row) => row.regime === name && row.y === "nifty_50");
          const broad = scope.rows.find((row) => row.regime === name && row.y === "nifty_500");
          return <tr key={name}>
            <th scope="row">{name}</th>
            <td>{coefficient(large?.r ?? null, 3)}</td>
            <td>{coefficient(broad?.r ?? null, 3)}</td>
            <td>{large ? fmt.format(large.n) : "—"}</td>
          </tr>;
        })}
      </tbody>
    </table>
    <p className="card-note">{note}</p>
  </Panel>;
}
