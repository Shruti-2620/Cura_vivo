"use client";

import { useState } from "react";
import { dateTime, Empty, Loading, Opening } from "@/components/ui";
import { useApi } from "@/lib/api";

interface Row { id: string; at: string; user_name: string; role: string; action: string; patient_id: string | null; detail: string; allowed: boolean; session?: string; ip?: string }

export default function Audit() {
  const [denied, setDenied] = useState(false);
  const { data, error, reload } = useApi<Row[]>(`/audit?denied=${denied}`, 10000);
  return (
    <>
      <Opening title="Audit log">Who did what, newest first. It shows that a record was opened, never what was in it.</Opening>
      <div className="mb-8 flex gap-2.5"><button aria-pressed={!denied} onClick={() => setDenied(false)} className="chip">Everything</button><button aria-pressed={denied} onClick={() => setDenied(true)} className="chip">Refused only</button></div>
      {!data ? <Loading error={error} retry={reload} /> : !data.length ? <Empty title="Nothing here yet" /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-left">
            <thead><tr className="border-b border-line text-sm">{["When", "Who", "Action", "Patient", "Detail", "Sign-in"].map((h) => <th key={h} className="py-3 pr-6 font-normal text-soft">{h}</th>)}</tr></thead>
            <tbody>{data.map((r) => (
              <tr key={r.id} className="border-b border-line">
                <td className="py-3 pr-6 whitespace-nowrap text-soft">{dateTime(r.at)}</td><td className="pr-6"><span className="font-normal">{r.user_name}</span> <span className="text-sm text-soft">{r.role}</span></td>
                <td className={`pr-6 ${r.allowed ? "" : "font-normal text-berry"}`}>{r.action}{!r.allowed && ", refused"}</td><td className="pr-6">{r.patient_id}</td><td className="pr-6 text-soft">{r.detail}</td><td className="text-sm whitespace-nowrap text-soft">{r.session}{r.ip && <><br />{r.ip}</>}</td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
    </>
  );
}
