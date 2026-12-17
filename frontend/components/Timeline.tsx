"use client";

import { useState } from "react";
import { apiRequest } from "@/lib/api";
import { date, Empty, Field, Problem } from "./ui";

export interface Visit {
  id: string; date: string; status: "in_progress" | "completed"; reason: string; notes: string; prescription: string; doctor_id: string;
  doctor_name: string; specialty: string; clinic: string; addenda: { at: string; text: string }[];
}
export interface PatientRecord {
  patient: { id: string; name: string; dob: string; gender: string; phone: string; blood_group: string; allergies: string; conditions: string; emergency_contact: string; has_login: boolean };
  visits: Visit[]; doctors: { id: string; name: string; specialty: string }[]; guardians: string[];
}

/** Visits, newest first. With doctorId, that doctor can write in their own visits. */
export default function Timeline({ visits, only = "all", doctorId, onSaved }: { visits: Visit[]; only?: "all" | "rx"; doctorId?: string; onSaved?: () => void }) {
  const shown = only === "rx" ? visits.filter((v) => v.prescription) : visits;
  if (!shown.length)
    return <Empty title={only === "rx" ? "No prescriptions yet" : "No visits yet"}>{only === "rx" ? "When a doctor writes one, it appears here." : "The first visit appears here after a doctor checks the patient in."}</Empty>;
  return (
    <ol className="relative">
      {shown.map((v) => (
        <li key={v.id} className="grid gap-x-10 md:grid-cols-[170px_1fr]">
          <div className="hidden pt-1 text-right md:block">
            <time dateTime={v.date} className="font-normal">{date(v.date)}</time>
            <p className="text-sm text-soft">{v.clinic}</p>
          </div>
          <div className="relative border-l border-line pb-14 pl-8 md:pl-12">
            <span aria-hidden className={`absolute top-2 -left-[6px] h-[11px] w-[11px] rounded-full border ${v.status === "in_progress" ? "border-clay bg-white" : "border-green bg-green"}`} />
            <p className="mb-1 text-sm text-soft md:hidden">{date(v.date)}</p>
            <h3 className="head">{v.reason}</h3>
            <p className="mt-1 text-soft">{v.doctor_name}, {v.specialty}</p>
            {v.status === "in_progress" ? (
              doctorId === v.doctor_id ? <Editor visit={v} onSaved={onSaved} /> : <p className="mt-4 text-clay">The doctor is still writing this visit up.</p>
            ) : (
              <>
                {only === "all" && <p className="mt-5 max-w-2xl whitespace-pre-line text-[17px] leading-relaxed">{v.notes}</p>}
                {v.prescription && (
                  <div className="mt-6 max-w-2xl bg-mist px-6 py-5">
                    <p className="tag text-green">Prescription</p>
                    <ul className="mt-2 space-y-1.5">{v.prescription.split("\n").filter((x) => x.trim()).map((line, i) => <li key={i} className="font-normal">{line}</li>)}</ul>
                  </div>
                )}
                {only === "all" && v.addenda.map((a) => (
                  <p key={a.at} className="mt-4 max-w-2xl border-l-2 border-green pl-4"><span className="text-sm text-soft">Added {date(a.at)}</span><br />{a.text}</p>
                ))}
                {doctorId === v.doctor_id && <AddendumForm visit={v} onSaved={onSaved} />}
              </>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

function Editor({ visit, onSaved }: { visit: Visit; onSaved?: () => void }) {
  const [form, setForm] = useState({ reason: visit.reason, notes: "", prescription: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: string) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiRequest(`/records/visits/${visit.id}`, "PUT", form);
      onSaved?.();
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };
  return (
    <form onSubmit={save} className="mt-6 max-w-2xl space-y-6">
      <Field label="Reason for visit"><input required minLength={2} maxLength={160} value={form.reason} onChange={set("reason")} className="input" /></Field>
      <Field label="Consultation notes"><textarea required minLength={3} maxLength={5000} rows={5} value={form.notes} onChange={set("notes")} className="input" /></Field>
      <Field label="Prescription" hint="One medicine per line: name, dose, how often, how long. Leave empty if none."><textarea maxLength={3000} rows={3} value={form.prescription} onChange={set("prescription")} className="input" /></Field>
      <Problem>{error}</Problem>
      <button disabled={busy} className="btn btn-green">Sign and save visit</button>
      <p className="text-sm text-soft">Signed notes cannot be changed later, only added to.</p>
    </form>
  );
}

function AddendumForm({ visit, onSaved }: { visit: Visit; onSaved?: () => void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  if (!open) return <button onClick={() => setOpen(true)} className="mt-4 text-sm underline underline-offset-4">Add to this visit</button>;
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/records/visits/${visit.id}/addenda`, "POST", { text });
      setOpen(false);
      setText("");
      onSaved?.();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  return (
    <form onSubmit={save} className="mt-5 max-w-2xl space-y-3">
      <Field label="Add to this visit"><textarea autoFocus required minLength={3} maxLength={2000} rows={2} value={text} onChange={(e) => setText(e.target.value)} className="input" /></Field>
      <Problem>{error}</Problem>
      <div className="flex gap-3"><button className="btn btn-sm btn-green">Save</button><button type="button" onClick={() => setOpen(false)} className="btn btn-sm">Cancel</button></div>
    </form>
  );
}
