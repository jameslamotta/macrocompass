"use client";

import { useState, type ReactNode } from "react";
import { BookOpen, ChevronDown, ChevronUp } from "lucide-react";

interface CollapsibleLegendProps {
  id?: string;
  title?: string;
  description?: string;
  count?: number;
  className?: string;
  children: ReactNode;
}

export function CollapsibleLegend({
  id,
  title = "Leyenda de siglas y términos",
  description = "Definiciones rápidas de indicadores, siglas y umbrales usados en este bloque.",
  count,
  className = "mt-3",
  children,
}: CollapsibleLegendProps) {
  const [open, setOpen] = useState(false);

  return (
    <div
      id={id}
      className={`${className} rounded-xl border border-slate-200/90 bg-slate-50/60 dark:border-slate-800 dark:bg-slate-950/50`}
    >
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-2.5 rounded-xl px-4 py-2.5 text-left transition hover:bg-slate-100/70 dark:hover:bg-slate-800/60"
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-bold tracking-[0.05em] text-slate-700 uppercase dark:text-slate-200">
            <BookOpen className="h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
            <span>{title}</span>
            {count !== undefined && (
              <span className="font-medium tracking-normal text-slate-500 normal-case dark:text-slate-400">
                ({count} {count === 1 ? "término" : "términos"})
              </span>
            )}
          </div>
          {description && (
            <p className="mt-0.5 text-[11.5px] leading-snug text-slate-500 dark:text-slate-400">
              {description}
            </p>
          )}
        </div>
        <span
          className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
            open
              ? "border border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/70 dark:text-blue-300"
              : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          }`}
        >
          {open ? (
            <>
              <ChevronUp className="h-3.5 w-3.5" />
              Minimizar
            </>
          ) : (
            <>
              <ChevronDown className="h-3.5 w-3.5" />
              Desplegar
            </>
          )}
        </span>
      </button>

      {open && (
        <div className="border-t border-slate-200/80 px-4 py-3 dark:border-slate-800">
          {children}
        </div>
      )}
    </div>
  );
}

