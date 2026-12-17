"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Arrow, ageText, Code, date, Dialog, Field, first, Loading, Opening, Problem } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";
import { Person, useAuth } from "@/lib/AuthContext";

interface Lobby { name: string; members: Person[]; shared_with: { id: string; name: string; since: string }[] }
const TINT = ["bg-sage", "bg-[#f8ece5]", "bg-[#f9eaef]", "bg-[#fbf3e2]"];

export default function Family() {
  const { data, error, reload } = useApi<Lobby>("/family");
  const { setPerson, refreshPeople, person } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState<"" | "add" | "link" | "share">("");
  const [code, setCode] = useState<{ code: string; patient_id: string; expires_at: string; name: string } | null>(null);
  const [problem, setProblem] = useState("");
  const [removing, setRemoving] = useState("");
  const view = (id: string, href: string) => { setPerson(id); router.push(href); };
  const changed = async () => { setOpen(""); await Promise.all([reload(), refreshPeople()]); };
  const attempt = async (job: () => Promise<unknown>) => {
    setProblem("");
    try { await job(); } catch (e) { setProblem((e as Error).message); }
  };
  const share = (id: string, name: string) => attempt(async () => setCode({ ...(await apiRequest<{ code: string; patient_id: string; expires_at: string }>(`/family/code/${id}`, "POST")), name }));
  if (!data) return <Loading error={error} retry={reload} />;
  const me = data.members[0];

  return (
    <>
      <Opening title="Family Health Lobby" action={<div className="flex flex-wrap gap-3"><button onClick={() => setOpen("add")} className="btn btn-green">Add a child <Arrow /></button><button onClick={() => setOpen("link")} className="btn">Link someone</button></div>}>
        Everyone keeps their own separate record. Choose a person to see theirs.
      </Opening>
      <Problem>{problem}</Problem>
      <div className="mt-2 grid gap-x-6 gap-y-12 md:grid-cols-2 xl:grid-cols-3">
        {data.members.map((m, i) => (
          <article key={m.id}>
            <button onClick={() => view(m.id, "/history/")} className={`group flex aspect-[5/4] w-full flex-col justify-between p-8 text-left ${TINT[i % 4]}`}>
              <span className="flex justify-between text-[15px] font-normal"><span className="text-green">{m.relationship}</span>{person?.id === m.id && <span>Selected</span>}</span>
              <span><span className="display block">{first(m.name)}</span><span className="mt-2 block">{ageText(m.dob)} · {m.id}</span></span>
            </button>
            <dl className="rows mt-3 text-[15px]">
              <Row k="Last visit">{m.last_visit ? `${date(m.last_visit.date)}, ${m.last_visit.reason}` : "None yet"}</Row>
              <Row k="Allergies">{m.allergies || "Not recorded"}</Row>
              <Row k="Open tickets">{m.open_tickets}</Row>
            </dl>
            <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 font-normal">
              <button onClick={() => view(m.id, "/history/")} className="go">History <Arrow /></button>
              <button onClick={() => view(m.id, "/new-ticket/")} className="go">Raise a ticket <Arrow /></button>
              <button onClick={() => view(m.id, "/profile/")} className="go">Profile <Arrow /></button>
            </div>
            {m.relationship !== "Me" && (
              <div className="mt-3 flex flex-wrap gap-x-6 text-sm text-soft">
                {!m.has_login && <button onClick={() => share(m.id, first(m.name))} className="underline underline-offset-4">Share with another guardian</button>}
                {m.has_login && (removing === m.id ? <span>Stop seeing {first(m.name)}&rsquo;s record? <button className="text-berry underline underline-offset-4" onClick={() => attempt(async () => { await apiRequest(`/family/members/${m.id}`, "DELETE"); setRemoving(""); await changed(); })}>Yes, remove</button> <button onClick={() => setRemoving("")} className="ml-2 underline underline-offset-4">Keep</button></span>
                  : <button onClick={() => setRemoving(m.id)} className="underline underline-offset-4">Remove from my lobby</button>)}
              </div>
            )}
          </article>
        ))}
      </div>

      <section className="mt-24 grid gap-10 bg-mist p-7 md:p-12 lg:grid-cols-2">
        <div><h2 className="title">Who can see your record</h2><p className="mt-4 max-w-md">Being family is not enough. An adult must share a one-time code, and can take access back at any time.</p>
          <button onClick={() => share(me.id, "you")} className="btn mt-7">Get a family code <Arrow /></button></div>
        <ul className="rows self-center">
          {data.shared_with.length ? data.shared_with.map((g) => (
            <li key={g.id} className="flex items-center justify-between gap-6 py-4"><span><span className="font-normal">{g.name}</span><br /><span className="text-sm text-soft">Since {date(g.since)}</span></span>
              <button onClick={() => attempt(async () => { await apiRequest(`/family/shared/${g.id}`, "DELETE"); await reload(); })} className="btn btn-sm">Stop access</button></li>
          )) : <li className="py-4">No family member can see your record.</li>}
        </ul>
      </section>

      {open === "add" && <AddChild onClose={() => setOpen("")} onDone={changed} />}
      {open === "link" && <LinkPerson onClose={() => setOpen("")} onDone={changed} />}
      {code && <Dialog title={code.name === "you" ? "Share your record with family" : `Share ${code.name}'s record`} onClose={() => setCode(null)}><Code code={code.code} patientId={code.patient_id} expires={code.expires_at}>Give this to one person you trust. They will be able to see {code.name === "you" ? "your" : `${code.name}'s`} history and tickets, and raise tickets.</Code></Dialog>}
      <p className="mt-10 text-sm text-soft">Doctors still need a visit before they can open any of these records. <Link href="/help/" className="underline underline-offset-4">Read more</Link></p>
    </>
  );
}

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <div className="flex justify-between gap-6 py-2.5"><dt className="text-soft">{k}</dt><dd className="text-right">{children}</dd></div>;
}

