"use client";

import { useCallback, useMemo, useState } from "react";
import { RotateCcw, ZoomIn, ZoomOut } from "lucide-react";
import {
  computeSpanDays,
  formatAdaptiveTick,
  formatDateES,
  getAdaptiveTimeTicks,
} from "@/lib/api";

export type ZoomPreset = "3M" | "6M" | "1A" | "2A" | "5A" | "10A" | "Todo";

const PRESET_DAYS: Record<Exclude<ZoomPreset, "Todo">, number> = {
  "3M": 92,
  "6M": 183,
  "1A": 365,
  "2A": 730,
  "5A": 1826,
  "10A": 3652,
};

interface ChartEventState {
  activeLabel?: string | number;
}

function computePresetRange<T extends { date: string }>(
  data: T[],
  preset: ZoomPreset
): { start: number; end: number } | null {
  const total = data.length;
  if (preset === "Todo" || total < 3) return null;
  const lastTs = Date.parse(data[total - 1].date);
  const cutoffTs = lastTs - PRESET_DAYS[preset] * 86_400_000;
  let startIdx = data.findIndex((pt) => Date.parse(pt.date) >= cutoffTs);
  if (startIdx < 0) startIdx = 0;
  if (total - 1 - startIdx < 4) startIdx = Math.max(0, total - 5);
  return { start: startIdx, end: total - 1 };
}

export function useChartZoom<T extends { date: string }>(
  data: T[],
  presets: ZoomPreset[] = ["6M", "1A", "2A", "Todo"],
  defaultPreset: ZoomPreset = "Todo"
) {
  const [customRange, setCustomRange] = useState<{ start: number; end: number } | null>(null);
  const [activePreset, setActivePreset] = useState<ZoomPreset | null>(defaultPreset);
  const [refAreaLeft, setRefAreaLeft] = useState<string | null>(null);
  const [refAreaRight, setRefAreaRight] = useState<string | null>(null);

  const total = data.length;
  const range = useMemo(
    () => (activePreset !== null ? computePresetRange(data, activePreset) : customRange),
    [data, activePreset, customRange]
  );

  const safeStart = range ? Math.max(0, Math.min(range.start, Math.max(0, total - 2))) : 0;
  const safeEnd = range
    ? Math.max(safeStart + 1, Math.min(range.end, Math.max(0, total - 1)))
    : Math.max(0, total - 1);

  const visibleData = useMemo(() => {
    if (total === 0) return data;
    if (!range) return data;
    return data.slice(safeStart, safeEnd + 1);
  }, [data, range, safeStart, safeEnd, total]);

  const spanDays = useMemo(() => computeSpanDays(visibleData), [visibleData]);
  const ticks = useMemo(() => getAdaptiveTimeTicks(visibleData, 6), [visibleData]);
  const tickFormatter = useCallback(
    (iso: string) => formatAdaptiveTick(String(iso), spanDays),
    [spanDays]
  );

  const isZoomed = range !== null && (safeStart > 0 || safeEnd < total - 1);

  const selectPreset = useCallback((preset: ZoomPreset) => {
    setRefAreaLeft(null);
    setRefAreaRight(null);
    setCustomRange(null);
    setActivePreset(preset);
  }, []);

  const resetZoom = useCallback(() => {
    setCustomRange(null);
    setActivePreset("Todo");
    setRefAreaLeft(null);
    setRefAreaRight(null);
  }, []);

  const zoomIn = useCallback(() => {
    if (total < 6) return;
    const curLen = safeEnd - safeStart + 1;
    if (curLen <= 8) return;
    const shrink = Math.max(2, Math.floor(curLen * 0.2));
    const nextStart = Math.min(safeStart + shrink, safeEnd - 4);
    const nextEnd = Math.max(safeEnd - Math.floor(shrink * 0.35), nextStart + 4);
    setCustomRange({ start: nextStart, end: nextEnd });
    setActivePreset(null);
  }, [safeStart, safeEnd, total]);

  const zoomOut = useCallback(() => {
    if (!range || total < 6) return;
    const curLen = safeEnd - safeStart + 1;
    const expand = Math.max(3, Math.floor(curLen * 0.35));
    const nextStart = Math.max(0, safeStart - expand);
    const nextEnd = Math.min(total - 1, safeEnd + expand);
    if (nextStart === 0 && nextEnd >= total - 1) {
      setCustomRange(null);
      setActivePreset("Todo");
    } else {
      setCustomRange({ start: nextStart, end: nextEnd });
      setActivePreset(null);
    }
  }, [range, safeStart, safeEnd, total]);

  const setIndices = useCallback(
    (start: number, end: number) => {
      if (total < 3) return;
      const s = Math.max(0, Math.min(start, total - 2));
      const e = Math.max(s + 1, Math.min(end, total - 1));
      if (s === 0 && e >= total - 1) {
        setCustomRange(null);
        setActivePreset("Todo");
      } else {
        setCustomRange({ start: s, end: e });
        setActivePreset(null);
      }
    },
    [total]
  );

  const onMouseDown = useCallback((state: ChartEventState) => {
    if (state && state.activeLabel) {
      setRefAreaLeft(String(state.activeLabel));
      setRefAreaRight(null);
    }
  }, []);

  const onMouseMove = useCallback(
    (state: ChartEventState) => {
      if (refAreaLeft && state && state.activeLabel) {
        setRefAreaRight(String(state.activeLabel));
      }
    },
    [refAreaLeft]
  );

  const onMouseUp = useCallback(() => {
    if (!refAreaLeft || !refAreaRight || refAreaLeft === refAreaRight) {
      setRefAreaLeft(null);
      setRefAreaRight(null);
      return;
    }
    const idxA = data.findIndex((p) => p.date === refAreaLeft);
    const idxB = data.findIndex((p) => p.date === refAreaRight);
    setRefAreaLeft(null);
    setRefAreaRight(null);
    if (idxA < 0 || idxB < 0) return;
    const start = Math.min(idxA, idxB);
    const end = Math.max(idxA, idxB);
    if (end - start < 2) return;
    setCustomRange({ start, end });
    setActivePreset(null);
  }, [data, refAreaLeft, refAreaRight]);

  const onMouseLeave = useCallback(() => {
    if (refAreaLeft) {
      setRefAreaLeft(null);
      setRefAreaRight(null);
    }
  }, [refAreaLeft]);

  const rangeLabel =
    visibleData.length >= 2
      ? `${formatDateES(visibleData[0].date)} – ${formatDateES(
          visibleData[visibleData.length - 1].date
        )}`
      : "";

  return {
    visibleData,
    ticks,
    tickFormatter,
    presets,
    activePreset,
    isZoomed,
    rangeLabel,
    safeStart,
    safeEnd,
    refAreaLeft,
    refAreaRight,
    selectPreset,
    zoomIn,
    zoomOut,
    resetZoom,
    setIndices,
    dragHandlers: {
      onMouseDown,
      onMouseMove,
      onMouseUp,
      onMouseLeave,
    },
  };
}

