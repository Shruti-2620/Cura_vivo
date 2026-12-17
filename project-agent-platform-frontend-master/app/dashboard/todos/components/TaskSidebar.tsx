"use client";

import { useMemo, useState } from "react";
import type { Todo } from "../types";
import {
  displayTodoSubtitle,
  displayTodoTitle,
  isGmailNoiseTodo,
  isRunningStatus,
  needsOwnerAttention,
} from "../types";
import { StatusPill } from "@/components/ui";
import { IconPlus } from "@/components/icons";
import { Button } from "@/components/ui";

function orderedTodos(todos: Todo[]) {
  const visible = todos.filter((t) => !isGmailNoiseTodo(t));
  const needs: Todo[] = [];
  const active: Todo[] = [];
  const open: Todo[] = [];
  const done: Todo[] = [];
  for (const t of visible) {
    if (needsOwnerAttention(t.status)) needs.push(t);
    else if (isRunningStatus(t.status)) active.push(t);
    else if (t.status === "COMPLETED" || t.status === "FAILED") done.push(t);
    else open.push(t);
  }
  return { primary: [...needs, ...active, ...open], done, noiseHidden: todos.length - visible.length };
}

function TodoRow({
  todo,
  selected,
  onSelect,
}: {
  todo: Todo;
  selected: boolean;
  onSelect: (todo: Todo) => void;
}) {
  const subtitle = displayTodoSubtitle(todo);
  return (
    <button
      type="button"
      onClick={() => onSelect(todo)}
      className={`w-full text-left px-3 py-2 rounded-lg transition-colors duration-150 group cursor-pointer ${
        selected
          ? "bg-[var(--citrus)]/10 ring-1 ring-[var(--citrus)]/30"
          : "hover:bg-white/5"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <span
          className={`text-sm font-medium truncate ${
            selected
              ? "text-[var(--foreground)]"
              : "text-[var(--muted)] group-hover:text-[var(--foreground)]"
          }`}
        >
          {displayTodoTitle(todo)}
        </span>
        <StatusPill status={todo.status} />
      </div>
      {subtitle ? (
        <p className="mt-0.5 text-[11px] text-[var(--muted)]/75 truncate">{subtitle}</p>
      ) : null}
    </button>
  );
}

export default function TaskSidebar({
  todos,
  loading,
  fetchError,
  onRetry,
  selectedId,
  onSelect,
  onNewObjective,
  open,
  onClose,
}: {
  todos: Todo[];
  loading: boolean;
  fetchError: string | null;
  onRetry: () => void;
  selectedId: number | null | undefined;
  onSelect: (todo: Todo) => void;
  onNewObjective: () => void;
  open: boolean;
  onClose: () => void;
}) {
  const { primary, done, noiseHidden } = useMemo(() => orderedTodos(todos), [todos]);
  const [showDone, setShowDone] = useState(false);

  const panel = (
    <div className="flex flex-col h-full min-h-0 w-72 max-w-[85vw] border-r border-white/8 bg-[var(--surface-panel)]">
      <div className="p-3 border-b border-white/8 shrink-0 flex items-center gap-2">
        <Button onClick={onNewObjective} className="flex-1 !justify-center">
          <IconPlus size={16} />
          New chat
        </Button>
        <button
          type="button"
          className="lg:hidden shrink-0 w-10 h-10 rounded-lg bg-white/5 text-[var(--muted)] hover:text-white cursor-pointer"
          aria-label="Close task list"
          onClick={onClose}
        >
          ×
        </button>
      </div>

      {fetchError && (
        <div className="mx-3 mt-3 rounded-lg border border-[var(--coral)]/30 bg-[var(--coral)]/10 px-3 py-2 text-xs text-[var(--coral)]">
          <p className="mb-2">{fetchError}</p>
          <button type="button" onClick={onRetry} className="underline hover:text-white cursor-pointer">
            Retry
          </button>
        </div>
      )}

      <div className="flex-1 min-h-0 overflow-y-auto p-2">
        {loading && todos.length === 0 && (
          <div className="space-y-2 p-1" aria-busy="true" aria-label="Loading tasks">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="h-12 rounded-lg bg-white/5 motion-safe:animate-pulse" />
            ))}
          </div>
        )}

        {!loading && primary.length === 0 && done.length === 0 && !fetchError && (
          <div className="px-3 py-12 text-center">
            <p className="text-sm text-[var(--muted)] mb-3">No chats yet</p>
            <button
              type="button"
              onClick={onNewObjective}
              className="text-sm text-[var(--citrus)] hover:underline cursor-pointer"
            >
              Start a chat
            </button>
          </div>
        )}

        <div className="space-y-0.5">
          {primary.map((todo) => (
            <TodoRow
              key={todo.id}
              todo={todo}
              selected={selectedId === todo.id}
              onSelect={onSelect}
            />
          ))}
        </div>

        {done.length > 0 && (
          <div className="mt-3 pt-2 border-t border-white/6">
            <button
              type="button"
              onClick={() => setShowDone((v) => !v)}
              className="w-full flex items-center gap-2 px-2 py-1 text-[10px] font-mono-meta uppercase tracking-wider text-[var(--muted)] hover:text-[var(--foreground)] cursor-pointer"
              aria-expanded={showDone}
            >
              <svg
                className={`h-2.5 w-2.5 shrink-0 transition-transform ${showDone ? "rotate-90" : ""}`}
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
              Done
              <span className="opacity-60">{done.length}</span>
            </button>
            {showDone ? (
              <div className="space-y-0.5 mt-1">
                {done.map((todo) => (
                  <TodoRow
                    key={todo.id}
                    todo={todo}
                    selected={selectedId === todo.id}
                    onSelect={onSelect}
                  />
                ))}
              </div>
            ) : null}
          </div>
        )}

        {noiseHidden > 0 && (
          <p className="px-2 pt-3 text-[10px] font-mono-meta text-[var(--muted)]/50">
            {noiseHidden} ignored
          </p>
        )}
      </div>
    </div>
  );

  return (
    <>
      <div className="hidden lg:flex h-full shrink-0">{panel}</div>
      {open && (
        <div className="lg:hidden fixed inset-0 z-40 flex">
          <button
            type="button"
            className="absolute inset-0 bg-black/60"
            aria-label="Dismiss task list"
            onClick={onClose}
          />
          <div className="relative z-10 h-full shadow-2xl animate-fade-in">{panel}</div>
        </div>
      )}
    </>
  );
}
