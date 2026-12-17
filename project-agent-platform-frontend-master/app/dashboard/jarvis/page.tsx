'use client';
import { useState, useEffect, useRef, useCallback } from 'react';
import { useAuth } from '@/lib/AuthContext';
import { apiRequest } from '@/lib/api';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { SourcesStrip } from '../components/SourcesStrip';
import { FollowupsStrip } from '../components/FollowupsStrip';
import ThoughtBlock from '../components/ThoughtBlock';
import {
  isInternalPromptDump,
  preferRicherMessages,
  shouldHideChatMessage,
} from '../todos/messageUtilsCore';

interface Message {
  role: 'user' | 'assistant' | 'tool' | 'system';
  content: string;
  tool_calls?: any[];
  tokens?: number;
}

interface BackgroundTodo {
  id: number;
  title: string;
  status: string;
}

interface ChatSession {
  session_id: number | null;
  status: string;
  messages: Message[];
  todos: BackgroundTodo[];
  sources?: { title?: string; url: string }[];
  followups?: string[];
}

const SUGGESTIONS = [
  'Clear my inbox and reply to anything urgent',
  'Schedule a focus block on my calendar for tomorrow',
  'Monitor my emails for flight tickets and add them to my calendar',
  'Review my upcoming meetings and auto-decline any generic syncs',
];

function BeauAvatar({ isThinking }: { isThinking: boolean }) {
  return (
    <div className="relative flex-shrink-0">
      <div
        className={`w-9 h-9 rounded-full bg-[var(--citrus)] text-[var(--citrus-ink)] flex items-center justify-center font-bold text-sm ${
          isThinking ? "animate-status-breathe" : ""
        }`}
      >
        B
      </div>
      {isThinking && (
        <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 bg-[var(--amber-wait)] rounded-full border-2 border-[var(--surface-base)]" />
      )}
      {!isThinking && (
        <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 bg-[var(--citrus)] rounded-full border-2 border-[var(--surface-base)]" />
      )}
    </div>
  );
}


