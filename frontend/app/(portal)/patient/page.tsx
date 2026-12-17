"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import Timeline, { PatientRecord } from "@/components/Timeline";
import { Arrow, ageText, Dialog, Field, Loading, Opening, Problem } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

/** The doctor's view of one patient. */
export default function PatientPage() {
  const id = useSearchParams().get("id") ?? "";
  const { user } = useAuth();
  const { data, error, reload } = useApi<PatientRecord>(`/records/patients/${encodeURIComponent(id)}`);
  const [only, setOnly] = useState<"all" | "rx">("all");
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [problem, setProblem] = useState("");
  if (!data)
    return error ? (
      <div className="py-24 text-center"><h1 className="title">This record is closed to you</h1><p className="mx-auto mt-4 max-w-md">{error} To open it, check the patient in with their visit code.</p><Link href="/home/" className="btn mt-8">Go to check-in <Arrow /></Link></div>
    ) : <Loading />;
  const p = data.patient;
  const writing = data.visits.some((v) => v.status === "in_progress" && v.doctor_id === user!.id);
  const start = async (e: React.FormEvent) => {
    e.preventDefault();
    setProblem("");
    try {
      await apiRequest(`/records/patients/${id}/visits`, "POST", { reason });
      setOpen(false);
      setReason("");
      setOnly("all");
      reload();
    } catch (err) {
      setProblem((err as Error).message);
    }
  };
  return (
    <>
      <Opening title={p.name} action={!writing && <button onClick={() => setOpen(true)} className="btn btn-green">New visit <Arrow /></button>}>
        {[p.id, ageText(p.dob), p.gender, p.blood_group].filter(Boolean).join(" · ")}
      </Opening>
      <dl className="mb-14 grid gap-px sm:grid-cols-2 lg:grid-cols-4">
        <Fact k="Allergies" alert={!!p.allergies && !/^none/i.test(p.allergies)}>{p.allergies || "Not recorded"}</Fact>
        <Fact k="Long-term conditions">{p.conditions || "None recorded"}</Fact>
        <Fact k="Emergency contact">{p.emergency_contact || "Not recorded"}</Fact>
        <Fact k={data.guardians.length ? "Family access" : "Phone"}>{data.guardians.join(", ") || p.phone || "Not recorded"}</Fact>
      </dl>
      <div className="mb-12 flex gap-2.5">
        <button aria-pressed={only === "all"} onClick={() => setOnly("all")} className="chip">All visits {data.visits.length}</button>
        <button aria-pressed={only === "rx"} onClick={() => setOnly("rx")} className="chip">Prescriptions {data.visits.filter((v) => v.prescription).length}</button>
      </div>
      <Timeline visits={data.visits} only={only} doctorId={user!.id} onSaved={reload} />
      {open && (
        <Dialog title="Start a new visit" onClose={() => setOpen(false)}>
          <form onSubmit={start} className="space-y-6"><Field label="Reason for visit"><input autoFocus required minLength={2} maxLength={160} value={reason} onChange={(e) => setReason(e.target.value)} className="input" /></Field><Problem>{problem}</Problem><button className="btn btn-green">Start visit</button></form>
        </Dialog>
      )}
    </>
  );
}

function Fact({ k, children, alert }: { k: string; children: React.ReactNode; alert?: boolean }) {
  return <div className={`p-6 ${alert ? "bg-[#f9eaef]" : "bg-mist"}`}><dt className={`tag ${alert ? "text-berry" : "text-green"}`}>{k}</dt><dd className="mt-1 text-[17px]">{children}</dd></div>;
}
