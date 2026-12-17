"use client";

export function FollowupsStrip({
  followups,
  onPick,
  disabled,
}: {
  followups?: string[] | null;
  onPick: (text: string) => void;
  disabled?: boolean;
}) {
  const list = (followups || []).filter((s) => typeof s === "string" && s.trim().length >= 4);
  if (!list.length) return null;
  return (
    <div className="mt-3 pt-2 border-t border-white/10">
      <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1.5 font-semibold">
        Suggested
      </div>
      <div className="flex flex-wrap gap-2">
        {list.map((s) => (
          <button
            key={s}
            type="button"
            disabled={disabled}
            onClick={() => onPick(s)}
            className="text-left text-xs text-gray-300 bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 rounded-xl px-3 py-2 transition-colors disabled:opacity-40 max-w-full"
          >
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}
