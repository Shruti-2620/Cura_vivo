"use client";

import { RefObject, useRef, useState } from "react";

const SUGGESTIONS = [
  "Remind me today at 11:50pm",
  "Note the project deadline for Sept 25",
  "Draft a short brief and email it to me",
  "Show me the plan first, don’t do anything yet",
];

export default function CreateObjectiveForm({
  selectedFile,
  setSelectedFile,
  fileInputRef,
  onFileSelect,
  onSubmit,
  isSubmitting,
  onToggleSidebar,
}: {
  selectedFile: File | null;
  setSelectedFile: (f: File | null) => void;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onFileSelect: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onSubmit: (text: string) => void;
  isSubmitting: boolean;
  onToggleSidebar: () => void;
}) {
  const [draft, setDraft] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const send = (text?: string) => {
    const body = (text ?? draft).trim();
    if ((!body && !selectedFile) || isSubmitting) return;
    onSubmit(body);
    setDraft("");
  };

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[var(--surface-base)]">
      <div className="p-4 border-b border-white/8 flex items-center gap-2 shrink-0">
        <button
          type="button"
          className="lg:hidden w-9 h-9 rounded-lg bg-white/5 text-[var(--muted)] cursor-pointer"
          aria-label="Open task list"
          onClick={onToggleSidebar}
        >
          ☰
        </button>
        <div className="min-w-0">
          <p className="text-sm font-semibold text-[var(--foreground)]">New chat</p>
          <p className="text-[10px] font-mono-meta uppercase tracking-wider text-[var(--muted)]">
            Message your twin
          </p>
        </div>
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto px-4 py-8 flex flex-col">
        <div className="flex-1 flex flex-col items-center justify-center text-center max-w-lg mx-auto animate-fade-in">
          <div className="h-px w-12 bg-[var(--citrus)]/60 mb-5" aria-hidden />
          <h2 className="text-xl font-semibold tracking-tight text-[var(--foreground)] mb-2">
            What do you need?
          </h2>
          <p className="text-sm text-[var(--muted)] mb-8 leading-relaxed">
            Type like a message — reminders, Docs, mail, calendar. Approve before it writes.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                disabled={isSubmitting}
                onClick={() => send(s)}
                className="p-3 text-left text-xs text-[var(--muted)] bg-white/[0.03] hover:bg-white/[0.06] border border-white/8 hover:border-[var(--citrus)]/30 rounded-xl transition-all hover:text-[var(--foreground)] cursor-pointer disabled:opacity-40"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="shrink-0 border-t border-white/8 px-4 py-4 md:px-8">
        <div className="max-w-3xl mx-auto">
          {selectedFile ? (
            <div className="mb-2 flex items-center gap-2 text-xs text-[var(--citrus)] px-1">
              <span className="truncate">{selectedFile.name}</span>
              <button
                type="button"
                onClick={() => setSelectedFile(null)}
                className="hover:text-white shrink-0 cursor-pointer"
                aria-label="Remove attachment"
              >
                ×
              </button>
            </div>
          ) : null}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="flex items-end gap-2 bg-[var(--surface-input)] border border-white/10 rounded-xl px-3 py-2 focus-within:border-[var(--citrus)]/45 transition-colors"
          >
            <input
              ref={fileInputRef}
              type="file"
              className="hidden"
              accept=".pdf,.docx,.xlsx,.pptx,.txt,.csv,.md,.png,.jpg,.jpeg,.webp"
              onChange={onFileSelect}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isSubmitting}
              className="w-9 h-9 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-[var(--muted)] hover:text-white shrink-0 cursor-pointer disabled:opacity-40"
              aria-label="Attach file"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path
                  d="M21.44 11.05l-8.49 8.49a5.5 5.5 0 01-7.78-7.78l8.49-8.49a3.5 3.5 0 014.95 4.95l-8.5 8.49a1.5 1.5 0 01-2.12-2.12l7.78-7.78"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
            <textarea
              ref={textareaRef}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Message your twin…"
              rows={1}
              disabled={isSubmitting}
              className="flex-1 bg-transparent text-[var(--foreground)] placeholder-[var(--muted)] resize-none text-sm focus:outline-none min-h-[40px] max-h-36 py-2 leading-relaxed"
              onInput={(e) => {
                const t = e.currentTarget;
                t.style.height = "auto";
                t.style.height = `${Math.min(t.scrollHeight, 144)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
            />
            <button
              type="submit"
              disabled={(!draft.trim() && !selectedFile) || isSubmitting}
              className="w-9 h-9 rounded-lg bg-[var(--citrus)] text-[var(--citrus-ink)] flex items-center justify-center disabled:opacity-30 shrink-0 cursor-pointer hover:brightness-110"
              aria-label="Send"
            >
              {isSubmitting ? (
                <span className="w-3.5 h-3.5 border-2 border-[var(--citrus-ink)]/30 border-t-[var(--citrus-ink)] rounded-full animate-spin" />
              ) : (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
                  <path
                    d="M7 11L12 6L17 11M12 18V7"
                    stroke="currentColor"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              )}
            </button>
          </form>
          <p className="text-center text-[10px] text-[var(--muted)] mt-2 font-mono-meta">
            Enter to send · Shift+Enter for a new line
          </p>
        </div>
      </div>
    </div>
  );
}
