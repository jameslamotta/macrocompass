"use client";

import type { ReactNode } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";

interface CollapsibleSectionProps {
  id: string;
  toggleId: string;
  contentId: string;
  sectionNumber: 1 | 2 | 3;
  eyebrow: string;
  title: string;
  description: string;
  badges?: ReactNode;
  isOpen: boolean;
  onToggle: () => void;
  ariaLabel?: string;
  children: ReactNode;
}

export function CollapsibleSection({
  id,
  toggleId,
  contentId,
  sectionNumber,
  eyebrow,
  title,
  description,
  badges,
  isOpen,
  onToggle,
  ariaLabel,
  children,
}: CollapsibleSectionProps) {
  return (
    <section
      id={id}
      aria-label={ariaLabel ?? `${eyebrow} · ${title}`}
      className="scroll-mt-28 space-y-4"
    >
      <button
        id={toggleId}
        type="button"
        onClick={onToggle}
        aria-expanded={isOpen}
        aria-controls={contentId}
        className={`group flex w-full min-w-0 cursor-pointer flex-col gap-3 rounded-2xl border px-4 py-3.5 text-left transition sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-4 sm:px-5 sm:py-4 ${
          isOpen
            ? "border-slate-300/90 bg-white shadow-[0_1px_3px_rgba(15,23,42,0.05)] dark:border-slate-700 dark:bg-slate-900"
            : "border-slate-200 bg-white/95 hover:border-blue-300 hover:bg-white dark:border-slate-800 dark:bg-slate-900/80 dark:hover:border-blue-500/50 dark:hover:bg-slate-900"
        }`}
      >
        <div className="flex min-w-0 flex-1 items-start gap-3">
          <span
            className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-xl text-xs font-extrabold tracking-tight transition sm:h-8 sm:w-8 ${
              isOpen
                ? "bg-blue-600 text-white shadow-xs dark:bg-blue-500"
                : "bg-slate-900 text-white group-hover:bg-blue-600 dark:bg-slate-800 dark:text-slate-100 dark:group-hover:bg-blue-500"
            }`}
          >
            {sectionNumber}
          </span>
          <div className="min-w-0 flex-1">
            <div className="text-[10.5px] font-bold tracking-[0.08em] text-blue-700 uppercase dark:text-blue-400">
              {eyebrow}
            </div>
            <h2 className="mt-0.5 text-[15.5px] leading-snug font-bold tracking-[-0.015em] text-slate-900 sm:text-[16px] dark:text-slate-50">
              {title}
            </h2>
            <p className="mt-0.5 text-[12px] leading-relaxed text-slate-500 sm:text-[12.5px] dark:text-slate-400">
              {description}
            </p>
          </div>
        </div>

        <div className="flex w-full min-w-0 flex-wrap items-center justify-between gap-2 sm:w-auto sm:justify-end">
          <div className="flex min-w-0 flex-wrap items-center gap-1.5 sm:gap-2">
            {badges}
          </div>
          <span
            className={`ml-auto inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition sm:ml-0 sm:px-3.5 sm:py-2 ${
              isOpen
                ? "border-2 border-blue-600/35 bg-blue-50 text-blue-800 group-hover:bg-blue-100 dark:border-blue-400/40 dark:bg-blue-950/70 dark:text-blue-200 dark:group-hover:bg-blue-900/70"
                : "bg-slate-900 text-white shadow-xs group-hover:bg-blue-600 dark:bg-blue-600 dark:text-white dark:group-hover:bg-blue-500"
            }`}
          >
            {isOpen ? (
              <>
                <ChevronUp className="h-4 w-4 stroke-[2.5]" />
                Minimizar
              </>
            ) : (
              <>
                <ChevronDown className="h-4 w-4 stroke-[2.5]" />
                Desplegar
              </>
            )}
          </span>
        </div>
      </button>

      {isOpen && (
        <div id={contentId} className="space-y-5">
          {children}
          <div className="flex justify-end pt-1">
            <button
              type="button"
              onClick={onToggle}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-bold text-slate-700 shadow-2xs transition hover:border-blue-400 hover:bg-blue-50 hover:text-blue-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-blue-500/60 dark:hover:bg-slate-800"
            >
              <ChevronUp className="h-3.5 w-3.5 stroke-[2.5]" />
              Minimizar Sección {sectionNumber}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
