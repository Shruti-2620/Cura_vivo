import type { ReactNode } from "react";
import { Button } from "./Button";

export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
  children,
}: {
  title: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center text-center p-8 animate-fade-in">
      <div className="mb-5 h-px w-12 bg-[var(--citrus)]/60" aria-hidden />
      <h2 className="text-2xl font-semibold tracking-tight text-[var(--foreground)] mb-2">
        {title}
      </h2>
      {description ? (
        <p className="text-[var(--muted)] max-w-md mb-6 text-sm leading-relaxed">
          {description}
        </p>
      ) : null}
      {actionLabel && onAction ? (
        <Button onClick={onAction}>{actionLabel}</Button>
      ) : null}
      {children}
    </div>
  );
}
