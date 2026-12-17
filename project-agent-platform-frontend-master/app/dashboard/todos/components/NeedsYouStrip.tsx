"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  approveSignal,
  fetchPendingActions,
  markSignalRead,
  type PendingAction,
} from "@/lib/intelligence";

function friendlyType(type: string): string {
  switch (type) {
    case "TODO_APPROVAL":
      return "Approve";
    case "EXECUTION_REPLY":
      return "Reply";
    case "SIGNAL":
      return "Signal";
    default:
      return type.replace(/_/g, " ");
  }
}

function displayActionTitle(a: PendingAction): string {
  const t = String(a.title || "").trim();
  if (/^Incoming Gmail Event\b/i.test(t)) return "Mail · needs approval";
  return t || "Needs attention";
}

/**
 * Compact one-line chip. Expanded list is opt-in — never stacks 3 cards over the chat.
 */
export default function NeedsYouStrip({
  organizationId,
  selectedTodoId,
  onOpenTodo,
}: {
  organizationId: string;
  selectedTodoId?: number | null;
  onOpenTodo?: (todoId: number) => void;
}) {
  const [actions, setActions] = useState<PendingAction[]>([]);
  const [expanded, setExpanded] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await fetchPendingActions(organizationId);
      setActions(Array.isArray(data) ? data.slice(0, 8) : []);
    } catch {
      setActions([]);
    }
  }, [organizationId]);

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);

  // Don't re-list the todo you're already looking at (Approve is in the composer)
  const visible = useMemo(
    () =>
      actions.filter((a) => {
        if (
          selectedTodoId != null &&
          (a.type === "TODO_APPROVAL" || a.type === "EXECUTION_REPLY") &&
          a.id === selectedTodoId
        ) {
          return false;
        }
        return true;
      }),
    [actions, selectedTodoId]
  );

  useEffect(() => {
    if (visible.length === 0) setExpanded(false);
  }, [visible.length]);

  if (visible.length === 0) return null;

  const dismiss = async (a: PendingAction) => {
    setActions((prev) => prev.filter((x) => !(x.type === a.type && x.id === a.id)));
    if (a.type === "SIGNAL") {
      try {
        await markSignalRead(a.id, organizationId);
      } catch {
        /* ignore */
      }
    }
  };

  const open = (a: PendingAction) => {
    if (onOpenTodo && (a.type === "TODO_APPROVAL" || a.type === "EXECUTION_REPLY")) {
      onOpenTodo(a.id);
      setExpanded(false);
      return;
    }
    if (a.action_url && typeof window !== "undefined") {
      window.location.href = a.action_url;
    }
  };

  const approve = async (a: PendingAction, ok: boolean) => {
    setActions((prev) => prev.filter((x) => !(x.type === a.type && x.id === a.id)));
    if (a.type === "SIGNAL") {
      try {
        const res = await approveSignal(a.id, ok, organizationId);
        if (ok && res.todo_id && onOpenTodo) onOpenTodo(res.todo_id);
      } catch {
        load();
      }
    }
  };

  const first = visible[0];

  return (
    <div className="shrink-0 border-b border-[var(--amber-wait)]/20 bg-[var(--amber-wait)]/[0.04] px-3 py-1.5 animate-fade-in">
      <div className="flex items-center gap-2 min-h-[32px]">
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-md bg-[var(--amber-wait)]/15 border border-[var(--amber-wait)]/30 px-2 py-1 text-[11px] font-mono-meta text-[var(--amber-wait)] hover:bg-[var(--amber-wait)]/25 cursor-pointer shrink-0"
          aria-expanded={expanded}
        >
          <span className="uppercase tracking-wider">Needs you</span>
          <span className="tabular-nums opacity-80">{visible.length}</span>
          <svg
            className={`h-2.5 w-2.5 transition-transform ${expanded ? "rotate-90" : ""}`}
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
        </button>

        {!expanded && first ? (
          <button
            type="button"
            onClick={() => open(first)}
            className="min-w-0 flex-1 text-left text-xs text-[var(--muted)] hover:text-[var(--foreground)] truncate cursor-pointer"
          >
            <span className="text-[var(--amber-wait)]/90 mr-1.5">{friendlyType(first.type)}</span>
            {displayActionTitle(first)}
            {visible.length > 1 ? (
              <span className="text-[var(--muted)]/70"> · +{visible.length - 1} more</span>
            ) : null}
          </button>
        ) : (
          <span className="flex-1" />
        )}

        {!expanded && first && (first.type === "TODO_APPROVAL" || first.type === "EXECUTION_REPLY") ? (
          <button
            type="button"
            onClick={() => open(first)}
            className="shrink-0 text-[11px] px-2.5 py-1 rounded-md bg-[var(--citrus)] text-[var(--citrus-ink)] font-medium hover:brightness-110 cursor-pointer"
          >
            Open
          </button>
        ) : null}
      </div>

      {expanded ? (
        <ul className="mt-1.5 space-y-1 max-h-40 overflow-y-auto">
          {visible.map((a) => (
            <li
              key={`${a.type}-${a.id}`}
              className="flex items-center gap-2 rounded-md bg-black/20 border border-white/6 px-2.5 py-1.5"
            >
              <button
                type="button"
                onClick={() => open(a)}
                className="min-w-0 flex-1 text-left cursor-pointer"
              >
                <p className="text-xs font-medium truncate text-[var(--foreground)]">
                  {displayActionTitle(a)}
                </p>
                <p className="text-[10px] font-mono-meta text-[var(--muted)]">
                  {friendlyType(a.type)}
                </p>
              </button>
              <div className="flex items-center gap-1 shrink-0">
                {a.type === "SIGNAL" ? (
                  <>
                    <button
                      type="button"
                      onClick={() => approve(a, true)}
                      className="text-[10px] px-2 py-1 rounded bg-[var(--citrus)] text-[var(--citrus-ink)] cursor-pointer"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() => approve(a, false)}
                      className="text-[10px] px-2 py-1 rounded text-[var(--muted)] hover:text-white cursor-pointer"
                    >
                      Skip
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => dismiss(a)}
                    className="text-[10px] px-2 py-1 rounded text-[var(--muted)] hover:text-white cursor-pointer"
                    aria-label="Dismiss"
                  >
                    ×
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
