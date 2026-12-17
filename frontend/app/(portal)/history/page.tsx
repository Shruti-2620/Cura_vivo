"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import Timeline, { PatientRecord } from "@/components/Timeline";
import { ageText, first, Loading, Opening } from "@/components/ui";
import { useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

export default function History() {
  const { person } = useAuth();
  const [only, setOnly] = useState<"all" | "rx">(useSearchParams().get("show") === "rx" ? "rx" : "all");
  const { data, error, reload } = useApi<PatientRecord>(`/records/patients/${person!.id}`, 15000);
  const me = person!.relationship === "Me";
  if (!data) return <Loading error={error} retry={reload} />;
  return (
    <>
      <Opening title={me ? "My history" : `${first(person!.name)}'s history`}>
        {person!.name}, {ageText(person!.dob)}. Patient ID <b>{person!.id}</b>.
      </Opening>
      <div className="mb-12 flex gap-2.5">
        <button aria-pressed={only === "all"} onClick={() => setOnly("all")} className="chip">All visits {data.visits.length}</button>
        <button aria-pressed={only === "rx"} onClick={() => setOnly("rx")} className="chip">Prescriptions {data.visits.filter((v) => v.prescription).length}</button>
      </div>
      <Timeline visits={data.visits} only={only} />
    </>
  );
}
