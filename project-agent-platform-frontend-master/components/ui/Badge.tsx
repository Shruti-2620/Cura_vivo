import type { ReactNode } from "react";

export function Badge({
  children,
  tone = "neutral",
  className = "",
}: {
  children: ReactNode;
  tone?: "neutral" | "citrus" | "wait" | "danger" | "ok";
  className?: string;
}) {
  const tones = {
    neutral: "bg-white/8 text-[var(--muted)] border-white/10",
    citrus: "bg-[var(--citrus)]/15 text-[var(--citrus)] border-[var(--citrus)]/25",
    wait: "bg-[var(--amber-wait)]/15 text-[var(--amber-wait)] border-[var(--amber-wait)]/30",
    danger: "bg-[var(--coral)]/15 text-[var(--coral)] border-[var(--coral)]/30",
    ok: "bg-emerald-500/15 text-emerald-400 border-emerald-500/25",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[10px] font-mono-meta uppercase tracking-wider ${tones[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
