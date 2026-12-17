import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";

const variants: Record<Variant, string> = {
  primary:
    "bg-[var(--citrus)] text-[var(--citrus-ink)] font-semibold hover:brightness-110",
  secondary:
    "bg-white/5 text-[var(--foreground)] border border-white/10 hover:bg-white/10",
  ghost: "bg-transparent text-[var(--muted)] hover:text-[var(--foreground)] hover:bg-white/5",
  danger: "bg-[var(--coral)]/15 text-[var(--coral)] border border-[var(--coral)]/30 hover:bg-[var(--coral)]/25",
};

export function Button({
  variant = "primary",
  className = "",
  children,
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  children: ReactNode;
}) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm transition-all duration-200 active:scale-[0.98] disabled:opacity-40 disabled:pointer-events-none cursor-pointer ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
