"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { MEDICAL, Ticket, Tracker } from "@/components/tickets";
import { Arrow, dateTime, Field, Loading, Problem, Status } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

export default function TicketPage() {
  const id = useSearchParams().get("id") ?? "";
  const { user } = useAuth();
  // Simple polling keeps the status live for patients and staff
  const { data: t, error, reload, setData } = useApi<Ticket>(`/tickets/${encodeURIComponent(id)}`, 4000);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const patient = user!.role === "patient";
  const act = async (path: string, method: string, body?: unknown) => {
    setBusy(true);
    setProblem("");
    try {
      setData(await apiRequest<Ticket>(`/tickets/${id}${path}`, method, body));
      return true;
    } catch (e) {
      setProblem((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (!t) return <Loading error={error} retry={reload} />;
  return (
    <>
      <div className="pt-8 pb-10">
        <Link href="/tickets/" className="text-[15px] underline underline-offset-4">{patient ? "My tickets" : "All tickets"}</Link>
        <h1 className="title mt-5">{t.subject}</h1>
        <p className="mt-3 text-soft">{t.id} · {t.category} · for {t.patient_name}{t.raised_by_name !== t.patient_name && `, raised by ${t.raised_by_name}`}</p>
      </div>
      {t.emergency && <p role="alert" className="mb-8 border-l-2 border-berry pl-4 font-normal text-berry">{patient ? <>This may be an emergency. <a href="tel:112" className="underline underline-offset-4">Call 112 now</a>. Please do not wait for a reply.</> : "This message mentions a possible emergency. Contact the patient now."}</p>}
      <div className="grid gap-x-20 gap-y-14 lg:grid-cols-[1.6fr_1fr]">
        <div>
          {patient && <div className="mb-12"><Tracker t={t} /></div>}
          <section aria-label="Conversation" className="space-y-7">
            <Message name={t.raised_by_name} at={t.created_at} body={t.description} own={patient} />
            {t.messages.map((m) => <Message key={m.id} name={m.name} at={m.at} body={m.body} own={patient ? m.from === "patient" : m.from !== "patient"} note={m.draft_use ? `Curo draft, ${m.draft_use}` : undefined} />)}
          </section>
          <div className="mt-10">
            <Problem>{problem}</Problem>
            {patient ? <FollowUp key={t.messages.length} t={t} busy={busy} act={act} /> : t.status === "Resolved" ? (
              <div className="flex flex-wrap items-center gap-5 bg-mist p-7"><p className="flex-1">This ticket is resolved.</p><button disabled={busy} onClick={() => act("", "PATCH", { status: "Open" })} className="btn btn-sm">Reopen</button></div>
            ) : <Composer key={`${t.messages.length}-${t.status === "Open"}`} t={t} busy={busy} act={act} />}
          </div>
        </div>
        <aside className="space-y-10">
          {!patient && <Manage t={t} busy={busy} act={act} />}
          <section>
            <h2 className="head">Activity</h2>
            <p className="mt-1 text-sm text-soft">Created {dateTime(t.created_at)}. Last updated {dateTime(t.updated_at)}.</p>
            <ol className="mt-5 border-l border-line pl-6">
              {[...t.events].reverse().map((e, i) => (
                <li key={e.at + i} className="relative pb-5"><span aria-hidden className={`absolute top-[8px] -left-[28.5px] h-2 w-2 rounded-full ${i ? "bg-[#b9bfbf]" : "bg-green"}`} /><p className="font-normal">{e.text}</p><time dateTime={e.at} className="text-sm text-soft">{dateTime(e.at)}</time></li>
              ))}
            </ol>
          </section>
        </aside>
      </div>
    </>
  );
}

function Message({ name, at, body, own, note }: { name: string; at: string; body: string; own: boolean; note?: string }) {
  return (
    <article className={`max-w-[92%] px-6 py-5 ${own ? "ml-auto bg-sage" : "bg-mist"}`}>
      <p className="flex flex-wrap justify-between gap-x-6 text-sm"><span className="font-medium">{name}</span><time dateTime={at} className="text-soft">{dateTime(at)}</time></p>
      <p className="mt-2 whitespace-pre-line break-words leading-relaxed">{body}</p>
      {note && <p className="mt-3 text-[13px] text-soft">{note}</p>}
    </article>
  );
}

type Act = (path: string, method: string, body?: unknown) => Promise<boolean>;

function FollowUp({ t, busy, act }: { t: Ticket; busy: boolean; act: Act }) {
  const [body, setBody] = useState("");
  return (
    <form onSubmit={(e) => { e.preventDefault(); act("/message", "POST", { body }); }} className="space-y-4">
      {t.status === "Replied" && <div className="flex flex-wrap items-center gap-4 bg-sage p-6"><p className="flex-1 font-normal">Did this solve it?</p><button type="button" disabled={busy} onClick={() => act("", "PATCH", { status: "Resolved" })} className="btn btn-sm btn-green">Yes, mark resolved</button></div>}
      <Field label={t.status === "Resolved" ? "Need more help? Write here to reopen this ticket" : "Add a message"}><textarea required minLength={2} maxLength={4000} rows={3} value={body} onChange={(e) => setBody(e.target.value)} className="input" /></Field>
      <button disabled={busy || body.trim().length < 2} className="btn btn-sm">Send message</button>
    </form>
  );
}

const DRAFT = { ai: "Drafted by Curo", faq: "Drafted from a help article, without AI", template: "Starter reply" };

/** The human check: staff read, edit and send. */
function Composer({ t, busy, act }: { t: Ticket; busy: boolean; act: Act }) {
  const [body, setBody] = useState(t.draft?.body ?? "");
  const touched = useRef(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const stamp = t.draft?.at;
  useEffect(() => {
    // A draft that arrives late must not wipe out what staff already typed
    if (!touched.current && t.draft) setBody(t.draft.body);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stamp]);
  useEffect(() => {
    if (area.current) area.current.style.height = `${Math.max(230, area.current.scrollHeight + 2)}px`;
  }, [body]);
  const gap = body.match(/\[(Write your advice here|name)\]/);
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-4">
        <h2 className="head">Your reply</h2>
        {t.queue === "support" && <button disabled={busy} onClick={async () => { touched.current = false; await act("/draft", "POST"); }} className="text-[15px] underline underline-offset-4">{busy ? "Working…" : "Write a new draft"}</button>}
      </div>
      <textarea ref={area} aria-label="Reply to patient" value={body} maxLength={4000} onChange={(e) => { touched.current = true; setBody(e.target.value); }} placeholder={t.draft ? "" : t.status === "Open" ? "Curo is writing a draft…" : "Write another message"} className="input" />
      {t.draft && (
        <div className="mt-2 space-y-1 text-sm text-soft">
          <p><span className="font-normal text-green">{DRAFT[t.draft.mode]}</span>{t.draft.note && `. ${t.draft.note}`}</p>
          {!!t.draft.sources.length && <p>Based on: {t.draft.sources.map((s, i) => <span key={s.id}>{i > 0 && ", "}<a href={`/help/#${s.id}`} target="_blank" className="underline underline-offset-4">{s.title}</a></span>)}</p>}
        </div>
      )}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button disabled={busy || !!gap || body.trim().length < 2} onClick={() => act("/reply", "POST", { body })} className="btn btn-green">Send reply <Arrow /></button>
        <button disabled={busy || !!gap || body.trim().length < 2} onClick={() => act("/reply", "POST", { body, resolve: true })} className="btn">Send and resolve</button>
        {gap && <p className="text-sm text-clay">Replace {gap[0]} before sending.</p>}
      </div>
    </div>
  );
}

function Manage({ t, busy, act }: { t: Ticket; busy: boolean; act: Act }) {
  const router = useRouter();
  const { user } = useAuth();
  const support = t.queue === "support";
  const staff = useApi<{ id: string; name: string }[]>(support ? "/tickets/staff" : null);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState("");
  const answer = [...t.messages].reverse().find((m) => m.from === "support" || m.from === "admin");
  const escalate = async () => {
    try {
      await apiRequest(`/tickets/${t.id}/escalate`, "POST");
      router.push("/tickets/");
    } catch (e) {
      setError((e as Error).message);
      setConfirm(false);
    }
  };
  return (
    <section>
      <div className="flex items-baseline justify-between gap-4"><h2 className="head">Ticket</h2><Status value={t.status} /></div>
      <div className="mt-4 space-y-5">
        {support ? (
          <Field label="Assigned to">
            <select disabled={busy} value={t.assigned_to ?? ""} onChange={(e) => act("", "PATCH", { assigned_to: e.target.value })} className="input">
              <option value="">Nobody yet</option>{staff.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
        ) : <Link href={`/patient/?id=${t.patient_id}`} className="go">Open {t.patient_name}&rsquo;s record <Arrow /></Link>}
        {t.status !== "Resolved" && !!t.messages.length && <button disabled={busy} onClick={() => act("", "PATCH", { status: "Resolved" })} className="btn btn-sm w-full">Mark resolved</button>}
        {support && (confirm ? (
          <div className="bg-mist p-5"><p>This goes to the patient&rsquo;s own doctor, and you will no longer see it.</p><div className="mt-4 flex gap-3"><button onClick={escalate} className="btn btn-sm btn-green">Pass to doctor</button><button onClick={() => setConfirm(false)} className="btn btn-sm">Cancel</button></div></div>
        ) : <button onClick={() => setConfirm(true)} className="btn btn-sm w-full">Medical question? Pass to doctor</button>)}
        {support && answer && user!.role !== "doctor" && t.category !== MEDICAL && (
          <Link href={`/knowledge/?question=${encodeURIComponent(t.subject)}&category=${encodeURIComponent(t.category)}&from=${t.id}`} className="btn btn-sm w-full">Save answer as help article</Link>
        )}
        <Problem>{error}</Problem>
      </div>
    </section>
  );
}
