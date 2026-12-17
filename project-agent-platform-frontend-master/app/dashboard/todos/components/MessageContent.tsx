"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "../messageUtils";

export type PlanCardState = "pending" | "latest" | "earlier";

const PLAN_CARD_LABEL: Record<PlanCardState, string> = {
  pending: "Plan awaiting approval",
  latest: "Plan",
  earlier: "Earlier draft",
};

const PLAN_PREVIEW_CHARS = 90;

function planPreview(draft: string): string {
  const line =
    draft
      .split("\n")
      .map((l) => l.replace(/[*>#_`]/g, "").trim())
      .find(Boolean) || "Plan";
  return line.length > PLAN_PREVIEW_CHARS ? `${line.slice(0, PLAN_PREVIEW_CHARS - 1)}…` : line;
}

export function renderMessageContent(
  msg: ChatMessage & { content?: unknown },
  planState: PlanCardState = "pending",
  planIndex = 0
) {
  const content =
    typeof msg.content === "string" ? msg.content : JSON.stringify(msg.content);

  if (
    content.startsWith("[SYSTEM: COMPLETION SUCCESS]") ||
    content.startsWith("[SYSTEM: RESULT REJECTED]") ||
    content.startsWith("[SYSTEM: DOCUMENT ERROR]") ||
    content.startsWith("[SYSTEM: FIX THIS]")
  ) {
    return null;
  }
  if (content.startsWith("[SYSTEM: API SUCCESS]")) {
    return (
      <div className="flex items-center text-green-400 bg-green-400/10 px-3 py-2 rounded-lg border border-green-400/20 text-xs mt-2">
        <span className="mr-2" aria-hidden>
          ⚡
        </span>{" "}
        API Request Completed Successfully
      </div>
    );
  }
  if (content.startsWith("[SYSTEM: PYTHON EXECUTION SUCCESS]")) {
    return (
      <details className="mt-2 text-xs bg-[var(--surface-elevated)] border border-white/10 rounded-lg overflow-hidden max-w-full">
        <summary className="px-3 py-2 cursor-pointer text-green-400 bg-green-400/10 flex items-center hover:bg-green-400/20 transition-colors">
          <span className="mr-2" aria-hidden>
            ⚡
          </span>{" "}
          Python Script Completed
        </summary>
        <div className="p-3 text-gray-400 font-mono whitespace-pre-wrap max-h-64 overflow-y-auto break-all">
          {content.replace("[SYSTEM: PYTHON EXECUTION SUCCESS]\nOutput:\n", "")}
        </div>
      </details>
    );
  }
  if (content.startsWith("[SYSTEM: PYTHON EXECUTION ERROR]")) {
    return (
      <details className="mt-2 text-xs bg-[var(--surface-elevated)] border border-white/10 rounded-lg overflow-hidden max-w-full">
        <summary className="px-3 py-2 cursor-pointer text-red-400 bg-red-400/10 flex items-center hover:bg-red-400/20 transition-colors">
          <span className="mr-2" aria-hidden>
            ❌
          </span>{" "}
          Python Script Failed
        </summary>
        <div className="p-3 text-red-300 font-mono whitespace-pre-wrap max-h-64 overflow-y-auto break-all">
          {content.replace("[SYSTEM: PYTHON EXECUTION ERROR]\nTraceback:\n", "")}
        </div>
      </details>
    );
  }
  if (content.startsWith("[SYSTEM: DELEGATION SUCCESS]")) {
    return (
      <div className="flex items-center text-blue-400 bg-blue-400/10 px-3 py-2 rounded-lg border border-blue-400/20 text-xs mt-2">
        <span className="mr-2" aria-hidden>
          🔄
        </span>{" "}
        Subagent Completed Task
      </div>
    );
  }
  if (content.startsWith("[SYSTEM: WAITING FOR INTEGRATION")) {
    return null;
  }
  if (content.startsWith("[SYSTEM: WAITING FOR USER APPROVAL]")) {
    const draft = content.replace("[SYSTEM: WAITING FOR USER APPROVAL]", "").trim();
    return (
      <button
        type="button"
        onClick={() =>
          window.dispatchEvent(new CustomEvent("twin:open-plan", { detail: { index: planIndex } }))
        }
        className={`w-full max-w-lg text-left bg-[var(--amber-wait)]/10 hover:bg-[var(--amber-wait)]/15 border border-[var(--amber-wait)]/30 rounded-xl px-4 py-3 text-sm cursor-pointer transition-colors ${
          planState === "earlier" ? "opacity-60" : ""
        }`}
      >
        <div className="font-mono-meta text-[var(--amber-wait)] text-[10px] uppercase tracking-wider mb-1">
          {PLAN_CARD_LABEL[planState]} · Draft {planIndex + 1}
        </div>
        <div className="text-[var(--foreground)] truncate">{planPreview(draft)}</div>
        <div className="text-xs text-[var(--muted)] mt-1">View on the right →</div>
      </button>
    );
  }
  if (content.startsWith("[SYSTEM: CAPABILITY SUCCESS]")) {
    const head = content.split("\n")[0].replace("[SYSTEM: CAPABILITY SUCCESS] ", "");
    const link = content.match(/https?:\/\/\S+/)?.[0]?.replace(/[.,)]+$/, "");
    return (
      <details className="mt-2 text-xs bg-emerald-500/10 border border-emerald-500/25 rounded-lg overflow-hidden max-w-full">
        <summary className="px-3 py-2 cursor-pointer text-emerald-300 flex items-center gap-2 hover:bg-emerald-500/15">
          <span aria-hidden>⚡</span>
          <span className="truncate">{head}</span>
        </summary>
        <div className="p-3 text-gray-400 font-mono whitespace-pre-wrap max-h-48 overflow-y-auto break-all border-t border-emerald-500/20">
          {link && (
            <div className="mb-2 text-emerald-300/90 font-sans">
              <a href={link} target="_blank" rel="noreferrer" className="underline">
                {link}
              </a>
            </div>
          )}
          {content}
        </div>
      </details>
    );
  }
  if (content.startsWith("[SYSTEM: DOCUMENT SAVED]")) {
    const titleMatch = content.match(/Title:\s*(.+)/i);
    const title = titleMatch?.[1]?.trim() || "Document";
    return (
      <button
        type="button"
        onClick={() => {
          if (typeof window !== "undefined") {
            window.dispatchEvent(new CustomEvent("twin:open-doc-panel"));
          }
        }}
        className="flex items-center gap-3 text-left text-emerald-300 bg-emerald-500/10 hover:bg-emerald-500/15 px-4 py-3 rounded-xl border border-emerald-500/25 text-sm mt-2 max-w-lg cursor-pointer transition-colors w-full"
      >
        <span className="text-lg" aria-hidden>
          📄
        </span>
        <div className="min-w-0 flex-1">
          <div className="font-semibold text-emerald-200 truncate">{title}</div>
          <div className="text-xs text-emerald-400/80">Open in document panel →</div>
        </div>
      </button>
    );
  }

  return (
    <div className="markdown-body markdown-body--chat">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ node, ...props }) => <p className="mb-2 last:mb-0" {...props} />,
          ul: ({ node, ...props }) => (
            <ul className="list-disc pl-4 mb-2 space-y-1" {...props} />
          ),
          ol: ({ node, ...props }) => (
            <ol className="list-decimal pl-4 mb-2 space-y-1" {...props} />
          ),
          li: ({ node, ...props }) => <li className="pl-1" {...props} />,
          h1: ({ node, ...props }) => (
            <h1 className="text-xl font-bold mb-2 mt-4 first:mt-0" {...props} />
          ),
          h2: ({ node, ...props }) => (
            <h2 className="text-lg font-bold mb-2 mt-4 first:mt-0" {...props} />
          ),
          h3: ({ node, ...props }) => (
            <h3 className="text-md font-bold mb-2 mt-3 first:mt-0" {...props} />
          ),
          pre: ({ children }: any) => <>{children}</>,
          code: ({ node, className, children, ...props }: any) => {
            const match = /language-(\w+)/.exec(className || "");
            const isBlock = match || String(children).includes("\n");
            return isBlock ? (
              <div className="bg-[var(--surface-base)] rounded-md border border-white/10 overflow-hidden my-3">
                {match && (
                  <div className="bg-white/5 px-3 py-1 text-xs text-gray-400 border-b border-white/5 uppercase tracking-wider">
                    {match[1]}
                  </div>
                )}
                <pre className="p-3 overflow-x-auto text-xs font-mono text-gray-300">
                  <code className={className} {...props}>
                    {children}
                  </code>
                </pre>
              </div>
            ) : (
              <code
                className="bg-white/10 text-brand-300 px-1 py-0.5 rounded text-xs font-mono"
                {...props}
              >
                {children}
              </code>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
