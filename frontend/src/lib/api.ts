import type { BacktestPayload, DashboardPayload, EuphoriaPayload } from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export const IS_STATIC_MODE = process.env.NEXT_PUBLIC_STATIC_MODE === "true";
const BASE_PATH = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/\/$/, "");

export async function fetchDashboard(): Promise<DashboardPayload> {
  const url = IS_STATIC_MODE
    ? `${BASE_PATH}/data/dashboard.json?t=${Date.now()}`
    : `${API_BASE}/api/dashboard`;
  const res = await fetch(url, {
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Error ${res.status} cargando dashboard: ${text}`);
  }
  return res.json();
}

export async function fetchBacktest(
  ticker: "QQQ" | "SMH" | "SPY",
  years: number = 10
): Promise<BacktestPayload> {
  const url = IS_STATIC_MODE
    ? `${BASE_PATH}/data/backtest-${ticker.toLowerCase()}.json?t=${Date.now()}`
    : `${API_BASE}/api/backtest?ticker=${encodeURIComponent(ticker)}&years=${years}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Error ${res.status} cargando backtest ${ticker}: ${text}`);
  }
  return res.json();
}

export async function fetchEuphoria(): Promise<EuphoriaPayload> {
  const url = IS_STATIC_MODE
    ? `${BASE_PATH}/data/euphoria.json?t=${Date.now()}`
    : `${API_BASE}/api/euphoria`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Error ${res.status} cargando módulo de euforia: ${text}`);
  }
  return res.json();
}

export async function triggerRefresh(): Promise<void> {
  if (IS_STATIC_MODE) {
    return;
  }
  const res = await fetch(`${API_BASE}/api/refresh`, {
    method: "POST",
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Error ${res.status} refrescando datos: ${text}`);
  }
}

export function formatSigned(
  value: number | null | undefined,
  suffix = "",
  digits = 1
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "N/D";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(digits)}${suffix}`;
}

export function formatDateES(isoDate: string): string {
  if (!isoDate) return "";
  const [y, m, d] = isoDate.split("-");
  if (!y || !m || !d) return isoDate;
  return `${d}/${m}/${y}`;
}

export function formatYearTick(isoDate: string): string {
  return isoDate ? isoDate.slice(0, 4) : "";
}

export function getYearTicks(
  series: Array<{ date: string }>,
  stepYears: number = 1
): string[] {
  const seen = new Set<number>();
  const ticks: string[] = [];
  for (const pt of series) {
    if (!pt.date || pt.date.length < 4) continue;
    const year = Number(pt.date.slice(0, 4));
    if (Number.isNaN(year) || seen.has(year)) continue;
    seen.add(year);
    if (stepYears <= 1 || year % stepYears === 0) {
      ticks.push(pt.date);
    }
  }
  return ticks;
}

const MONTHS_ES = [
  "Ene",
  "Feb",
  "Mar",
  "Abr",
  "May",
  "Jun",
  "Jul",
  "Ago",
  "Sep",
  "Oct",
  "Nov",
  "Dic",
];

export function computeSpanDays(series: Array<{ date: string }>): number {
  if (series.length < 2) return 0;
  const first = Date.parse(series[0].date);
  const last = Date.parse(series[series.length - 1].date);
  if (Number.isNaN(first) || Number.isNaN(last)) return 0;
  return Math.max(1, Math.round((last - first) / 86_400_000));
}

export function getAdaptiveTimeTicks(
  series: Array<{ date: string }>,
  targetCount: number = 6
): string[] {
  if (series.length === 0) return [];
  const spanDays = computeSpanDays(series);

  if (spanDays > 365 * 8) {
    return getYearTicks(series, 2);
  }
  if (spanDays > 365 * 2.2) {
    return getYearTicks(series, 1);
  }
  if (series.length <= targetCount) {
    return series.map((p) => p.date);
  }
  const step = Math.max(1, Math.floor((series.length - 1) / (targetCount - 1)));
  const ticks: string[] = [];
  for (let i = 0; i < series.length; i += step) {
    ticks.push(series[i].date);
  }
  const lastDate = series[series.length - 1].date;
  if (ticks[ticks.length - 1] !== lastDate && series.length - 1 - (ticks.length - 1) * step > step / 2) {
    ticks.push(lastDate);
  }
  return ticks;
}

export function formatAdaptiveTick(isoDate: string, spanDays: number): string {
  if (!isoDate || isoDate.length < 10) return isoDate;
  const year = isoDate.slice(0, 4);
  const monthIdx = Number(isoDate.slice(5, 7)) - 1;
  const day = isoDate.slice(8, 10);
  const mon = MONTHS_ES[monthIdx] || isoDate.slice(5, 7);

  if (spanDays > 365 * 2.2) {
    return year;
  }
  if (spanDays > 160) {
    return `${mon} ${year.slice(2)}`;
  }
  return `${day} ${mon}`;
}


