"use client";

/* Extended from the original chat page (dashboard/jarvis): same session, send, regenerate and reset flow,
   with record cards, live ticket status, family context and a confirmation step added. */
import { ArrowUp, RotateCcw, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";
import { date, first, Problem, Status } from "./ui";

interface Action {
  type: "ticket" | "doctor"; status: "waiting" | "sending" | "sent" | "cancelled"; subject: string; description: string; category?: string;
  person: string; doctors?: { id: string; name: string; specialty: string }[]; doctor_id?: string; ticket_id?: string; sent_to?: string;
}
interface Message {
  id: string; role: "user" | "assistant"; content: string; mode?: string; person?: string; emergency?: boolean; followups?: string[];
  cards?: { type: string; person: string; items: any[] }[]; sources?: { id: string; title: string }[]; action?: Action | null;
}

const MODE: Record<string, string> = {
  ai: "AI answer, based on our help articles",
  offline: "Answered from help articles and your records, without AI",
  safety: "Safety rule, not AI",
};

export default function CuroChat({ compact = false, onClose }: { compact?: boolean; onClose?: () => void }) {
  const { person, people } = useAuth();
  const [messages, setMessages] = useState<Message[] | null>(null);
  const [input, setInput] = useState("");
  const [waiting, setWaiting] = useState("");
  const [error, setError] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    apiRequest<{ messages: Message[] }>("/chat/ensure", "POST").then((d) => setMessages(d.messages)).catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [messages, waiting]);

  const run = async (path: string, body?: unknown, method = "POST") => {
    setError("");
    try {
      setMessages((await apiRequest<{ messages: Message[] }>(path, method, body)).messages);
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    }
  };
  const send = async (text = input) => {
    const message = text.trim();
    if (!message || waiting) return;
    setWaiting(message);
    setInput("");
    if (box.current) box.current.style.height = "auto";
    if (!(await run("/chat/message", { message, patient_id: person?.id ?? "" }))) setInput(message);
    setWaiting("");
    box.current?.focus();
  };
  const regenerate = async () => {
    setWaiting(" ");
    await run("/chat/regenerate");
    setWaiting("");
  };

  const child = people.find((p) => p.relationship !== "Me");
  const ideas = ["Show my prescriptions", child ? `Show ${first(child.name)}'s visits` : "Show my visits", "What is the status of my tickets?", "Who can see my records?"];
  const last = messages?.[messages.length - 1];

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className={`flex items-center justify-between gap-4 border-b border-line ${compact ? "px-6 py-4" : "pb-5"}`}>
        <div>
          <p className={compact ? "sub" : "head"}>Curo</p>
          <p className="text-sm text-soft">Help with records, tickets and the hospital. Not medical advice.</p>
        </div>
        <div className="flex gap-4">
          {!!messages?.length && <button onClick={() => run("/chat/session", undefined, "DELETE")} title="Start over" aria-label="Start over"><RotateCcw size={18} strokeWidth={1.4} /></button>}
          {onClose && <button onClick={onClose} aria-label="Close Curo"><X size={21} strokeWidth={1.4} /></button>}
        </div>
      </div>

      <div ref={list} aria-live="polite" className={`min-h-0 flex-1 space-y-6 overflow-y-auto py-6 ${compact ? "px-6" : "pr-2"}`}>
        {messages?.length === 0 && !waiting && (
          <div className="rise py-4">
            <p className={compact ? "head" : "title"}>Hello{people[0] ? `, ${first(people[0].name)}` : ""}. What do you need?</p>
            <div className="mt-6 flex flex-wrap gap-2.5">
              {ideas.map((s) => <button key={s} onClick={() => send(s)} className="chip">{s}</button>)}
            </div>
          </div>
        )}
        {messages?.map((m) => m.role === "user" ? <Mine key={m.id} text={m.content} /> : (
          <div key={m.id} className="rise max-w-[94%]">
            <div className={`prose-chat ${m.emergency ? "border-l-2 border-berry pl-4 text-berry font-normal" : ""}`}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
            </div>
            {m.emergency && <a href="tel:112" className="btn btn-sm mt-4">Call 112</a>}
            {m.cards?.map((c, i) => <Card key={i} card={c} />)}
            {m.action && <Draft key={m.action.status} id={m.id} action={m.action} act={run} />}
            {!!m.sources?.length && (
              <p className="mt-3 text-sm text-soft">From: {m.sources.map((s, i) => <span key={s.id}>{i > 0 && ", "}<Link href={`/help/#${s.id}`} className="underline underline-offset-4">{s.title}</Link></span>)}</p>
            )}
            {m === last && !waiting && !!m.followups?.length && (
              <div className="mt-4 flex flex-wrap gap-2">{m.followups.map((f) => <button key={f} onClick={() => send(f)} className="chip whitespace-normal text-left">{f}</button>)}</div>
            )}
            {m.mode && MODE[m.mode] && (
              <p className="mt-2 text-[13px] text-soft">
                {MODE[m.mode]}
                {m === last && m.mode === "ai" && !waiting && m.action?.status !== "sent" && <> · <button onClick={regenerate} className="underline underline-offset-4">Try again</button></>}
              </p>
            )}
          </div>
        ))}
        {waiting.trim() && <Mine text={waiting} />}
        {waiting && <p role="status" className="text-soft"><span className="dot-live mr-2 inline-block h-2 w-2 rounded-full bg-green" />Curo is checking…</p>}
        <Problem>{error}</Problem>
      </div>

      <form onSubmit={(e) => { e.preventDefault(); send(); }} className={compact ? "px-6 pb-5" : ""}>
        <div className="flex items-end gap-3 rounded-[26px] border border-ink/50 py-2 pr-2 pl-5 focus-within:border-green">
          <textarea ref={box} value={input} rows={1} maxLength={1500} aria-label="Message Curo"
            placeholder={person && person.relationship !== "Me" ? `Ask about ${first(person.name)}…` : "I'm looking for…"}
            onChange={(e) => { setInput(e.target.value); e.target.style.height = "auto"; e.target.style.height = `${Math.min(e.target.scrollHeight, 130)}px`; }}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }}
            className="max-h-32 flex-1 resize-none bg-transparent py-2 leading-relaxed outline-none placeholder:text-[#737b7d]" />
          <button disabled={!input.trim() || !!waiting} aria-label="Send" className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-green text-white">
            <ArrowUp size={19} strokeWidth={1.6} />
          </button>
        </div>
      </form>
    </div>
  );
}