function renderContent(
  content: string,
  opts?: { thoughtSeconds?: number | null; thinkingActive?: boolean }
) {
  if (!content) return null;
  if (content.startsWith('[SYSTEM: PYTHON EXECUTION SUCCESS]')) {
    const out = content.replace('[SYSTEM: PYTHON EXECUTION SUCCESS]\n', '');
    return (
      <details className="mt-1 text-xs bg-black/30 border border-green-500/20 rounded-lg overflow-hidden">
        <summary className="px-3 py-1.5 cursor-pointer text-green-400 flex items-center gap-2 hover:bg-green-500/10">
          <span>⚡</span> Script Completed
        </summary>
        <pre className="p-3 text-gray-400 font-mono whitespace-pre-wrap max-h-48 overflow-y-auto text-xs">{out}</pre>
      </details>
    );
  }
  if (content.startsWith('[SYSTEM: PYTHON EXECUTION ERROR]')) {
    const out = content.replace('[SYSTEM: PYTHON EXECUTION ERROR]\nTraceback:\n', '');
    return (
      <details className="mt-1 text-xs bg-black/30 border border-red-500/20 rounded-lg overflow-hidden">
        <summary className="px-3 py-1.5 cursor-pointer text-red-400 flex items-center gap-2">
          <span>❌</span> Script Error
        </summary>
        <pre className="p-3 text-red-300 font-mono whitespace-pre-wrap max-h-48 overflow-y-auto text-xs">{out}</pre>
      </details>
    );
  }
  if (content.startsWith('[SYSTEM: PYTHON EXECUTION SUCCESS]') || content.startsWith('[SYSTEM: PYTHON EXECUTION ERROR]')) {
    // Already handled above
  } else if (content.includes('[System Update] Active Credentials:') && !content.includes('[User Reply]')) {
    return null;
  } else if (
    content.startsWith('[SYSTEM:') ||
    content.startsWith('System Rules:') ||
    isInternalPromptDump(content)
  ) {
    return null;
  }

  let c = content;
  if (c.includes('[User Reply]')) { const parts = c.split('[User Reply]'); c = parts[1]?.trim() || ''; }

  let thinkingContent = '';
  const thinkingMatch = c.match(/<thinking>([\s\S]*?)(?:<\/thinking>|$)/);
  if (thinkingMatch) {
    thinkingContent = thinkingMatch[1].trim();
    c = c.replace(/<thinking>[\s\S]*?(?:<\/thinking>|$)/, '').trim();
  }

  const markdownElement = c ? (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={{
      h1: (props: any) => <h1 className="text-xl font-bold mt-4 mb-2 text-white" {...props} />,
      h2: (props: any) => <h2 className="text-lg font-bold mt-4 mb-2 text-white" {...props} />,
      h3: (props: any) => <h3 className="text-base font-bold mt-3 mb-1 text-white" {...props} />,
      h4: (props: any) => <h4 className="text-sm font-bold mt-3 mb-1 text-gray-200" {...props} />,
      p: (props: any) => <p className="mb-3 last:mb-0 leading-relaxed" {...props} />,
      ul: (props: any) => <ul className="list-disc pl-5 mb-3 space-y-1" {...props} />,
      ol: (props: any) => <ol className="list-decimal pl-5 mb-3 space-y-1" {...props} />,
      li: (props: any) => <li className="pl-1" {...props} />,
      a: (props: any) => <a className="text-[var(--citrus)] hover:brightness-110 underline underline-offset-2" target="_blank" rel="noopener noreferrer" {...props} />,
      strong: (props: any) => <strong className="font-semibold text-white" {...props} />,
      table: (props: any) => <div className="overflow-x-auto mb-3"><table className="w-full text-left border-collapse text-sm" {...props} /></div>,
      th: (props: any) => <th className="border-b border-white/20 px-3 py-2 text-gray-200 font-semibold" {...props} />,
      td: (props: any) => <td className="border-b border-white/10 px-3 py-2 text-gray-300" {...props} />,
      code: ({ className, children, ...props }: any) => {
        const match = /language-(\w+)/.exec(className || '');
        const isBlock = match || String(children).includes('\n');
        return isBlock ? (
          <div className="bg-black/40 rounded-lg border border-white/10 overflow-hidden my-3">
            {match && <div className="bg-white/5 px-3 py-1.5 text-[10px] text-gray-400 uppercase tracking-wider font-semibold">{match[1]}</div>}
            <pre className="p-4 overflow-x-auto text-xs font-mono text-gray-300"><code className={className} {...props}>{children}</code></pre>
          </div>
        ) : <code className="bg-white/10 text-[var(--citrus)] px-1.5 py-0.5 rounded text-xs font-mono whitespace-nowrap" {...props}>{children}</code>;
      },
      pre: ({ children }: any) => <>{children}</>,
    }}>{c}</ReactMarkdown>
  ) : null;

  if (thinkingContent) {
    return (
      <div className="space-y-3">
        <ThoughtBlock
          active={Boolean(opts?.thinkingActive)}
          content={thinkingContent}
          elapsedSeconds={opts?.thoughtSeconds}
        />
        {markdownElement}
      </div>
    );
  }

  return markdownElement;
}

