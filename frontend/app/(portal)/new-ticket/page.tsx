"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CATEGORIES, MEDICAL, Ticket } from "@/components/tickets";
import { Arrow, Field, first, Opening, Problem } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

interface Check { faqs: { id: string; question: string; answer: string }[]; medical: boolean; emergency: boolean; doctors: { id: string; name: string; specialty: string }[] }

export default function NewTicket() {
  const { people, person } = useAuth();
  const router = useRouter();
  const [who, setWho] = useState(person!.id);
  const [form, setForm] = useState({ subject: "", description: "", category: "General", doctor_id: "" });
  const [check, setCheck] = useState<Check | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const text = `${form.subject}\n${form.description}`.trim();

  useEffect(() => {
    let current = true;
    const t = setTimeout(() => {
      apiRequest<Check>("/tickets/check", "POST", { text, patient_id: who }).then((d) => current && setCheck(d)).catch(() => {});
    }, 450);
    return () => { current = false; clearTimeout(t); };
  }, [text, who]);

  const medical = form.category === MEDICAL || !!check?.medical;
  const doctors = check?.doctors ?? [];
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const doctor_id = medical ? doctors.find((d) => d.id === form.doctor_id)?.id ?? doctors[0]?.id ?? "" : "";
      const t = await apiRequest<Ticket>("/tickets", "POST", { ...form, doctor_id, patient_id: who });
      router.push(`/ticket/?id=${t.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };
  const set = (k: string) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <Opening title="Raise a ticket">Tell us what is wrong. You can follow every step from My tickets.</Opening>
      <div className="grid gap-x-20 gap-y-14 lg:grid-cols-[1.4fr_1fr]">
        <form onSubmit={submit} className="space-y-8">
          {people.length > 1 && (
            <fieldset><legend className="mb-3 text-[14px] font-normal">Who is this for?</legend>
              <div className="flex flex-wrap gap-2.5">{people.map((p) => <button type="button" key={p.id} aria-pressed={who === p.id} onClick={() => setWho(p.id)} className="chip">{p.relationship === "Me" ? "Me" : first(p.name)}</button>)}</div>
            </fieldset>
          )}
          <Field label="Subject"><input required minLength={4} maxLength={120} value={form.subject} onChange={set("subject")} className="input" /></Field>
          <Field label="What happened?"><textarea required minLength={5} maxLength={3000} rows={6} value={form.description} onChange={set("description")} className="input" /></Field>
          <Field label="Category"><select value={medical ? MEDICAL : form.category} onChange={set("category")} disabled={!!check?.medical} className="input">{[...CATEGORIES, MEDICAL].map((c) => <option key={c}>{c}</option>)}</select></Field>
          {medical && (doctors.length ? (
            <Field label="Doctor" hint="Medical questions go to a doctor this person has visited. Support staff do not see them."><select value={form.doctor_id || doctors[0].id} onChange={set("doctor_id")} className="input">{doctors.map((d) => <option key={d.id} value={d.id}>{d.name}, {d.specialty}</option>)}</select></Field>
          ) : <p className="border-l-2 border-clay pl-4">This sounds like a question for a doctor, and there are no visits on CURA yet. Our team can help book one, but cannot give medical advice.</p>)}
          <Problem>{error}</Problem>
          <button disabled={busy} className="btn btn-green">{medical && doctors.length ? "Send to doctor" : "Send to support"} <Arrow /></button>
        </form>
        <aside aria-live="polite" className="self-start">
          {check?.emergency ? (
            <div className="rise border-l-2 border-berry pl-6 text-berry"><h2 className="head">This may be an emergency</h2><p className="mt-2 font-normal">Call 112 now, or go to the nearest emergency department. Do not wait for a ticket reply.</p><a href="tel:112" className="btn btn-sm mt-5">Call 112</a></div>
          ) : check?.faqs.length ? (
            <div className="rise bg-mist p-7 md:p-9"><p className="tag text-green">This may already answer it</p>{check.faqs.map((f) => <div key={f.id} className="mt-5"><h2 className="sub">{f.question}</h2><p className="mt-1.5">{f.answer}</p></div>)}</div>
          ) : <div className="bg-mist p-7 text-soft md:p-9">As you type, answers that may already help appear here.</div>}
        </aside>
      </div>
    </>
  );
}
