"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PatientRecord } from "@/components/Timeline";
import { TicketRow, TicketList } from "@/components/tickets";
import { Arrow, Code, date, dateTime, Dialog, Empty, Field, first, Go, Loading, Opening, Problem, Status } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

export default function Home() {
  const { user } = useAuth();
  return user!.role === "patient" ? <PatientHome /> : user!.role === "doctor" ? <DoctorHome /> : <StaffHome />;
}

/* ---------- Patient ---------- */

interface Consent { id: string; doctor_id: string; doctor_name: string; specialty: string; given_by_name: string; given_at: string; withdrawn_at: string | null; status: string }

function PatientHome() {
  const { person, people, setPerson } = useAuth();
  const id = person!.id;
  const { data, error, reload } = useApi<PatientRecord>(`/records/patients/${id}`);
  const tickets = useApi<TicketList>(`/tickets?patient_id=${id}`, 8000);
  const seen = useApi<{ id: string; at: string; user_name: string; role: string; action: string; allowed: boolean; session?: string }[]>(`/records/patients/${id}/access-log`, 15000);
  const consents = useApi<Consent[]>(`/records/patients/${id}/consents`);
  const [asking, setAsking] = useState(false);
  const [stopping, setStopping] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [code, setCode] = useState<{ code: string; patient_id: string; expires_at: string } | null>(null);
  const [problem, setProblem] = useState("");
  const me = person!.relationship === "Me";
  const name = first(person!.name);

  const stop = async (doctorId: string) => {
    setProblem("");
    try {
      await apiRequest(`/records/patients/${id}/consents/${doctorId}`, "DELETE");
      setStopping("");
      consents.reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  const getCode = async () => {
    setProblem("");
    setAsking(false);
    try {
      setCode(await apiRequest(`/records/patients/${id}/visit-code`, "POST", { consent: true }));
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  if (!data) return <Loading error={error} retry={reload} />;
  const last = data.visits.find((v) => v.status === "completed");
  const rx = data.visits.find((v) => v.prescription);
  const open = tickets.data?.tickets.filter((t) => t.status !== "Resolved").slice(0, 3);
  return (
    <>
      <Opening title={me ? `Hello, ${name}` : `${name}'s health`} action={<button onClick={() => setAsking(true)} className="btn btn-green">Get visit code <Arrow /></button>}>
        Patient ID <b>{id}</b>. Seeing a new doctor? Show them this ID and a visit code.
      </Opening>
      <Problem>{problem}</Problem>
      {asking && <ConsentDialog name={me ? "" : name} onClose={() => setAsking(false)} onAgree={getCode} />}
      {code && (
        <Dialog title={`Visit code for ${name}`} onClose={() => setCode(null)}>
          <Code code={code.code} patientId={code.patient_id} expires={code.expires_at}>Show this to the doctor you are seeing. It lets them open {me ? "your" : `${name}'s`} record and write in it.</Code>
        </Dialog>
      )}

      <div className="grid gap-x-16 gap-y-14 lg:grid-cols-[1.5fr_1fr]">
        <section className="bg-mist p-7 md:p-12">
          {last ? (
            <>
              <p className="tag text-clay">last visit, {date(last.date)}</p>
              <h2 className="title mt-3">{last.reason}</h2>
              <p className="mt-3 text-soft">{last.doctor_name}, {last.specialty}</p>
              <p className="mt-6 max-w-xl text-[17px] leading-relaxed">{last.notes}</p>
              <div className="mt-8"><Link href="/history/" className="btn">See full history <Arrow /></Link></div>
            </>
          ) : (
            <><h2 className="title">No visits yet</h2><p className="mt-4 max-w-md">At the first visit, press Get visit code and show it to the doctor. The notes will appear here.</p></>
          )}
        </section>
        <section>
          <div className="flex items-baseline justify-between gap-4"><h2 className="head">Latest prescription</h2>{rx && <Go href="/history/?show=rx">All</Go>}</div>
          {rx ? (
            <><ul className="rows mt-5">{rx.prescription.split("\n").map((l, i) => <li key={i} className="py-4 font-normal">{l}</li>)}</ul><p className="mt-3 text-sm text-soft">{rx.doctor_name}, {date(rx.date)}</p></>
          ) : <p className="mt-5 text-soft">None saved yet.</p>}
          <div className="mt-12 flex items-baseline justify-between gap-4"><h2 className="head">Open tickets</h2><Go href="/new-ticket/">New</Go></div>
          <div className="rows mt-5">{open?.length ? open.map((t) => <TicketRow key={t.id} t={t} />) : <p className="py-4 text-soft">{tickets.data ? "Nothing waiting." : "Loading…"}</p>}</div>
        </section>
      </div>

      <section className="mt-24">
        <div className="flex items-baseline justify-between gap-4"><h2 className="title">Family</h2><Go href="/family/">Open Family Lobby</Go></div>
        <div className="mt-8 grid gap-px sm:grid-cols-2 lg:grid-cols-4">
          {people.map((p) => (
            <button key={p.id} onClick={() => { setPerson(p.id); window.scrollTo({ top: 0, behavior: "smooth" }); }} aria-pressed={p.id === id} className={`p-7 text-left transition-colors ${p.id === id ? "bg-sage" : "bg-mist hover:bg-sage"}`}>
              <span className="tag text-green">{p.relationship}</span>
              <span className="head mt-1 block">{first(p.name)}</span>
              <span className="mt-4 block text-[15px] text-soft">{p.last_visit ? `Last visit ${date(p.last_visit.date)}` : "No visits yet"}</span>
            </button>
          ))}
        </div>
      </section>

      <section className="mt-24 grid gap-10 lg:grid-cols-[1fr_1.5fr]">
        <div><h2 className="title">Doctors with {me ? "your" : `${name}'s`} consent</h2><p className="mt-4 max-w-sm">No doctor can read this record until you agree. You can stop access at any time, and it takes effect at once.</p></div>
        <ul className="rows">
          {consents.data?.length ? consents.data.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4">
              <span><span className="font-normal">{c.doctor_name}</span> <span className="text-soft">{c.specialty}</span><br />
                <span className="text-sm text-soft">{c.given_by_name} agreed on {dateTime(c.given_at)}{c.withdrawn_at && `, stopped on ${dateTime(c.withdrawn_at)}`}</span></span>
              {c.status !== "active" ? <span className="tag text-soft">Access stopped</span> : stopping === c.id ? (
                <span className="flex gap-2"><button onClick={() => stop(c.doctor_id)} className="btn btn-sm border-berry text-berry">Yes, stop</button><button onClick={() => setStopping("")} className="btn btn-sm">Keep</button></span>
              ) : <button onClick={() => setStopping(c.id)} className="btn btn-sm">Stop access</button>}
            </li>
          )) : <li className="py-4 text-soft">{consents.data ? "No doctor has access." : "Loading…"}</li>}
        </ul>
      </section>

      <section className="mt-24 grid gap-10 lg:grid-cols-[1fr_1.5fr]">
        <div><h2 className="title">Who opened {me ? "your" : "this"} record</h2><p className="mt-4 max-w-sm">Every view is written down with its time and sign-in number, and so is every refused attempt.</p>{(seen.data?.length ?? 0) > 6 && <button onClick={() => setShowAll(!showAll)} className="btn btn-sm mt-5">{showAll ? "Show fewer" : `Show all ${seen.data!.length}`}</button>}</div>
        <ul className="rows">
          {seen.data?.length ? (showAll ? seen.data : seen.data.slice(0, 6)).map((r) => (
            <li key={r.id} className="flex items-baseline justify-between gap-6 py-4">
              <span><span className="font-normal">{r.user_name}</span> <span className={r.allowed ? "text-soft" : "text-berry"}>{r.action}{!r.allowed && ", refused"}</span></span>
              <span className="shrink-0 text-right text-sm text-soft"><time dateTime={r.at}>{dateTime(r.at)}</time>{r.session && <><br />{r.session}</>}</span>
            </li>
          )) : <li className="py-4 text-soft">{seen.data ? "Nobody else has opened it yet." : "Loading…"}</li>}
        </ul>
      </section>
    </>
  );
}

/** The patient reads and agrees before a code exists. */
function ConsentDialog({ name, onClose, onAgree }: { name: string; onClose: () => void; onAgree: () => void }) {
  const { data, error } = useApi<{ text: string }>("/records/consent-text");
  const [agreed, setAgreed] = useState(false);
  return (
    <Dialog title={name ? `Share ${name}'s record with a doctor` : "Share your record with a doctor"} onClose={onClose}>
      <p>You will get a code for one doctor. Using it lets them read {name ? `${name}'s` : "your"} record.</p>
      <label className="mt-6 flex gap-3 bg-mist p-5"><input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-1 h-5 w-5 shrink-0 accent-green" /><span>{data?.text ?? (error || "Loading…")}</span></label>
      <button disabled={!agreed || !data} onClick={onAgree} className="btn btn-green mt-6 w-full">I agree, show the code</button>
      <p className="mt-4 text-sm text-soft">Your agreement is saved with the doctor&rsquo;s name and the time.</p>
    </Dialog>
  );
}

/* ---------- Doctor ---------- */

function DoctorHome() {
  const { user } = useAuth();
  const router = useRouter();
  const patients = useApi<{ id: string; name: string; last_visit: string; last_reason: string; open: number; consent: boolean }[]>("/records/patients");
  const questions = useApi<TicketList>("/tickets?status=Open", 8000);
  const [form, setForm] = useState({ patient_id: "", code: "", reason: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const checkIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const visit = await apiRequest<{ patient_id: string }>("/records/check-in", "POST", form);
      router.push(`/patient/?id=${visit.patient_id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };
  return (
    <>
      <Opening title={`Good to see you, ${user!.name}`}>{user!.specialty}, {user!.clinic}</Opening>
      <div className="grid gap-x-20 gap-y-14 lg:grid-cols-[1fr_1.3fr]">
        <form onSubmit={checkIn} className="space-y-6 self-start bg-mist p-7 md:p-11">
          <h2 className="head">Check a patient in</h2>
          <p>Ask for their patient ID and the 6-digit code in their app. The code proves the patient has agreed. Every time you open their record, it is logged under your name.</p>
          <Field label="Patient ID"><input required value={form.patient_id} onChange={(e) => setForm({ ...form, patient_id: e.target.value.toUpperCase() })} placeholder="CURA-1001" maxLength={20} autoComplete="off" className="input" /></Field>
          <Field label="Visit code"><input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.replace(/\D/g, "").slice(0, 6) })} placeholder="000000" inputMode="numeric" pattern="\d{6}" title="6 digits" autoComplete="off" className="input text-2xl tracking-[0.2em]" /></Field>
          <Field label="Reason for visit"><input required minLength={2} maxLength={160} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} className="input" /></Field>
          <Problem>{error}</Problem>
          <button disabled={busy} className="btn btn-green">Start visit <Arrow /></button>
        </form>
        <div className="space-y-14">
          <section>
            <div className="flex items-baseline justify-between gap-4"><h2 className="head">Your patients</h2><Go href="/patients/">All patients</Go></div>
            <div className="rows mt-5">
              {!patients.data ? <Loading error={patients.error} retry={patients.reload} /> : patients.data.length === 0 ? <p className="py-5 text-soft">Patients appear here after their first visit.</p> :
                patients.data.slice(0, 5).map((p) => (
                  <Link key={p.id} href={`/patient/?id=${p.id}`} className="rowlink flex items-baseline justify-between gap-6 py-4">
                    <span><span className="sub">{p.name}</span><br /><span className="text-soft">{p.last_reason}</span></span>
                    <span className="shrink-0 text-sm text-soft">{!p.consent ? <span className="text-berry">Consent withdrawn</span> : p.open ? <span className="text-clay">Visit open</span> : date(p.last_visit)}</span>
                  </Link>
                ))}
            </div>
          </section>
          <section>
            <div className="flex items-baseline justify-between gap-4"><h2 className="head">Questions waiting for you</h2><Go href="/tickets/">All questions</Go></div>
            <div className="rows mt-5">{questions.data?.tickets.length ? questions.data.tickets.slice(0, 4).map((t) => <TicketRow key={t.id} t={t} showName />) : <p className="py-5 text-soft">{questions.data ? "You are up to date." : "Loading…"}</p>}</div>
          </section>
        </div>
      </div>
    </>
  );
}

/* ---------- Support and admin ---------- */

interface Stats { tickets: Record<string, number>; drafts: Record<string, number>; faqs: number; top_faqs: { id: string; question: string; used: number }[]; users?: Record<string, number>; denied?: number }

function StaffHome() {
  const { user } = useAuth();
  const { data, error, reload } = useApi<Stats>("/admin/stats", 10000);
  const open = useApi<TicketList>("/tickets?status=Open", 8000);
  const ai = useApi<{ ai: boolean; model: string; provider: string; note: string }>("/chat/status", 10000);
  if (!data) return <Loading error={error} retry={reload} />;
  const asIs = data.drafts["sent as drafted"] ?? 0;
  const sent = asIs + (data.drafts["edited before sending"] ?? 0);
  return (
    <>
      <Opening title={`Hello, ${first(user!.name)}`} action={<Link href="/tickets/" className="btn btn-green">Open ticket inbox <Arrow /></Link>}>
        {data.tickets.Open ? `${data.tickets.Open} ${data.tickets.Open === 1 ? "ticket is" : "tickets are"} waiting for a reply. Curo has drafted an answer for each.` : "Every ticket has a reply."}
      </Opening>
      <div className="grid gap-x-20 gap-y-14 lg:grid-cols-[1.5fr_1fr]">
        <section>
          <h2 className="head">Waiting for a reply</h2>
          <div className="rows mt-5">{open.data?.tickets.length ? open.data.tickets.slice(0, 6).map((t) => <TicketRow key={t.id} t={t} showName />) : open.data ? <Empty title="Nothing waiting" /> : <Loading error={open.error} />}</div>
        </section>
        <section>
          <h2 className="head">How it is going</h2>
          <dl className="rows mt-5">
            {([["Replied, waiting on patient", data.tickets.Replied], ["Resolved", data.tickets.Resolved], ["Drafts sent without changes", sent ? `${asIs} of ${sent}` : "None sent yet"], ["Help articles", data.faqs],
              ...(data.users ? [["Patients", data.users.patient], ["Doctors", data.users.doctor], ["Refused access attempts", data.denied]] : [])] as [string, React.ReactNode][])
              .map(([k, v]) => <div key={k} className="flex items-baseline justify-between gap-6 py-4"><dt>{k}</dt><dd className="text-xl">{v}</dd></div>)}
          </dl>
          {!!data.top_faqs.length && <><h2 className="head mt-12">Articles behind the drafts</h2><ul className="rows mt-5">{data.top_faqs.map((f) => <li key={f.id} className="flex justify-between gap-6 py-3"><span>{f.question}</span><span className="text-soft">{f.used}</span></li>)}</ul></>}
          {ai.data && <p className="mt-8 text-sm text-soft">{ai.data.ai ? `Drafts are written by ${ai.data.model.split("/").pop()} on ${ai.data.provider}.` : `${ai.data.note} Until that is fixed, drafts come straight from help articles.`}</p>}
        </section>
      </div>
    </>
  );
}
