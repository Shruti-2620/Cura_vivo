"use client";

import { useEffect, useState } from "react";

/** ChatGPT-style duration: "Thought for 12 seconds" / "Thought for 1 minute" */
export function formatThoughtDuration(seconds: number | null | undefined): string {
  if (seconds == null || seconds < 0) return "Thought for a few seconds";
  if (seconds < 2) return "Thought for a second";
  if (seconds < 60) return `Thought for ${seconds} seconds`;
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  if (m === 1 && s === 0) return "Thought for 1 minute";
  if (s === 0) return `Thought for ${m} minutes`;
  if (m === 1) return `Thought for 1 minute ${s} seconds`;
  return `Thought for ${m} minutes ${s} seconds`;
}

type ThoughtBlockProps = {
  /** True while the model is still reasoning / working */
  active?: boolean;
  /** Reasoning / activity text (streamed or finished) */
  content?: string;
  /** Structured activity lines (capabilities, tools) */
  steps?: string[];
  /** Elapsed seconds for the "Thought for N seconds" chip */
  elapsedSeconds?: number | null;
  /** Live phase label when active (defaults to "Thinking") */
  label?: string;
  /** Expand body by default — always false for ChatGPT-style collapsed chip */
  defaultOpen?: boolean;
  className?: string;
};

/**
 * ChatGPT-style thinking UI:
 * - Active: quiet "Thinking" / phase label; body collapsed unless opened
 * - Done: collapsed "Thought for N seconds"; click to expand activity
 */
export default function ThoughtBlock({
  active = false,
  content,
  steps,
  elapsedSeconds,
  label,
  defaultOpen = false,
  className = "",
}: ThoughtBlockProps) {
  const fromSteps = (steps || [])
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => (s.startsWith("·") ? s : `· ${s}`))
    .join("\n");
  const fromContent = (content || "").trim();
  // Avoid duplicating live progress that already appears as a step line
  const text =
    fromSteps && fromContent && fromSteps.includes(fromContent)
      ? fromSteps
      : [fromSteps, fromContent].filter(Boolean).join(fromSteps && fromContent ? "\n\n" : "");
  const [open, setOpen] = useState(defaultOpen);

  // Stay collapsed by default; only reset closed when a new run starts
  useEffect(() => {
    if (active) setOpen(false);
  }, [active]);

  const title = active
    ? (label || "Thinking").replace(/…$/, "").replace(/\.\.\.$/, "").trim() || "Thinking"
    : formatThoughtDuration(elapsedSeconds);

  const canExpand = Boolean(text);

  return (
    <div className={`select-none ${className}`} aria-live={active ? "polite" : undefined}>
      <button
        type="button"
        onClick={() => canExpand && setOpen((v) => !v)}
        disabled={!canExpand}
        className={`group inline-flex items-center gap-1.5 text-[13px] leading-none transition-colors ${
          canExpand ? "cursor-pointer" : "cursor-default"
        } ${active ? "text-[var(--muted)]" : "text-[var(--muted)] hover:text-[var(--foreground)]"}`}
        aria-expanded={canExpand ? open : undefined}
      >
        {canExpand && (
          <svg
            className={`h-3 w-3 shrink-0 text-[var(--muted)] transition-transform duration-200 ${
              open ? "rotate-90" : ""
            }`}
            viewBox="0 0 12 12"
            fill="none"
            aria-hidden
          >
            <path
              d="M4.5 2.5L8 6L4.5 9.5"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        )}
        <span className={active ? "animate-pulse" : "font-normal"}>{title}</span>
        {active && (
          <span className="inline-flex gap-0.5 pl-0.5" aria-hidden>
            <span className="h-1 w-1 rounded-full bg-[var(--muted)]/70 animate-bounce [animation-delay:0ms]" />
            <span className="h-1 w-1 rounded-full bg-[var(--muted)]/70 animate-bounce [animation-delay:150ms]" />
            <span className="h-1 w-1 rounded-full bg-[var(--muted)]/70 animate-bounce [animation-delay:300ms]" />
          </span>
        )}
      </button>

      {open && text && (
        <div className="mt-2 max-h-56 overflow-y-auto border-l border-white/10 pl-3 text-[13px] leading-relaxed text-[var(--muted)] whitespace-pre-wrap font-mono-meta">
          {text}
          {active && (
            <span className="ml-0.5 inline-block h-3.5 w-0.5 align-middle bg-[var(--muted)]/70 animate-pulse" />
          )}
        </div>
      )}
    </div>
  );
}