export default function BeauPage() {
  const { activeOrganization, user } = useAuth();
  const [session, setSession] = useState<ChatSession>({ session_id: null, status: 'idle', messages: [], todos: [] });
  const [input, setInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [elapsedSecs, setElapsedSecs] = useState<number | null>(null);
  const [lastThoughtSecs, setLastThoughtSecs] = useState<number | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const timerRef = useRef<NodeJS.Timeout | null>(null);
  const startTimeRef = useRef<number | null>(null);
  const fetchIdRef = useRef(0);

  const isRunning = ['EXECUTING', 'PENDING', 'PLANNING'].includes(session.status);

  const fetchSession = useCallback(async () => {
    if (!activeOrganization) return;
    const id = ++fetchIdRef.current;
    try {
      const data = await apiRequest('/api/v1/chat/session', { organizationId: activeOrganization.id.toString() });
      if (id !== fetchIdRef.current) return;
      setSession((prev) => {
        const merged = preferRicherMessages(prev.messages, data?.messages);
        return {
          ...data,
          messages: merged ?? data?.messages ?? [],
          // Keep optimistic local messages if server briefly returns empty mid-send
          status: data?.status || prev.status,
          session_id: data?.session_id ?? prev.session_id,
        };
      });
    } catch (e) { console.error(e); }
  }, [activeOrganization]);

  useEffect(() => {
    fetchSession();
    const p = setInterval(fetchSession, 1000);
    return () => clearInterval(p);
  }, [fetchSession]);

  useEffect(() => {
    if (isRunning) {
      if (!startTimeRef.current) startTimeRef.current = Date.now();
      timerRef.current = setInterval(() => {
        setElapsedSecs(Math.floor((Date.now() - startTimeRef.current!) / 1000));
      }, 1000);
    } else {
      if (startTimeRef.current) {
        setLastThoughtSecs(Math.floor((Date.now() - startTimeRef.current) / 1000));
      }
      if (timerRef.current) clearInterval(timerRef.current);
      startTimeRef.current = null;
      setElapsedSecs(null);
    }
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, [isRunning]);

  useEffect(() => {
    const el = messagesEndRef.current?.parentElement;
    if (!el || !messagesEndRef.current) return;
    const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (distFromBottom < 140) {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [JSON.stringify(session.messages)]);

  const send = async (text?: string) => {
    const msg = (text || input).trim();
    if ((!msg && !selectedFile) || !activeOrganization) return;
    setInput('');
    if (textareaRef.current) { textareaRef.current.style.height = 'auto'; }
    setIsSending(true);
    startTimeRef.current = Date.now();
    try {
      let sessionId = session.session_id;
      if (!sessionId) {
        const ensured = await apiRequest('/api/v1/chat/ensure', {
          method: 'POST',
          organizationId: activeOrganization.id.toString(),
        });
        sessionId = ensured?.session_id ?? null;
        if (sessionId) {
          setSession(prev => ({ ...prev, session_id: sessionId }));
        }
      }

      let finalMessage = msg;
      const fileBeingUploaded = selectedFile;
      if (fileBeingUploaded && sessionId) {
        const formData = new FormData();
        formData.append('file', fileBeingUploaded);
        formData.append('todo_id', String(sessionId));
        const uploadRes = await apiRequest('/api/v1/knowledge/documents', {
          method: 'POST',
          body: formData,
          organizationId: activeOrganization.id.toString(),
        });
        if (uploadRes?.document_status === 'FAILED') {
          throw new Error('Document processing failed');
        }
        const preview = (uploadRes?.text_preview || '').trim();
        const header = `[Attached Document: ${fileBeingUploaded.name}]`;
        const body = preview
          ? `${header}\n--- begin excerpt ---\n${preview}\n--- end excerpt ---\n\nUse the excerpt above (and search_knowledge if needed).`
          : `${header}\nDocument indexed. Use search_knowledge or seeded materials.`;
        finalMessage = msg ? `${body}\n\n${msg}` : body;
        setSelectedFile(null);
      }

      if (!finalMessage.trim()) return;

      setSession(prev => ({
        ...prev,
        status: 'EXECUTING',
        session_id: sessionId ?? prev.session_id,
        followups: [],
        messages: [...prev.messages, { role: 'user', content: finalMessage }],
      }));

      await apiRequest('/api/v1/chat/message', {
        method: 'POST',
        body: JSON.stringify({ message: finalMessage }),
        organizationId: activeOrganization.id.toString(),
      });
    } catch (e) {
      console.error(e);
    } finally {
      setIsSending(false);
    }
  };

  const resetSession = async () => {
    if (!activeOrganization) return;
    await apiRequest('/api/v1/chat/session', { method: 'DELETE', organizationId: activeOrganization.id.toString() }).catch(() => {});
    setSession({ session_id: null, status: 'idle', messages: [], todos: [] });
    setElapsedSecs(null);
  };

  const regenerate = async () => {
    if (!activeOrganization || isRunning || isSending) return;
    setIsSending(true);
    setSession(prev => ({ ...prev, status: 'EXECUTING', sources: [] }));
    startTimeRef.current = Date.now();
    try {
      await apiRequest('/api/v1/chat/regenerate', {
        method: 'POST',
        body: JSON.stringify({ directive: '' }),
        organizationId: activeOrganization.id.toString(),
      });
    } catch (e) {
      console.error(e);
    } finally {
      setIsSending(false);
    }
  };

  const displayMessages = session.messages.filter(m => {
    if (shouldHideChatMessage(m)) return false;
    const c = typeof m.content === 'string' ? m.content : '';
    if (!c && !m.tool_calls) return false;
    if (c.startsWith('[SYSTEM: WAITING') || c.startsWith('[SYSTEM: DOCUMENT')) return false;
    return true;
  });

  const lastIsStreaming = isRunning && displayMessages.length > 0 && displayMessages[displayMessages.length - 1]?.role === 'assistant';

  const totalSessionTokens = session.messages.reduce((acc, msg) => acc + (msg.tokens || 0), 0);

  const fmt = (s: number) => `${Math.floor(s / 60).toString().padStart(2, '0')}:${(s % 60).toString().padStart(2, '0')}`;

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[var(--surface-base)]">

      {/* Sidebar */}
      <aside className="w-64 flex-shrink-0 flex flex-col border-r border-white/8 overflow-hidden min-h-0 relative z-10 bg-[var(--surface-panel)]">
        <div className="p-5 border-b border-white/8">
          <div className="flex items-center gap-2 mb-1">
            <div className="w-7 h-7 rounded-lg bg-[var(--citrus)] text-[var(--citrus-ink)] flex items-center justify-center text-sm font-bold">
              B
            </div>
            <span className="text-[var(--foreground)] font-semibold text-sm">Beau</span>
          </div>
          <p className="text-[11px] text-[var(--muted)] font-mono-meta">Digital twin chat</p>
        </div>

        <div className="p-4 flex-1 overflow-y-auto min-h-0">
          <div className="mb-4 border border-white/8 rounded-lg p-3 flex flex-col items-center justify-center bg-[var(--surface-elevated)]">
            <span className="text-[10px] uppercase tracking-widest text-[var(--muted)] font-mono-meta mb-1">
              Lifetime tokens
            </span>
            <span className="text-lg font-semibold text-[var(--citrus)] font-mono-meta">
              {(user?.total_tokens_used || 0).toLocaleString()}
            </span>
          </div>
        </div>

        <div className="p-4 border-t border-white/8 space-y-1">
          <button
            onClick={resetSession}
            className="w-full text-left text-[11px] text-[var(--muted)] hover:text-white px-3 py-2 rounded-lg hover:bg-white/5 transition-all cursor-pointer"
          >
            New conversation
          </button>
          <a
            href="/dashboard/todos"
            className="block w-full text-left text-[11px] text-[var(--muted)] hover:text-white px-3 py-2 rounded-lg hover:bg-white/5 transition-all"
          >
            Task Board
          </a>
        </div>
      </aside>

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden">

        {/* Header */}
        <header className="flex items-center justify-between px-6 py-3.5 border-b border-white/8 bg-[var(--surface-base)]/90 shrink-0">
          <div className="flex items-center gap-3">
            <BeauAvatar isThinking={isRunning} />
            <div>
              <p className="text-[var(--foreground)] font-semibold text-sm flex items-center gap-2">
                Beau
                {totalSessionTokens > 0 && (
                  <span className="text-[10px] font-mono-meta text-[var(--citrus)] bg-[var(--citrus)]/10 px-1.5 py-0.5 rounded-md border border-[var(--citrus)]/20">
                    {totalSessionTokens.toLocaleString()} session
                  </span>
                )}
              </p>
              <p className="text-[11px] text-[var(--muted)]">
                {isRunning
                  ? `Working${elapsedSecs !== null ? ` · ${fmt(elapsedSecs)}` : "…"}`
                  : "Online"}
              </p>
            </div>
          </div>
          {isRunning && elapsedSecs !== null && (
            <span className="text-xs font-mono-meta text-[var(--amber-wait)] bg-[var(--amber-wait)]/10 border border-[var(--amber-wait)]/25 px-2.5 py-1 rounded-lg animate-status-breathe">
              {fmt(elapsedSecs)}
            </span>
          )}
        </header>

        {/* Messages */}
        <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-6 py-6 space-y-5">
          {displayMessages.length === 0 && !isRunning && (
            <div className="flex flex-col items-center justify-center h-full text-center pb-16 animate-fade-in">
              <div className="h-px w-12 bg-[var(--citrus)]/60 mb-5" aria-hidden />
              <h2 className="text-xl font-semibold text-[var(--foreground)] mb-2">
                Hello, {user?.username?.split(" ")[0] || "there"}
              </h2>
              <p className="text-[var(--muted)] text-sm max-w-xs mb-8">
                I&apos;m Beau. Ask casually — I&apos;ll use your connected apps when needed.
              </p>
              <div className="grid grid-cols-2 gap-2.5 max-w-sm w-full">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => send(s)}
                    className="p-3 text-left text-xs text-[var(--muted)] bg-white/[0.03] hover:bg-white/[0.06] border border-white/8 hover:border-[var(--citrus)]/30 rounded-xl transition-all hover:text-[var(--foreground)] cursor-pointer"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {displayMessages.map((msg, i) => {
            const content = typeof msg.content === 'string' ? msg.content : '';
            const isUser = msg.role === 'user';
            const isTool = msg.role === 'tool';
            const isAction = content.startsWith('[SYSTEM:');

            if (isTool || (isUser && isAction)) {
              const r = renderContent(content);
              return r ? <div key={i} className="flex justify-center">{r}</div> : null;
            }

            if (isUser) {
              return (
                <div key={i} className="flex justify-end">
                  <div className="max-w-[70%] bg-[var(--citrus)]/10 border border-[var(--citrus)]/25 text-[var(--foreground)] rounded-2xl rounded-tr-sm px-5 py-3.5 break-words overflow-hidden">
                    <p className="text-sm leading-relaxed whitespace-pre-wrap">{content}</p>
                  </div>
                </div>
              );
            }

            const isLatest = i === displayMessages.length - 1;
            const rendered = renderContent(content, {
              thoughtSeconds: isLatest && !isRunning ? lastThoughtSecs : undefined,
              thinkingActive: isLatest && isRunning,
            });
            return (
              <div key={i} className="flex gap-3 items-start">
                <BeauAvatar isThinking={false} />
                <div className={`max-w-[80%] bg-[var(--surface-elevated)] border rounded-2xl rounded-tl-sm px-5 py-3.5 text-sm text-[var(--foreground)] break-words overflow-hidden ${isLatest && lastIsStreaming ? 'border-[var(--citrus)]/30' : 'border-white/8'}`}>
                  {msg.tool_calls?.map((tc: any, idx: number) => (
                    <div key={idx} className="text-xs text-[var(--citrus)] bg-[var(--citrus)]/10 border border-[var(--citrus)]/20 px-3 py-1.5 rounded-lg mb-2 font-mono-meta flex items-center gap-2">
                      {tc.function?.name || tc.name}
                    </div>
                  ))}
                  {rendered}
                  {msg.tokens ? (
                    <div className="mt-2 flex justify-end">
                      <span className="text-[9px] font-mono-meta text-[var(--muted)] border border-white/10 px-1.5 py-0.5 rounded select-none">
                        {msg.tokens.toLocaleString()} tokens
                      </span>
                    </div>
                  ) : null}
                  {!isRunning &&
                    isLatest &&
                    msg.role === 'assistant' && (
                      <>
                        <SourcesStrip sources={session.sources} />
                        <FollowupsStrip
                          followups={session.followups}
                          disabled={isSending}
                          onPick={(t) => send(t)}
                        />
                        <div className="mt-2 flex justify-end">
                          <button
                            type="button"
                            onClick={() => regenerate()}
                            disabled={isSending}
                            className="text-[10px] text-[var(--muted)] hover:text-[var(--foreground)] border border-white/10 hover:border-white/20 px-2 py-1 rounded-md transition-colors disabled:opacity-40 cursor-pointer"
                          >
                            Regenerate
                          </button>
                        </div>
                      </>
                    )}
                  {isLatest && lastIsStreaming && <span className="inline-block w-1 h-4 bg-[var(--citrus)] ml-0.5 animate-pulse rounded-sm align-middle" />}
                </div>
              </div>
            );
          })}

          {isRunning && !lastIsStreaming && (
            <div className="flex gap-3 items-start">
              <BeauAvatar isThinking={true} />
              <div className="pt-2.5">
                <ThoughtBlock active elapsedSeconds={elapsedSecs} />
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        <div className="px-6 pb-6 pt-2 shrink-0">
          {selectedFile && (
            <div className="mb-2 flex items-center gap-2 text-xs text-gray-400 bg-white/4 border border-white/8 rounded-xl px-3 py-2">
              <span className="truncate flex-1">{selectedFile.name}</span>
              <button
                type="button"
                onClick={() => setSelectedFile(null)}
                className="text-gray-500 hover:text-white"
              >
                Remove
              </button>
            </div>
          )}
          <div className={`flex items-end gap-3 bg-[var(--surface-input)] border rounded-xl px-4 py-3 transition-all ${isRunning ? 'border-[var(--citrus)]/30' : 'border-white/8 focus-within:border-[var(--citrus)]/40'}`}>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.xlsx,.pptx,.txt,.csv,.md,.png,.jpg,.jpeg,.webp"
              className="hidden"
              onChange={e => {
                const f = e.target.files?.[0] || null;
                setSelectedFile(f);
                e.target.value = '';
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isSending}
              className="w-9 h-9 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-[var(--muted)] hover:text-white hover:bg-white/10 flex-shrink-0 disabled:opacity-40 cursor-pointer"
              title="Attach document"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path d="M21.44 11.05l-8.49 8.49a5.5 5.5 0 01-7.78-7.78l8.49-8.49a3.5 3.5 0 014.95 4.95l-8.5 8.49a1.5 1.5 0 01-2.12-2.12l7.78-7.78" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
            <textarea
              ref={textareaRef}
              value={input}
              onChange={e => setInput(e.target.value)}
              placeholder={isRunning ? 'Beau is working… type to interrupt' : 'Message Beau…'}
              rows={1}
              className="flex-1 bg-transparent text-[var(--foreground)] placeholder-[var(--muted)] resize-none text-sm focus:outline-none min-h-[24px] max-h-36 leading-relaxed"
              onInput={e => {
                const t = e.currentTarget;
                t.style.height = 'auto';
                t.style.height = Math.min(t.scrollHeight, 144) + 'px';
              }}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
              }}
            />
            <button
              onClick={() => send()}
              disabled={(!input.trim() && !selectedFile) || isSending}
              className="w-9 h-9 rounded-lg bg-[var(--citrus)] text-[var(--citrus-ink)] flex items-center justify-center disabled:opacity-30 disabled:cursor-not-allowed hover:brightness-110 transition-all flex-shrink-0 cursor-pointer"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <path d="M7 11L12 6L17 11M12 18V7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
          </div>
          <p className="text-center text-[10px] text-gray-600 mt-2">Beau can make mistakes. Verify important actions.</p>
        </div>
      </div>
    </div>
  );
}