function useForm<T extends object>(start: T, path: string, onDone: () => void) {
  const [form, setForm] = useState(start);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: keyof T) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try { await apiRequest(path, "POST", form); onDone(); } catch (err) { setError((err as Error).message); setBusy(false); }
  };
  return { form, setForm, set, submit, error, busy };
}

function AddChild({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const f = useForm({ name: "", dob: "", relationship: "Son", gender: "", blood_group: "", allergies: "", declared: false }, "/family/dependents", onDone);
  return (
    <Dialog title="Add a child" onClose={onClose}>
      <form onSubmit={f.submit} className="space-y-5">
        <p>This creates a new, empty record for a child under 18.</p>
        <Field label="Full name"><input required minLength={2} maxLength={80} value={f.form.name} onChange={f.set("name")} className="input" /></Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Date of birth"><input required type="date" max={new Date().toISOString().slice(0, 10)} value={f.form.dob} onChange={f.set("dob")} className="input" /></Field>
          <Field label="Relationship to you"><select value={f.form.relationship} onChange={f.set("relationship")} className="input">{["Son", "Daughter", "Sibling", "Other"].map((r) => <option key={r}>{r}</option>)}</select></Field>
          <Field label="Blood group (optional)"><select value={f.form.blood_group} onChange={f.set("blood_group")} className="input"><option value="">Not sure</option>{["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((b) => <option key={b}>{b}</option>)}</select></Field>
          <Field label="Allergies (optional)"><input maxLength={500} value={f.form.allergies} onChange={f.set("allergies")} className="input" /></Field>
        </div>
        <label className="flex gap-3"><input required type="checkbox" checked={f.form.declared} onChange={(e) => f.setForm({ ...f.form, declared: e.target.checked })} className="mt-1 h-5 w-5 shrink-0 accent-green" />I am this child&rsquo;s parent or legal guardian.</label>
        <Problem>{f.error}</Problem>
        <button disabled={f.busy} className="btn btn-green w-full">Add to family</button>
      </form>
    </Dialog>
  );
}

function LinkPerson({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const f = useForm({ patient_id: "", code: "", relationship: "Mother" }, "/family/link", onDone);
  return (
    <Dialog title="Link someone with a CURA record" onClose={onClose}>
      <form onSubmit={f.submit} className="space-y-5">
        <p>Ask them to open Family on their own account and press Get a family code.</p>
        <Field label="Their patient ID"><input required maxLength={20} placeholder="CURA-1001" value={f.form.patient_id} onChange={f.set("patient_id")} autoComplete="off" className="input uppercase placeholder:normal-case" /></Field>
        <Field label="Family code"><input required inputMode="numeric" pattern="\d{6}" title="6 digits" maxLength={6} value={f.form.code} onChange={f.set("code")} autoComplete="off" className="input text-2xl tracking-[0.2em]" /></Field>
        <Field label="They are your"><select value={f.form.relationship} onChange={f.set("relationship")} className="input">{["Mother", "Father", "Spouse", "Son", "Daughter", "Sibling", "Other"].map((r) => <option key={r}>{r}</option>)}</select></Field>
        <Problem>{f.error}</Problem>
        <button disabled={f.busy} className="btn btn-green w-full">Link record</button>
      </form>
    </Dialog>
  );
}
