"use client";

export type WebSource = { title?: string; url: string };

export function SourcesStrip({ sources }: { sources?: WebSource[] | null }) {
  const list = (sources || []).filter((s) => s?.url?.startsWith("http"));
  if (!list.length) return null;
  return (
    <div className="mt-3 pt-2 border-t border-white/10">
      <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1.5 font-semibold">
        Sources
      </div>
      <ul className="space-y-1">
        {list.map((s) => (
          <li key={s.url} className="text-xs truncate">
            <a
              href={s.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sky-400 hover:text-sky-300 hover:underline"
            >
              {s.title || s.url}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}
