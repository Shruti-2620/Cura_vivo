"use client";

import Link from "next/link";
import { dateTime, Status } from "./ui";

export interface TicketMessage { id: string; from: string; name: string; body: string; at: string; draft_use?: string | null; draft_mode?: string | null }
export interface Ticket {
  id: string; patient_id: string; patient_name: string; raised_by_name: string; subject: string; description: string; category: string;
  queue: "support" | "doctor"; status: "Open" | "Replied" | "Resolved"; assigned_to: string | null; assigned_name: string | null; emergency: boolean;
  created_at: string; updated_at: string; messages: TicketMessage[]; events: { at: string; text: string }[];
  draft?: { body: string; mode: "ai" | "faq" | "template"; sources: { id: string; title: string }[]; note?: string; at: string } | null;
}
export interface TicketList { tickets: Ticket[]; counts: Record<Ticket["status"], number> }
export const CATEGORIES = ["Appointments", "Prescriptions", "Medical records", "Billing", "Reports", "Account", "General"];
export const MEDICAL = "Medical question";

export function TicketRow({ t, showName = false }: { t: Ticket; showName?: boolean }) {
  return (
    <Link href={`/ticket/?id=${t.id}`} className="rowlink flex items-start justify-between gap-6 py-4">
      <span className="min-w-0">
        <span className="sub block truncate">{t.subject}</span>
        <span className="text-[15px] text-soft">{[t.id, showName && t.patient_name, t.category].filter(Boolean).join(" · ")}</span>
        {t.emergency && <span className="tag ml-2 text-berry">Possible emergency</span>}
      </span>
      <span className="shrink-0 text-right"><Status value={t.status} /><br /><time dateTime={t.updated_at} className="text-sm text-soft">{dateTime(t.updated_at)}</time></span>
    </Link>
  );
}

/** Open, Replied, Resolved as three stops on a line. */
export function Tracker({ t }: { t: Ticket }) {
  const steps: [string, string][] = [["Open", "We have it"], ["Replied", t.queue === "doctor" ? "Your doctor answered" : "Support answered"], ["Resolved", "All done"]];
  const at = steps.findIndex(([s]) => s === t.status);
  return (
    <ol className="grid grid-cols-3" aria-label={`Status: ${t.status}`}>
      {steps.map(([s, note], i) => (
        <li key={s} aria-current={i === at ? "step" : undefined} className="relative pt-7">
          {i > 0 && <span aria-hidden className={`absolute top-[6px] right-1/1 left-[-100%] h-px w-full ${i <= at ? "bg-green" : "bg-line"}`} />}
          <span aria-hidden className={`absolute top-0 left-0 h-[13px] w-[13px] rounded-full border ${i <= at ? "border-green bg-green" : "border-ink/40 bg-white"}`} />
          <p className={i === at ? "font-medium text-green" : "font-normal"}>{s}</p>
          <p className="text-sm text-soft">{note}</p>
        </li>
      ))}
    </ol>
  );
}
