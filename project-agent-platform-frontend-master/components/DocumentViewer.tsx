import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface Document {
  title: string;
  content_type: string;
  content: string;
}

interface DocumentViewerProps {
  documents: Document[];
}

export default function DocumentViewer({ documents }: DocumentViewerProps) {
  const [activeIndex, setActiveIndex] = useState(0);

  if (!documents || documents.length === 0) return null;

  const safeIndex = Math.min(Math.max(activeIndex, 0), documents.length - 1);
  const doc = documents[safeIndex];
  if (!doc) return null;

  const handleDownload = () => {
    const blob = new Blob([doc.content], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const ext =
      doc.content_type === "markdown"
        ? "md"
        : doc.content_type === "html"
          ? "html"
          : doc.content_type === "code"
            ? "txt"
            : "txt";
    a.download = `${doc.title.replace(/\s+/g, "_").toLowerCase()}.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex flex-col h-full bg-[var(--surface-panel)] border-l border-white/5 shadow-2xl overflow-hidden relative">
      {documents.length > 1 && (
        <div className="flex bg-[var(--surface-base)] border-b border-white/5 overflow-x-auto scrollbar-hide">
          {documents.map((d, i) => (
            <button
              key={`${d.title}-${i}`}
              type="button"
              onClick={() => setActiveIndex(i)}
              className={`px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors ${
                i === safeIndex
                  ? "text-brand-400 border-b-2 border-brand-400 bg-white/5"
                  : "text-gray-500 hover:text-gray-300 hover:bg-white/5"
              }`}
            >
              {d.title}
            </button>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between px-6 py-4 border-b border-white/5 bg-[var(--surface-panel)]">
        <div>
          <h2 className="text-xl font-bold text-white">{doc.title}</h2>
          <span className="text-xs text-gray-400 uppercase tracking-wider">
            {doc.content_type}
          </span>
        </div>
        <button
          type="button"
          onClick={handleDownload}
          aria-label={`Download ${doc.title}`}
          className="flex items-center space-x-2 bg-white/10 hover:bg-white/20 text-white px-4 py-2 rounded-lg transition-colors text-sm font-medium"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden>
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="2"
              d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
            ></path>
          </svg>
          <span>Download</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-8 bg-[#14161c] text-slate-200 shadow-inner custom-scrollbar">
        {doc.content_type === "markdown" ? (
          <div className="markdown-body markdown-body--doc max-w-none">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                h1: ({ node, ...props }) => (
                  <h1 className="text-3xl font-bold mb-4 mt-6 first:mt-0 text-white" {...props} />
                ),
                h2: ({ node, ...props }) => (
                  <h2 className="text-2xl font-bold mb-3 mt-5 first:mt-0 text-white" {...props} />
                ),
                h3: ({ node, ...props }) => (
                  <h3 className="text-xl font-bold mb-3 mt-4 first:mt-0 text-slate-100" {...props} />
                ),
                p: ({ node, ...props }) => (
                  <p className="mb-4 leading-relaxed text-slate-300" {...props} />
                ),
                ul: ({ node, ...props }) => (
                  <ul className="list-disc pl-6 mb-4 space-y-2 text-slate-300" {...props} />
                ),
                ol: ({ node, ...props }) => (
                  <ol className="list-decimal pl-6 mb-4 space-y-2 text-slate-300" {...props} />
                ),
                li: ({ node, ...props }) => <li className="pl-1" {...props} />,
                pre: ({ children }: any) => <>{children}</>,
                code: ({ node, className, children, ...props }: any) => {
                  const match = /language-(\w+)/.exec(className || "");
                  const isBlock = match || String(children).includes("\n");
                  return isBlock ? (
                    <div className="bg-[var(--surface-base)] rounded-lg overflow-hidden my-6 shadow-md border border-white/10">
                      {match && (
                        <div className="bg-white/5 px-4 py-2 text-xs text-gray-400 font-mono border-b border-white/10 uppercase tracking-widest">
                          {match[1]}
                        </div>
                      )}
                      <pre className="p-4 overflow-x-auto text-sm font-mono text-gray-300">
                        <code className={className} {...props}>
                          {children}
                        </code>
                      </pre>
                    </div>
                  ) : (
                    <code
                      className="bg-white/10 text-brand-300 px-1.5 py-0.5 rounded text-sm font-mono"
                      {...props}
                    >
                      {children}
                    </code>
                  );
                },
              }}
            >
              {doc.content}
            </ReactMarkdown>
          </div>
        ) : doc.content_type === "html" ? (
          <div
            className="prose-invert max-w-none text-slate-300"
            dangerouslySetInnerHTML={{ __html: doc.content }}
          />
        ) : doc.content_type === "code" ? (
          <pre className="p-4 bg-[var(--surface-base)] text-gray-100 rounded-lg overflow-x-auto text-sm font-mono border border-white/10 shadow-md">
            <code>{doc.content}</code>
          </pre>
        ) : (
          <div className="whitespace-pre-wrap font-mono text-sm leading-relaxed text-slate-300">
            {doc.content}
          </div>
        )}
      </div>
    </div>
  );
}
