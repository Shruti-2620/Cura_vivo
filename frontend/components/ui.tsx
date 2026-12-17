"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { ReactNode, useEffect, useRef } from "react";

export const date = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", {
    day: "numeric", month: "short", hour: "numeric", minute: "2-digit",
    ...(new Date(iso).getFullYear() !== new Date().getFullYear() && { year: "numeric" }), // an old date must not look recent
  });
export const first = (name: string) => (name.startsWith("Dr. ") ? name : name.split(" ")[0]);
export const age = (dob: string) => {
  const [y, m, d] = dob.split("-").map(Number);
  const t = new Date();
  return t.getFullYear() - y - (t.getMonth() + 1 < m || (t.getMonth() + 1 === m && t.getDate() < d) ? 1 : 0);
};
export const ageText = (dob: string) => (age(dob) < 1 ? "Under 1 year" : `${age(dob)} years`);

export function Arrow() {
  return <ArrowRight size={17} strokeWidth={1.4} aria-hidden />;
}

export function Go({ href, children }: { href: string; children: ReactNode }) {
  return <Link href={href} className="go">{children} <Arrow /></Link>;
}

const STATUS: Record<string, string> = { Open: "text-clay", Replied: "text-green", Resolved: "text-soft" };
export function Status({ value }: { value: string }) {
  return (
    <span className={`tag inline-flex items-center gap-2 ${STATUS[value]}`}>
      <span className="h-[7px] w-[7px] rounded-full bg-current" aria-hidden />
      {value}
    </span>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small className="mt-1 block text-sm text-soft">{hint}</small>}
    </label>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return children ? <p role="alert" className="border-l-2 border-berry pl-4 text-berry font-normal">{children}</p> : null;
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="bg-mist px-6 py-14 text-center">
      <p className="sub">{title}</p>
      {children && <div className="mx-auto mt-2 max-w-md text-soft">{children}</div>}
    </div>
  );
}

export function Loading({ error, retry }: { error?: string; retry?: () => void }) {
  if (error)
    return (
      <div className="py-16 text-center">
        <p className="sub">{error}</p>
        {retry && <button onClick={retry} className="btn btn-sm mt-5">Try again</button>}
      </div>
    );
  return <p className="py-16 text-center text-soft" role="status">Loading…</p>;
}

/** Page opening: thin slab title on the left, one action on the right. */
export function Opening({ title, children, action }: { title: ReactNode; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-6 pt-10 pb-12 md:pt-16">
      <div className="max-w-3xl">
        <h1 className="title">{title}</h1>
        {children && <div className="mt-4 max-w-xl text-[17px]">{children}</div>}
      </div>
      {action}
    </div>
  );
}

export function Dialog({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (el && !el.open) el.showModal(); // native dialog: focus trap and Esc come free
  }, []);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current.close()}
      aria-label={title}
      className="m-auto max-h-[90vh] w-[min(560px,92vw)] bg-white p-0 text-ink backdrop:bg-ink/40"
    >
      <div className="p-7 md:p-10">
        <div className="mb-6 flex items-start justify-between gap-6">
          <h2 className="head">{title}</h2>
          <button onClick={() => ref.current?.close()} className="tag shrink-0 underline underline-offset-4">Close</button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

/** A one-time code in large thin figures. */
export function Code({ code, patientId, expires, children }: { code: string; patientId: string; expires: string; children: ReactNode }) {
  return (
    <div className="text-center">
      <p className="text-soft">Patient ID {patientId}</p>
      <p className="display my-4 tracking-[0.06em]" aria-label={code.split("").join(" ")}>{code.slice(0, 3)} {code.slice(3)}</p>
      <p className="mx-auto max-w-sm">{children}</p>
      <p className="mt-3 text-sm text-soft">
        Works once. Expires at {new Date(expires).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}.
      </p>
    </div>
  );
}
