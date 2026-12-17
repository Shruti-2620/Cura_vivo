"use client";

import { useState } from "react";
import { Arrow, Dialog, Field, Loading, Opening, Problem } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

interface Row { id: string; name: string; email: string; role: string; active: boolean; specialty?: string; patient_id?: string }

export default function Users() {
  const { user } = useAuth();
  const { data, error, reload } = useApi<Row[]>("/admin/users");
  const [role, setRole] = useState("all");
  const [adding, setAdding] = useState(false);
  const [problem, setProblem] = useState("");
  const change = async (id: string, body: object) => {
    setProblem("");
    try {
      await apiRequest(`/admin/users/${id}`, "PATCH", body);
      reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  if (!data) return <Loading error={error} retry={reload} />;
  return (
    <>
      <Opening title="People" action={<button onClick={() => setAdding(true)} className="btn btn-green">Add staff <Arrow /></button>}>Patients register themselves. You create accounts for doctors and staff.</Opening>
      <div className="mb-8 flex flex-wrap gap-2.5">{["all", "patient", "doctor", "support", "admin"].map((r) => <button key={r} aria-pressed={role === r} onClick={() => setRole(r)} className="chip capitalize">{r} {r === "all" ? data.length : data.filter((u) => u.role === r).length}</button>)}</div>
      <Problem>{problem}</Problem>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left">
          <thead><tr className="border-b border-line text-sm">{["Name", "Email", "Role", "Detail", "Access"].map((h) => <th key={h} className="py-3 pr-6 font-normal text-soft">{h}</th>)}</tr></thead>
          <tbody>
            {data.filter((u) => role === "all" || u.role === role).map((u) => (
              <tr key={u.id} className="border-b border-line">
                <td className="py-4 pr-6 font-normal">{u.name}</td>
                <td className="pr-6">{u.email}</td>
                <td className="pr-6">{["support", "admin"].includes(u.role) && u.id !== user!.id ? <select aria-label={`Role for ${u.name}`} value={u.role} onChange={(e) => change(u.id, { role: e.target.value })} className="border-b border-line bg-transparent py-1"><option value="support">Support</option><option value="admin">Admin</option></select> : <span className="capitalize">{u.role}</span>}</td>
                <td className="pr-6 text-soft">{u.patient_id || u.specialty}</td>
                <td>{u.id === user!.id ? "You" : <button onClick={() => change(u.id, { active: !u.active })} className={`underline underline-offset-4 ${u.active ? "" : "text-berry"}`}>{u.active ? "Turn off" : "Off. Turn on"}</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {adding && <AddStaff onClose={() => setAdding(false)} onDone={() => { setAdding(false); reload(); }} />}
    </>
  );
}

function AddStaff({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "doctor", specialty: "", clinic: "" });
  const [error, setError] = useState("");
  const set = (k: string) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/admin/users", "POST", form);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  return (
    <Dialog title="Add staff" onClose={onClose}>
      <form onSubmit={save} className="space-y-5">
        <Field label="Role"><select value={form.role} onChange={set("role")} className="input"><option value="doctor">Doctor</option><option value="support">Support</option><option value="admin">Admin</option></select></Field>
        <Field label="Full name"><input required minLength={2} maxLength={80} value={form.name} onChange={set("name")} placeholder={form.role === "doctor" ? "Dr. " : ""} className="input" /></Field>
        <Field label="Email"><input required type="email" value={form.email} onChange={set("email")} className="input" /></Field>
        <Field label="First password" hint="At least 8 characters"><input required type="password" autoComplete="new-password" minLength={8} maxLength={72} value={form.password} onChange={set("password")} className="input" /></Field>
        {form.role === "doctor" && <><Field label="Specialty"><input required maxLength={60} value={form.specialty} onChange={set("specialty")} className="input" /></Field><Field label="Clinic"><input required maxLength={80} value={form.clinic} onChange={set("clinic")} className="input" /></Field></>}
        <Problem>{error}</Problem>
        <button className="btn btn-green w-full">Create account</button>
      </form>
    </Dialog>
  );
}
