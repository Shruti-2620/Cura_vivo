"use client";

import Link from "next/link";
import { useState } from "react";
import { ageText, date, Empty, Loading, Opening } from "@/components/ui";
import { useApi } from "@/lib/api";

interface Row { id: string; name: string; dob: string; last_visit: string; last_reason: string; visits: number; open: number; consent: boolean }

export default function Patients() {
  const { data, error, reload } = useApi<Row[]>("/records/patients");
  const [q, setQ] = useState("");
  if (!data) return <Loading error={error} retry={reload} />;
  const shown = data.filter((p) => `${p.name} ${p.id}`.toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <>
      <Opening title="Your patients">People who have visited you. Their record opens only while they consent. To add someone, check them in from Home with their visit code.</Opening>
      <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or patient ID" aria-label="Search patients" className="input mb-8 max-w-md" />
      {shown.length ? (
        <div className="rows">
          {shown.map((p) => (
            <Link key={p.id} href={`/patient/?id=${p.id}`} className="rowlink grid gap-x-8 gap-y-1 py-5 md:grid-cols-[1.2fr_1.5fr_1fr] md:items-baseline">
              <span><span className="head">{p.name}</span><br /><span className="text-sm text-soft">{p.id} · {ageText(p.dob)}</span></span>
              <span>{p.last_reason}</span>
              <span className="text-soft md:text-right">{!p.consent ? <span className="text-berry">Consent withdrawn</span> : p.open ? <span className="text-clay">Visit open, not signed</span> : `${date(p.last_visit)}, ${p.visits} ${p.visits === 1 ? "visit" : "visits"}`}</span>
            </Link>
          ))}
        </div>
      ) : <Empty title={data.length ? "No patient matches" : "No patients yet"} />}
    </>
  );
}