function Mine({ text }: { text: string }) {
  return <p className="ml-auto w-fit max-w-[85%] whitespace-pre-wrap break-words rounded-[20px] rounded-br-[4px] bg-sage px-5 py-3">{text}</p>;
}

function Card({ card }: { card: NonNullable<Message["cards"]>[number] }) {
  return (
    <div className="mt-4">
      <p className="tag text-green">{card.person}</p>
      <ul className="rows mt-2">
        {card.items.map((x) => (
          <li key={x.visit_id ?? x.ticket_id} className="py-3">
            {card.type === "tickets" ? (
              <Link href={`/ticket/?id=${x.ticket_id}`} className="flex items-start justify-between gap-4">
                <span><span className="font-normal">{x.subject}</span><br /><span className="text-sm text-soft">{x.ticket_id} · {x.person}</span></span>
                <Status value={x.status} />
              </Link>
            ) : (
              <>
                <p className="text-sm text-soft">{date(x.date)} · {x.doctor}</p>
                <p className="whitespace-pre-line font-normal">{card.type === "visits" ? x.reason : x.text}</p>
              </>
            )}
          </li>
        ))}
      </ul>
      {card.type !== "tickets" && <Link href="/history/" className="mt-3 inline-block text-sm underline underline-offset-4">Open full history</Link>}
    </div>
  );
}

/** Nothing is sent until the patient reads this and presses send. */
function Draft({ id, action, act }: { id: string; action: Action; act: (path: string, body: unknown) => Promise<boolean> }) {
  const [subject, setSubject] = useState(action.subject);
  const [description, setDescription] = useState(action.description);
  const [doctor, setDoctor] = useState(action.doctor_id ?? "");
  const [busy, setBusy] = useState(false);
  if (action.status === "cancelled") return <p className="mt-3 text-sm text-soft">Draft discarded. Nothing was sent.</p>;
  if (action.status === "sent")
    return <p className="mt-4 bg-sage px-5 py-4">Sent{action.sent_to ? ` to ${action.sent_to}` : " to the support team"}. <Link href={`/ticket/?id=${action.ticket_id}`} className="font-normal underline underline-offset-4">Track {action.ticket_id}</Link></p>;
  const go = async (choice: string) => {
    setBusy(true);
    await act(`/chat/actions/${id}`, { choice, subject, description, doctor_id: doctor });
    setBusy(false);
  };
  return (
    <div className="mt-4 space-y-4 bg-mist p-5">
      <p className="tag text-clay">Draft for {action.person}, not sent yet</p>
      {action.type === "doctor" && (
        <label className="field"><span>Doctor</span>
          <select value={doctor} onChange={(e) => setDoctor(e.target.value)} className="input">
            {action.doctors?.map((d) => <option key={d.id} value={d.id}>{d.name}, {d.specialty}</option>)}
          </select>
        </label>
      )}
      <label className="field"><span>Subject</span><input value={subject} maxLength={120} onChange={(e) => setSubject(e.target.value)} className="input" /></label>
      <label className="field"><span>Message</span><textarea value={description} maxLength={3000} rows={3} onChange={(e) => setDescription(e.target.value)} className="input bg-white" /></label>
      <div className="flex gap-3">
        <button disabled={busy} onClick={() => go("send")} className="btn btn-sm btn-green">Send</button>
        <button disabled={busy} onClick={() => go("cancel")} className="btn btn-sm">Discard</button>
      </div>
    </div>
  );
}
