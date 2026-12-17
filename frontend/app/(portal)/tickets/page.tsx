"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { CATEGORIES, TicketList, TicketRow } from "@/components/tickets";
import { Arrow, Empty, first, Loading, Opening } from "@/components/ui";
import { useApi } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";

export default function Tickets() {
  const { user, people } = useAuth();
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [who, setWho] = useState("");
  const [mine, setMine] = useState(false);
  const [text, setText] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQ(text), 250);
    return () => clearTimeout(t);
  }, [text]);
  const params = new URLSearchParams({ status, category, patient_id: who, q, ...(mine && { mine: "true" }) });
  [...params].forEach(([k, v]) => !v && params.delete(k));
  const { data, error, reload } = useApi<TicketList>(`/tickets?${params}`, 5000);
  const role = user!.role;
  const total = data ? data.counts.Open + data.counts.Replied + data.counts.Resolved : 0;

  return (
    <>
      <Opening title={role === "patient" ? "My tickets" : role === "doctor" ? "Patient questions" : "Ticket inbox"}
        action={role === "patient" && <Link href="/new-ticket/" className="btn btn-green">Raise a ticket <Arrow /></Link>}>
        {role === "patient" ? "Yours and your family's. This page updates by itself, so there is no need to call."
          : role === "doctor" ? "Medical questions from patients you have treated. Support staff cannot see these."
          : "Every ticket comes with a drafted reply. Nothing is sent until you send it."}
      </Opening>
      <div className="mb-8 flex flex-wrap items-center gap-2.5">
        {([["", "All", total], ["Open", "Open", data?.counts.Open], ["Replied", "Replied", data?.counts.Replied], ["Resolved", "Resolved", data?.counts.Resolved]] as const).map(([v, label, n]) => (
          <button key={label} aria-pressed={status === v} onClick={() => setStatus(v)} className="chip">{label} {n ?? ""}</button>
        ))}
        {role === "support" && <button aria-pressed={mine} onClick={() => setMine(!mine)} className="chip">Assigned to me</button>}
        {role === "patient" && people.length > 1 && (
          <select aria-label="Family member" value={who} onChange={(e) => setWho(e.target.value)} className="chip bg-white">
            <option value="">Everyone</option>{people.map((p) => <option key={p.id} value={p.id}>{first(p.name)}</option>)}
          </select>
        )}
        {role !== "doctor" && (
          <select aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)} className="chip bg-white">
            <option value="">Any category</option>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        )}
        <input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Search by subject, name or ID" aria-label="Search tickets" className="input min-w-[230px] flex-1 lg:ml-6" />
      </div>
      {!data ? <Loading error={error} retry={reload} /> : data.tickets.length === 0 ? (
        <Empty title={total && (status || category || q || mine) ? "Nothing matches these filters" : "No tickets yet"}>{role === "patient" && !total && "Ask Curo first. If it can't help, it will write the ticket for you."}</Empty>
      ) : <div className="rows">{data.tickets.map((t) => <TicketRow key={t.id} t={t} showName={role !== "patient" || people.length > 1} />)}</div>}
    </>
  );
}
