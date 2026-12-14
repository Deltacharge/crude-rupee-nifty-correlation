export type Asset = "brent_usd" | "brent_inr" | "usd_inr" | "nifty_50" | "nifty_500";
export type Frequency = "Daily" | "Weekly" | "Monthly" | "Annual";
export type Period = { start: string; end: string };
export type Scope = { n: number; range: Period };
export type Envelope<T> = Scope & { generatedAt: string; data: T };
export type Cell = { x: Asset; y: Asset; r: number | null; n: number };
export type Rolling = Cell & { date_ist: string; window: number };
export type Lag = Cell & { lag: number; q: number | null };
type LagSeries = { rows: Lag[]; peak: Lag | null };
export type Regime = Cell & { regime: string };
export type Beta = { x: Asset; y: Asset; beta: number | null; n: number };
export type MarketEvent = { event_date_ist: string; event: string; description: string; primary_source_url: string };
export type Metric = { latest: number; ytd_pct: number; asset: Asset; n: number };
export type Spark = Record<Asset, number> & { date_ist: string };
type Source = {
  series_id: string; source: string; page_url: string; date_start: string; date_end: string;
  retrieval_date_ist: string; timestamp_convention: string; access_method: string;
};
type Shock = {
  thresholdPct: number; n: number; samePct: number; nextPct: number; nextN: number; nextDownN: number;
  allPct: number; allN: number;
};
type Meta = {
  title: string; heading: string; headlineInference: string; coverage: string; refresh: string; ranges: (Period & { id: string })[];
  headline: {
    full: { usd: number; inr: number; gap: number; n: number };
    checks: {
      shocks: Record<"usd_inr" | "brent_inr" | "brent_usd", Record<"nifty_500" | "nifty_50", Shock>>;
      weekly: { fxNext: number; fxNextN: number };
      intervals: { gap: { low: number; high: number; r: number } };
    };
  };
  robustness: string; takeaways: string[]; recommendation: string; limits: string;
  identity: string; timing: string; publication: string; cleaning: string; brentCheck: string;
  rollingNote: string; lagNote: string; lagSensitivity: string; regimeNote: string; sources: Source[];
  timingCases: { label: string; r: number; n: number }[]; timingNote: string;
};
type Ranged<T> = Record<string, Scope & T>;
type Payloads = {
  meta: Meta;
  latest: { levels: Metric[]; spark: Spark[]; sparkN: number; brentDate: string; fxDate: string;
    rollingSummary: { x: Asset; y: Asset; latest_r: number; average_r: number; n_windows: number; n: number }[] };
  correlations: Record<string, Record<Frequency, Scope & { cells: Cell[] }>>;
  rolling: Ranged<{ rows: Rolling[] }>;
  leadlag: Ranged<LagSeries & { broad: LagSeries }>;
  regimes: Ranged<{ rows: Regime[] }>;
  betas: Ranged<{ baseline: Beta[]; shifted: Beta[] }>;
  events: MarketEvent[];
};

export const assets: Asset[] = ["brent_usd", "brent_inr", "usd_inr", "nifty_50", "nifty_500"];
export const labels: Record<Asset, string> = {
  brent_usd: "Brent (USD)", brent_inr: "Brent (INR)", usd_inr: "USD/INR", nifty_50: "Nifty 50", nifty_500: "Nifty 500",
};
export const palette: Record<Asset, string> = {
  brent_usd: "#f7ac3f", brent_inr: "#f7ac3f", usd_inr: "#389aff", nifty_50: "#35d69b", nifty_500: "#a778ff",
};
export const frequencies: Frequency[] = ["Daily", "Weekly", "Monthly", "Annual"];
export const fmt = new Intl.NumberFormat("en-IN");
export const date = (value: string, options: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" }) =>
  new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "Asia/Kolkata" }).format(new Date(value));
export const coefficient = (value: number | null, digits = 2) => {
  if (value == null) return "—";
  const rounded = value.toFixed(digits);
  return Number(rounded) === 0 ? (0).toFixed(digits) : rounded;
};
export const count = (n: number) => `n = ${fmt.format(n)}`;

async function load<K extends keyof Payloads>(name: K): Promise<Envelope<Payloads[K]>> {
  const embedded = document.getElementById(`data-${name}`)?.textContent;
  if (embedded) return JSON.parse(embedded);
  const response = await fetch(`${import.meta.env.BASE_URL}data/${name}.json`);
  if (!response.ok) throw new Error(`Unable to load ${name}.json`);
  return response.json();
}

export async function loadDashboard() {
  const [meta, latest, correlations, rolling, leadlag, regimes, betas, events] = await Promise.all([
    load("meta"), load("latest"), load("correlations"), load("rolling"), load("leadlag"),
    load("regimes"), load("betas"), load("events"),
  ]);
  return { meta: meta.data, latest: latest.data, correlations: correlations.data, rolling: rolling.data,
    leadlag: leadlag.data, regimes: regimes.data, betas: betas.data, events: events.data };
}

export type Dashboard = Awaited<ReturnType<typeof loadDashboard>>;
