"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

interface InfoTooltipProps {
  title?: string;
  content: string;
  children: ReactNode;
  as?: "button" | "span";
  className?: string;
  ariaLabel?: string;
}

interface TooltipCoords {
  left: number;
  top: number;
  placement: "top" | "bottom";
  maxWidth: number;
}

function computeCoords(el: HTMLElement): TooltipCoords {
  const rect = el.getBoundingClientRect();
  const maxWidth = Math.min(320, window.innerWidth - 24);
  const centerX = rect.left + rect.width / 2;
  const half = maxWidth / 2;
  const clampedLeft =
    window.innerWidth > maxWidth + 24
      ? Math.max(12 + half, Math.min(window.innerWidth - 12 - half, centerX))
      : window.innerWidth / 2;
  const placement: "top" | "bottom" = rect.top < 180 ? "bottom" : "top";
  const top = placement === "top" ? rect.top - 8 : rect.bottom + 8;
  return { left: clampedLeft, top, placement, maxWidth };
}

export function InfoTooltip({
  title,
  content,
  children,
  as = "button",
  className = "",
  ariaLabel,
}: InfoTooltipProps) {
  const tooltipId = useId();
  const triggerRef = useRef<HTMLElement | null>(null);
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [coords, setCoords] = useState<TooltipCoords | null>(null);

  useEffect(() => {
    if (!open) return;

    const close = () => {
      setOpen(false);
      setPinned(false);
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    const onPointerDown = (e: PointerEvent) => {
      const target = e.target as Node | null;
      if (triggerRef.current && target && !triggerRef.current.contains(target)) {
        close();
      }
    };

    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [open]);

  const openFrom = (el: HTMLElement, pin = false) => {
    setCoords(computeCoords(el));
    setOpen(true);
    if (pin) setPinned(true);
  };

  const togglePin = (el: HTMLElement) => {
    if (pinned && open) {
      setOpen(false);
      setPinned(false);
    } else {
      openFrom(el, true);
    }
  };

  const tooltipPortal =
    open && coords && typeof document !== "undefined"
      ? createPortal(
          <div
            id={tooltipId}
            role="tooltip"
            style={{
              position: "fixed",
              left: coords.left,
              top: coords.top,
              maxWidth: coords.maxWidth,
              width: "max-content",
              transform:
                coords.placement === "top"
                  ? "translate(-50%, -100%)"
                  : "translate(-50%, 0)",
            }}
            className="pointer-events-none z-[70] rounded-xl border border-slate-700/80 bg-slate-900 px-3 py-2.5 text-left text-[11.5px] leading-snug font-normal normal-case tracking-normal text-slate-50 shadow-xl dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100"
          >
            {title && (
              <div className="mb-1 font-bold text-white dark:text-slate-50">
                {title}
              </div>
            )}
            <div className="text-slate-200 dark:text-slate-200">{content}</div>
          </div>,
          document.body
        )
      : null;

  if (as === "span") {
    return (
      <>
        <span
          ref={(node) => {
            triggerRef.current = node;
          }}
          role="button"
          tabIndex={0}
          aria-label={ariaLabel}
          aria-describedby={open ? tooltipId : undefined}
          onMouseEnter={(e) => openFrom(e.currentTarget)}
          onMouseLeave={() => {
            if (!pinned) setOpen(false);
          }}
          onFocus={(e) => openFrom(e.currentTarget)}
          onBlur={() => {
            setOpen(false);
            setPinned(false);
          }}
          onClick={(e) => {
            e.stopPropagation();
            togglePin(e.currentTarget);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              e.stopPropagation();
              togglePin(e.currentTarget);
            }
          }}
          className={className}
        >
          {children}
        </span>
        {tooltipPortal}
      </>
    );
  }

  return (
    <>
      <button
        ref={(node) => {
          triggerRef.current = node;
        }}
        type="button"
        aria-label={ariaLabel}
        aria-describedby={open ? tooltipId : undefined}
        onMouseEnter={(e) => openFrom(e.currentTarget)}
        onMouseLeave={() => {
          if (!pinned) setOpen(false);
        }}
        onFocus={(e) => openFrom(e.currentTarget)}
        onBlur={() => {
          setOpen(false);
          setPinned(false);
        }}
        onClick={(e) => {
          e.stopPropagation();
          togglePin(e.currentTarget);
        }}
        className={className}
      >
        {children}
      </button>
      {tooltipPortal}
    </>
  );
}
