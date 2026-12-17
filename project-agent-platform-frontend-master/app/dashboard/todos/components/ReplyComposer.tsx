"use client";

import { RefObject } from "react";
import type { Todo } from "../types";
import { canAttachFiles, canStopChat, isRunningStatus } from "../types";

export default function ReplyComposer({
  selectedTodo,
  replyText,
  setReplyText,
  selectedFile,
  setSelectedFile,
  fileInputRef,
  onFileSelect,
  onReply,
  onApprove,
  onConnect,
  onStop,
  isReplying,
  isApproving,
  isConnecting,
  isStopping,
}: {
  selectedTodo: Todo;
  replyText: string;
  setReplyText: (v: string) => void;
  selectedFile: File | null;
  setSelectedFile: (f: File | null) => void;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onFileSelect: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onReply: () => void;
  onApprove: () => void;
  onConnect: (provider: string) => void;
  onStop: () => void;
  isReplying: boolean;
  isApproving: boolean;
  isConnecting: boolean;
  isStopping: boolean;
}) {
  const attachOk = canAttachFiles(selectedTodo.status);
  const running = isRunningStatus(selectedTodo.status);
  const showStop = canStopChat(selectedTodo.status);
  const livePhase = selectedTodo.output?.live_status?.phase;
  const disabledReason = running
    ? livePhase === "tool"
      ? "Running a tool…"
      : livePhase === "preparing_tools"
        ? "Preparing tools…"
        : "Execution in progress…"
    : null;

  return (
    <div className="shrink-0 border-t border-white/5 bg-gradient-to-t from-[var(--surface-base)] via-[var(--surface-base)] to-transparent pt-4 pb-5 px-4 md:px-8">
      <div className="max-w-4xl mx-auto flex flex-col relative gap-3">
        {selectedTodo.status === "WAITING_FOR_APPROVAL" && (
          <div className="bg-[var(--amber-wait)]/10 border border-[var(--amber-wait)]/30 p-4 rounded-xl flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="text-[var(--amber-wait)] font-semibold text-sm">
                Approval needed
              </div>
              <div className="text-[var(--muted)] text-xs truncate">
                Review the plan. Optional notes below, then approve.
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={onStop}
                disabled={isStopping || isApproving || isReplying}
                className="py-2 px-4 text-sm rounded-lg border border-white/15 text-[var(--muted)] hover:text-white hover:border-white/30 disabled:opacity-50 cursor-pointer"
              >
                {isStopping ? "Stopping…" : "Stop"}
              </button>
              <button
                type="button"
                onClick={onApprove}
                disabled={isApproving || isReplying || isStopping}
                className="glass-button disabled:opacity-50 py-2 px-5 text-sm"
              >
                {isApproving ? "Approving…" : "Approve & proceed"}
              </button>
            </div>
          </div>
        )}

        {selectedTodo.status === "WAITING_FOR_INTEGRATION" &&
          selectedTodo.output?.provider && (
            <div className="bg-[var(--coral)]/10 border border-[var(--coral)]/30 p-4 rounded-xl flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="text-[var(--coral)] font-semibold text-sm">Connect required</div>
                <div className="text-[var(--muted)] text-xs truncate">
                  Needs access to {selectedTodo.output.provider} to continue.
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={onStop}
                  disabled={isStopping || isConnecting}
                  className="py-2 px-4 text-sm rounded-lg border border-white/15 text-[var(--muted)] hover:text-white hover:border-white/30 disabled:opacity-50 cursor-pointer"
                >
                  {isStopping ? "Stopping…" : "Stop"}
                </button>
                <button
                  type="button"
                  onClick={() => onConnect(selectedTodo.output!.provider)}
                  disabled={isConnecting || isStopping}
                  className="bg-[var(--coral)] text-white font-semibold py-2 px-5 rounded-lg text-sm disabled:opacity-50 cursor-pointer"
                >
                  {isConnecting ? "Connecting…" : "Connect"}
                </button>
              </div>
            </div>
          )}

        <div className="relative flex flex-col bg-[var(--surface-input)] border border-white/10 rounded-xl overflow-hidden focus-within:border-[var(--citrus)]/50 transition-colors">
          {selectedFile && (
            <div className="px-5 pt-3 pb-1 flex items-center text-xs text-[var(--citrus)]">
              <span className="truncate">{selectedFile.name}</span>
              <button
                type="button"
                onClick={() => setSelectedFile(null)}
                className="ml-2 hover:text-white shrink-0 cursor-pointer"
                aria-label="Remove attachment"
              >
                ×
              </button>
            </div>
          )}
          <div className="flex items-end w-full">
            <textarea
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
              placeholder={
                attachOk
                  ? selectedTodo.status === "WAITING_FOR_APPROVAL"
                    ? "Optional score/notes, then Approve…"
                    : "Message the assistant… (Shift+Enter for new line)"
                  : disabledReason || "Execution in progress…"
              }
              className="w-full bg-transparent text-white px-5 py-4 focus:outline-none resize-none max-h-48 min-h-[56px] text-sm"
              disabled={!attachOk}
              aria-label="Message the assistant"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (selectedTodo.status === "WAITING_FOR_APPROVAL") onApprove();
                  else if (
                    ["WAITING_FOR_REPLY", "COMPLETED", "FAILED", "CANCELLED"].includes(
                      selectedTodo.status
                    )
                  )
                    onReply();
                }
              }}
            />
            <div className="p-2 flex space-x-2">
              {showStop && (
                <button
                  type="button"
                  aria-label="Stop chat"
                  title="Stop"
                  onClick={onStop}
                  disabled={isStopping}
                  className="bg-white/5 hover:bg-red-500/20 text-gray-300 hover:text-red-300 border border-white/10 hover:border-red-400/40 w-10 h-10 rounded-xl flex items-center justify-center transition-all disabled:opacity-50 cursor-pointer"
                >
                  {isStopping ? (
                    <span className="text-[10px] font-bold">…</span>
                  ) : (
                    <svg
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="currentColor"
                      aria-hidden
                    >
                      <rect x="6" y="6" width="12" height="12" rx="1.5" />
                    </svg>
                  )}
                </button>
              )}
              <input
                ref={fileInputRef}
                type="file"
                className="hidden"
                accept=".pdf,.docx,.xlsx,.pptx,.txt,.csv,.md,.png,.jpg,.jpeg,.webp"
                onChange={onFileSelect}
                disabled={!attachOk || isReplying}
              />
              <button
                type="button"
                aria-label="Attach file"
                title="Attach PDF, Word, TXT, CSV, or Markdown"
                onClick={() => fileInputRef.current?.click()}
                disabled={!attachOk || isReplying}
                className={`bg-white/5 hover:bg-white/10 text-gray-400 hover:text-white w-10 h-10 rounded-xl flex items-center justify-center transition-all ${
                  !attachOk || isReplying ? "opacity-50 cursor-not-allowed" : "cursor-pointer"
                }`}
              >
                <svg
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden
                >
                  <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"></path>
                </svg>
              </button>
              <button
                type="button"
                aria-label={
                  selectedTodo.status === "WAITING_FOR_APPROVAL" ? "Approve" : "Send message"
                }
                onClick={() =>
                  selectedTodo.status === "WAITING_FOR_APPROVAL" ? onApprove() : onReply()
                }
                disabled={
                  isReplying ||
                  isApproving ||
                  isStopping ||
                  (selectedTodo.status !== "WAITING_FOR_APPROVAL" &&
                    !replyText.trim() &&
                    !selectedFile) ||
                  !attachOk
                }
                className="bg-white hover:bg-gray-200 disabled:bg-gray-600 disabled:opacity-50 text-black w-10 h-10 rounded-xl flex items-center justify-center transition-all disabled:cursor-not-allowed"
              >
                {isReplying ? (
                  <span className="text-xs font-bold">…</span>
                ) : (
                  <svg
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    xmlns="http://www.w3.org/2000/svg"
                    aria-hidden
                  >
                    <path
                      d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                )}
              </button>
            </div>
          </div>
        </div>
        <div className="text-center text-[10px] text-gray-500">
          {disabledReason || "AI can make mistakes. Check important changes."}
        </div>
      </div>
    </div>
  );
}
