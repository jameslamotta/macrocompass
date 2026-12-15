"use client";

import { useState, type ReactNode } from "react";
import { BookOpen, Minus, Plus } from "lucide-react";

interface CollapsibleLegendProps {
  id?: string;
  title?: string;
  count?: number;
  className?: string;
  children: ReactNode;
}

export function CollapsibleLegend({
  id,
  title = "Leyenda de siglas y términos",
  count,
  className = "mt-2.5",
  children,
}: CollapsibleLegendProps) {
  const [open, setOpen] = useState(false);

  return (
    <div id={id} className={`${className} rounded-xl border border-[#EEF0F4] bg-white`}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className="flex w-full cursor-pointer items-center justify-between gap-2 rounded-xl px-4 py-2.5 text-left transition hover:bg-[#FAFBFD]"
      >
        <span className="flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.06em] text-[#64748B] uppercase">
          <BookOpen className="h-3.5 w-3.5 shrink-0 text-[#64748B]" />
          <span>{title}</span>
          {count !== undefined && (
            <span className="font-medium tracking-normal text-[#94A3B8] normal-case">
              ({count} {count === 1 ? "término" : "términos"})
            </span>
          )}
        </span>
        <span className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 text-[10.5px] font-semibold text-[#475569]">
          {open ? <Minus className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
          {open ? "Minimizar" : "Desplegar"}
        </span>
      </button>

      {open && (
        <div className="border-t border-[#F1F5F9] px-4 py-3">
          {children}
        </div>
      )}
    </div>
  );
}