interface ChartZoomToolbarProps {
  presets: ZoomPreset[];
  activePreset: ZoomPreset | null;
  isZoomed: boolean;
  rangeLabel: string;
  onSelectPreset: (preset: ZoomPreset) => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onReset: () => void;
  compact?: boolean;
}

export function ChartZoomToolbar({
  presets,
  activePreset,
  isZoomed,
  rangeLabel,
  onSelectPreset,
  onZoomIn,
  onZoomOut,
  onReset,
  compact = false,
}: ChartZoomToolbarProps) {
  return (
    <div className="mb-2 flex flex-wrap items-center justify-between gap-1.5 sm:gap-2 text-[11px]">
      <div className="flex flex-wrap items-center gap-1.5">
        <div
          className="inline-flex rounded-lg border border-slate-200 bg-slate-100/80 p-0.5 dark:border-slate-700 dark:bg-slate-950"
          role="group"
          aria-label="Rango temporal del gráfico"
        >
          {presets.map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => onSelectPreset(preset)}
              className={`cursor-pointer rounded-md px-2 py-0.5 text-[11px] font-semibold transition ${
                activePreset === preset
                  ? "bg-white text-slate-900 shadow-2xs dark:bg-slate-800 dark:text-slate-50"
                  : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
              }`}
            >
              {preset}
            </button>
          ))}
        </div>

        <div className="inline-flex items-center overflow-hidden rounded-lg border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900">
          <button
            type="button"
            onClick={onZoomIn}
            title="Acercar zoom"
            aria-label="Acercar zoom"
            className="cursor-pointer px-1.5 py-1 text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-50"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onZoomOut}
            disabled={!isZoomed}
            title="Alejar zoom"
            aria-label="Alejar zoom"
            className="cursor-pointer border-l border-slate-200 px-1.5 py-1 text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 disabled:cursor-not-allowed disabled:opacity-35 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-50"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
        </div>

        {isZoomed && activePreset === null && (
          <button
            type="button"
            onClick={onReset}
            className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2 py-0.5 font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300 dark:hover:bg-blue-900/60"
          >
            <RotateCcw className="h-3 w-3" />
            Restablecer
          </button>
        )}
      </div>

      <div className="flex items-center gap-2 text-[11px] text-slate-400 tabular-nums dark:text-slate-500">
        {!compact && (
          <span className="hidden sm:inline">
            Arrastra sobre el gráfico para hacer zoom
          </span>
        )}
        {rangeLabel && (
          <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            {rangeLabel}
          </span>
        )}
      </div>
    </div>
  );
}
