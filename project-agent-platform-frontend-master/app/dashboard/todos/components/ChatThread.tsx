"use client";

import { RefObject } from "react";
import DraggableStickyNote from "@/components/DraggableStickyNote";
import type { Todo } from "../types";
import { StatusPill } from "@/components/ui";
import {
  displayTodoTitle,
  formatElapsed,
  isRunningStatus,
  resolveWorkspaceDocLink,
  todoSenderEmail,
} from "../types";
import {
  isPlanCard,
  messageKey,
  prepareThreadMessages,
  resolveDocuments,
} from "../messageUtils";
import ThinkingBubble from "./ThinkingBubble";
import { renderMessageContent, type PlanCardState } from "./MessageContent";
import { SourcesStrip } from "../../components/SourcesStrip";
import { FollowupsStrip } from "../../components/FollowupsStrip";

/** Server wrappers around what the owner typed — show only the owner's words. */
const OWNER_TEXT_MARKERS = ["[User Reply]", "[Owner feedback on the plan]"];

export default function ChatThread({
  selectedTodo,
  elapsedSeconds,
  messagesEndRef,
  showStickyNote,
  onCloseSticky,
  onToggleSidebar,
  onRegenerate,
  isRegenerating,
  onFollowup,
  onOpenDocPanel,
  hasLocalDocs,
  blockedSenders = [],
  onToggleBlockSender,
}: {
  selectedTodo: Todo;
  elapsedSeconds: number | null;
  messagesEndRef: RefObject<HTMLDivElement | null>;
  showStickyNote: boolean;
  onCloseSticky: () => void;
  onToggleSidebar: () => void;
  onRegenerate?: () => void;
  isRegenerating?: boolean;
  onFollowup?: (text: string) => void;
  onOpenDocPanel?: () => void;
  hasLocalDocs?: boolean;
  blockedSenders?: string[];
  onToggleBlockSender?: (email: string) => void;
}) {
  const senderEmail = todoSenderEmail(selectedTodo);
  const senderBlocked = Boolean(senderEmail) && blockedSenders.includes(senderEmail);
  const running = isRunningStatus(selectedTodo.status);
  const docs = resolveDocuments(selectedTodo.output);
  const driveLink = resolveWorkspaceDocLink(selectedTodo);
  const prepared = prepareThreadMessages(selectedTodo.output?.messages, {
    running,
    liveStatus: selectedTodo.output?.live_status,
    status: selectedTodo.status,
    finalResponse: selectedTodo.output?.response?.final_response,
    documents: docs,
  });

  const planPositions = prepared.filteredMsgs.flatMap((m, idx) => (isPlanCard(m.content) ? [idx] : []));
  const lastPlanIndex = planPositions[planPositions.length - 1] ?? -1;
  const planOrdinal = (idx: number) => Math.max(planPositions.indexOf(idx), 0);
  const planCardState = (idx: number): PlanCardState => {
    if (idx !== lastPlanIndex) return "earlier";
    return selectedTodo.status === "WAITING_FOR_APPROVAL" ? "pending" : "latest";
  };

  const fmt = formatElapsed(elapsedSeconds);
  const showDocBtn = Boolean(hasLocalDocs || docs.length > 0);

  return (
    <>
      <div className="p-4 border-b border-white/8 flex items-center justify-between bg-[var(--surface-panel)]/90 shrink-0 z-10 gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <button
            type="button"
            className="lg:hidden shrink-0 w-9 h-9 rounded-lg bg-white/5 text-[var(--muted)] hover:text-white cursor-pointer"
            aria-label="Open task list"
            onClick={onToggleSidebar}
          >
            ☰
          </button>
          <h3 className="text-lg font-semibold text-[var(--foreground)] truncate">
            {displayTodoTitle(selectedTodo)}
          </h3>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {senderEmail && onToggleBlockSender ? (
            <button
              type="button"
              onClick={() => onToggleBlockSender(senderEmail)}
              title={
                senderBlocked
                  ? `Mail from ${senderEmail} is ignored — click to allow again`
                  : `Ignore future mail from ${senderEmail}`
              }
              className={
                senderBlocked
                  ? "text-[11px] font-mono-meta uppercase tracking-wider px-2.5 py-1 rounded-md bg-red-500/15 border border-red-500/30 text-red-300 hover:bg-red-500/25 cursor-pointer"
                  : "text-[11px] font-mono-meta uppercase tracking-wider px-2.5 py-1 rounded-md bg-white/5 border border-white/10 text-[var(--muted)] hover:text-red-300 hover:border-red-500/40 cursor-pointer"
              }
            >
              {senderBlocked ? "Sender blocked" : "Block sender"}
            </button>
          ) : null}
          {showDocBtn && onOpenDocPanel ? (
            <button
              type="button"
              onClick={onOpenDocPanel}
              className="text-[11px] font-mono-meta uppercase tracking-wider px-2.5 py-1 rounded-md bg-white/5 border border-white/10 text-[var(--muted)] hover:text-[var(--foreground)] hover:border-[var(--citrus)]/40 cursor-pointer"
            >
              Document
            </button>
          ) : null}
          {driveLink ? (
            <a
              href={driveLink}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[11px] font-mono-meta uppercase tracking-wider px-2.5 py-1 rounded-md bg-[var(--citrus)]/15 border border-[var(--citrus)]/30 text-[var(--citrus)] hover:bg-[var(--citrus)]/25 cursor-pointer"
            >
              Open Drive
            </a>
          ) : null}
          {running && fmt && (
            <span className="text-xs font-mono-meta text-[var(--amber-wait)] bg-[var(--amber-wait)]/10 border border-[var(--amber-wait)]/25 px-2 py-1 rounded-md animate-status-breathe">
              <span className="sr-only">Elapsed </span>
              {fmt}
            </span>
          )}
          {!running && selectedTodo.status === "COMPLETED" && fmt && (
            <span className="text-xs font-mono-meta text-emerald-400 bg-emerald-400/10 border border-emerald-400/20 px-2 py-1 rounded-md">
              <span className="sr-only">Completed in </span>
              {fmt}
            </span>
          )}
          <StatusPill status={selectedTodo.status} />
        </div>
      </div>

      <div
        className="flex-1 min-h-0 overflow-y-auto overscroll-contain p-4 space-y-6"
        role="log"
        aria-relevant="additions"
      >
        <div className="flex justify-end">
          <div className="max-w-[80%] bg-[var(--citrus)]/10 border border-[var(--citrus)]/25 text-[var(--foreground)] rounded-2xl rounded-tr-none px-5 py-4">
            <div className="font-mono-meta text-[var(--citrus)] text-[10px] mb-1 uppercase tracking-wider">
              You
            </div>
            <div className="whitespace-pre-wrap text-sm">
              {(selectedTodo.description && selectedTodo.description.trim()) ||
                selectedTodo.title}
            </div>
          </div>
        </div>

        {prepared.filteredMsgs.map((msg, i) => {
          let content = msg.content;
          if (content === null || content === undefined) content = "";
          else if (typeof content !== "string") content = JSON.stringify(content);

          for (const marker of OWNER_TEXT_MARKERS) {
            if (typeof content === "string" && content.includes(marker)) {
              content = content.split(marker).pop()?.trim() || content;
            }
          }

          const isUser = msg.role === "user";
          const isTool = msg.role === "tool";
          const isAction =
            typeof content === "string" && content.startsWith("[SYSTEM:");

          // Bare tool rows (non-approval) are already filtered; approval/docs stay
          if (isTool && !isAction) return null;

          if (!isUser && !isTool && !String(content).trim()) {
            return null;
          }

          // Approval / wait / system cards stay centered in the thread
          if ((isUser && isAction) || (isTool && isAction)) {
            return (
              <div key={messageKey(msg, i)} className="flex justify-center my-4">
                {renderMessageContent({ ...msg, content }, planCardState(i), planOrdinal(i))}
              </div>
            );
          }

          return (
            <div
              key={messageKey(msg, i)}
              className={`flex ${isUser ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] px-5 py-4 rounded-2xl text-sm ${
                  isUser
                    ? "bg-white/8 border border-white/12 text-[var(--foreground)] rounded-tr-none"
                    : "bg-[var(--surface-elevated)] border border-white/8 text-[var(--foreground)] rounded-tl-none"
                }`}
              >
                <div
                  className={`font-mono-meta text-[10px] mb-1 uppercase tracking-wider ${
                    isUser ? "text-[var(--muted)]" : "text-[var(--citrus)]/80"
                  }`}
                >
                  {isUser ? "You" : "Twin"}
                </div>
                {content ? (
                  <div className="mb-2">{renderMessageContent({ ...msg, content })}</div>
                ) : null}
              </div>
            </div>
          );
        })}

        {prepared.finalClose && (
          <div className="flex justify-start">
            <div className="max-w-[80%] bg-[var(--surface-elevated)] border border-white/5 text-gray-200 rounded-2xl rounded-tl-none px-5 py-4 text-sm">
              <div className="font-semibold text-gray-400 text-xs mb-1 uppercase tracking-wider">
                Twin
              </div>
              <div className="whitespace-pre-wrap">{prepared.finalClose}</div>
              <SourcesStrip
                sources={
                  Array.isArray(selectedTodo.output?.sources)
                    ? selectedTodo.output.sources
                    : null
                }
              />
              {onFollowup && (
                <FollowupsStrip
                  followups={
                    Array.isArray(selectedTodo.output?.followups)
                      ? selectedTodo.output.followups
                      : null
                  }
                  disabled={!!isRegenerating || running}
                  onPick={onFollowup}
                />
              )}
              {onRegenerate && !running && (
                <div className="mt-2 flex justify-end">
                  <button
                    type="button"
                    onClick={onRegenerate}
                    disabled={!!isRegenerating}
                    className="text-[10px] text-gray-500 hover:text-gray-300 border border-white/10 hover:border-white/20 px-2 py-1 rounded-md transition-colors disabled:opacity-40"
                  >
                    Regenerate
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {!prepared.finalClose &&
          !running &&
          onRegenerate &&
          ["COMPLETED", "FAILED", "WAITING_FOR_REPLY"].includes(selectedTodo.status) && (
            <div className="flex justify-end px-1">
              <button
                type="button"
                onClick={onRegenerate}
                disabled={!!isRegenerating}
                className="text-[10px] text-gray-500 hover:text-gray-300 border border-white/10 hover:border-white/20 px-2 py-1 rounded-md transition-colors disabled:opacity-40"
              >
                Regenerate
              </button>
            </div>
          )}

        {!prepared.finalClose &&
          !running &&
          Array.isArray(selectedTodo.output?.sources) &&
          selectedTodo.output.sources.length > 0 && (
            <div className="flex justify-start">
              <div className="max-w-[80%] bg-[var(--surface-elevated)] border border-white/5 text-gray-200 rounded-2xl rounded-tl-none px-5 py-3 text-sm">
                <SourcesStrip sources={selectedTodo.output.sources} />
              </div>
            </div>
          )}

        {selectedTodo.status === "FAILED" && (
          <div className="flex justify-center">
            <div className="bg-red-500/10 border border-red-500/30 text-red-400 px-4 py-3 rounded-xl text-xs font-mono max-w-full overflow-x-auto">
              {typeof selectedTodo.error_message === "string"
                ? selectedTodo.error_message
                : JSON.stringify(selectedTodo.error_message, null, 2)}
            </div>
          </div>
        )}

        {prepared.showThinking && (
          <ThinkingBubble
            active={running}
            message={prepared.thinkingLabel}
            streamingText={prepared.streamingText}
            steps={prepared.thinkingSteps}
            elapsedSeconds={elapsedSeconds}
          />
        )}

        <div ref={messagesEndRef} />
      </div>

      {showStickyNote &&
        (() => {
          const checklist = (selectedTodo?.plan_data?.checklist || []).filter(
            (item: any) => {
              const task = String(item?.task || "").toLowerCase();
              return (
                task &&
                !task.includes("fast path") &&
                !task.includes("direct personal assistant execution")
              );
            }
          );
          if (!checklist.length) return null;
          return (
            <div className="hidden md:block">
              <DraggableStickyNote checklist={checklist} onClose={onCloseSticky} />
            </div>
          );
        })()}
    </>
  );
}
