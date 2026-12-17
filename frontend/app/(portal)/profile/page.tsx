"use client";

import { useEffect, useState } from "react";
import { PatientRecord } from "@/components/Timeline";
import { Field, first, Loading, Opening, Problem } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

const KEYS = ["name", "dob", "phone", "gender", "blood_group", "allergies", "conditions", "emergency_contact"] as const;

export default function Profile() {
  const { person, refreshPeople } = useAuth();
  const { data, error, reload } = useApi<PatientRecord>(`/records/patients/${person!.id}`);
  const [form, setForm] = useState<Record<string, string> | null>(null);
  const [message, setMessage] = useState("");
  const [problem, setProblem] = useState("");
  useEffect(() => {
    setMessage("");
    setForm(data ? Object.fromEntries(KEYS.map((k) => [k, data.patient[k] ?? ""])) : null);
  }, [data]);
  if (!form) return <Loading error={error} retry={reload} />;
  const set = (k: string) => (e: { target: { value: string } }) => { setMessage(""); setForm({ ...form, [k]: e.target.value }); };
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setProblem("");
    try {
      await apiRequest(`/records/patients/${person!.id}/profile`, "PUT", form);
      await refreshPeople();
      setMessage("Saved. Your doctors will see this at the next visit.");
    } catch (err) {
      setProblem((err as Error).message);
    }
  };
  return (
    <>
      <Opening title={person!.relationship === "Me" ? "My profile" : `${first(person!.name)}'s profile`}>Patient ID <b>{person!.id}</b>. Doctors see these details at every visit, so keep allergies up to date.</Opening>
      <form onSubmit={save} className="grid max-w-4xl gap-x-14 gap-y-8 md:grid-cols-2">
        <Field label="Full name"><input required minLength={2} maxLength={80} value={form.name} onChange={set("name")} className="input" /></Field>
        <Field label="Date of birth"><input required type="date" max={new Date().toISOString().slice(0, 10)} value={form.dob} onChange={set("dob")} className="input" /></Field>
        <Field label="Phone"><input type="tel" maxLength={20} value={form.phone} onChange={set("phone")} className="input" /></Field>
        <Field label="Gender"><input maxLength={30} value={form.gender} onChange={set("gender")} className="input" /></Field>
        <Field label="Blood group"><select value={form.blood_group} onChange={set("blood_group")} className="input"><option value="">Not sure</option>{["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((b) => <option key={b}>{b}</option>)}</select></Field>
        <Field label="Emergency contact"><input maxLength={120} value={form.emergency_contact} onChange={set("emergency_contact")} className="input" /></Field>
        <Field label="Allergies"><textarea rows={3} maxLength={500} value={form.allergies} onChange={set("allergies")} className="input" /></Field>
        <Field label="Long-term conditions"><textarea rows={3} maxLength={500} value={form.conditions} onChange={set("conditions")} className="input" /></Field>
        <div className="space-y-4 md:col-span-2"><Problem>{problem}</Problem>{message && <p role="status" className="font-normal text-green">{message}</p>}<button className="btn btn-green">Save profile</button></div>
      </form>
    </>
  );
}
