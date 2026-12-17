"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Drafts are plain text with single line breaks; markdown would merge those lines. */
function keepLineBreaks(text: string): string {
  return text.replace(/([^\n])\n(?!\n)/g, "$1  \n");
}

export default function PlanPanel({
  plans,
  activeIndex,
  onSelect,
  awaitingApproval,
}: {
  plans: string[];
  activeIndex: number;
  onSelect: (index: number) => void;
  awaitingApproval: boolean;
}) {
  if (plans.length === 0) return null;
  const safeIndex = Math.min(Math.max(activeIndex, 0), plans.length - 1);
  const isLatest = safeIndex === plans.length - 1;
  const status = !isLatest
    ? "Earlier draft"
    : awaitingApproval
      ? "Awaiting your approval"
      : "Approved plan";

  return (
    <div className="flex flex-col h-full bg-[var(--surface-panel)] border-l border-white/5 shadow-2xl overflow-hidden">
      <div className="px-6 py-4 border-b border-white/5 pr-24">
        <h2 className="text-xl font-bold text-white">Plan</h2>
        <span
          className={`text-xs uppercase tracking-wider ${
            isLatest && awaitingApproval ? "text-[var(--amber-wait)]" : "text-gray-400"
          }`}
        >
          {status}
        </span>
      </div>

      {plans.length > 1 && (
        <div className="flex bg-[var(--surface-base)] border-b border-white/5 overflow-x-auto scrollbar-hide">
          {plans.map((_, i) => (
            <button
              key={i}
              type="button"
              onClick={() => onSelect(i)}
              className={`px-4 py-2.5 text-sm font-medium whitespace-nowrap transition-colors cursor-pointer ${
                i === safeIndex
                  ? "text-[var(--citrus)] border-b-2 border-[var(--citrus)] bg-white/5"
                  : "text-gray-500 hover:text-gray-300 hover:bg-white/5"
              }`}
            >
              Draft {i + 1}
              {i === plans.length - 1 ? " · latest" : ""}
            </button>
          ))}
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-8 bg-[#14161c] text-slate-200 custom-scrollbar">
        <div className="markdown-body markdown-body--doc max-w-none">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{keepLineBreaks(plans[safeIndex])}</ReactMarkdown>
        </div>
      </div>
    </div>
  );
}
