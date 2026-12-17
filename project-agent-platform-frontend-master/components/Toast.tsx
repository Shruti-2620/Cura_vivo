"use client";

import { useEffect, useState } from "react";

export type ToastKind = "error" | "success" | "info";

export type ToastItem = {
  id: number;
  message: string;
  kind: ToastKind;
};

export function ToastBanner({
  toast,
  onDismiss,
}: {
  toast: ToastItem | null;
  onDismiss: () => void;
}) {
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(onDismiss, 4500);
    return () => clearTimeout(t);
  }, [toast, onDismiss]);

  if (!toast) return null;

  const colors =
    toast.kind === "error"
      ? "border-red-500/40 bg-red-500/15 text-red-200"
      : toast.kind === "success"
        ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-200"
        : "border-white/15 bg-white/10 text-gray-200";

  return (
    <div
      role="status"
      aria-live="polite"
      className={`fixed top-4 right-4 z-[100] max-w-sm rounded-xl border px-4 py-3 text-sm shadow-2xl backdrop-blur-md animate-fade-in ${colors}`}
    >
      <div className="flex items-start gap-3">
        <p className="flex-1 min-w-0 whitespace-pre-wrap">{toast.message}</p>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="shrink-0 text-current/70 hover:text-current"
        >
          ×
        </button>
      </div>
    </div>
  );
}

export function useToast() {
  const [toast, setToast] = useState<ToastItem | null>(null);
  const showToast = (message: string, kind: ToastKind = "error") => {
    setToast({ id: Date.now(), message, kind });
  };
  const dismissToast = () => setToast(null);
  return { toast, showToast, dismissToast };
}
