"use client";

import Link from "next/link";
import { useState } from "react";
import { BottleArt, FeatureArt, PhoneArt, RecordArt } from "@/components/Art";
import { Bar, Footer, PublicHeader } from "@/components/Shell";
import { Arrow, Go } from "@/components/ui";

const FEATURES = [
  { kind: "record", tag: "for every visit", color: "text-clay", title: "the record", text: "Notes and prescriptions in one timeline", href: "/register/", cta: "Start your record" },
  { kind: "curo", tag: "always there", color: "text-green", title: "Curo", text: "The assistant that finds it or asks for you", href: "/login/", cta: "Ask Curo" },
  { kind: "family", tag: "small and grown", color: "text-berry", title: "the family", text: "Children and parents, each with their own record", href: "/register/", cta: "Add your family" },
] as const;

const ROLES = {
  Patients: ["See every visit, note and prescription, newest first", "Show a one-time code to let a new doctor in", "See who opened your record, and who was refused", "Raise a ticket and watch it move from Open to Resolved"],
  Doctors: ["Check a patient in with their ID and one-time code", "Read the history before you start writing", "Sign notes and prescriptions as plain text", "Answer questions from patients you have treated"],
  "Support staff": ["Open a ticket and find a reply already drafted", "Edit it, check the source article, then send", "Turn a good answer into a new help article", "Pass medical questions to the patient's own doctor"],
};

export default function Landing() {
  const [role, setRole] = useState<keyof typeof ROLES>("Patients");
  return (
    <>
      <Bar><Link href="/register/" className="go">New here? Start your health record in a minute <Arrow /></Link></Bar>
      <PublicHeader />
      <main>
        <section className="wrap">
          <div className="grid h-[clamp(320px,62vh,640px)] grid-cols-2 md:grid-cols-3">
            <div className="hidden overflow-hidden md:block"><BottleArt /></div>
            <div className="overflow-hidden"><RecordArt /></div>
            <div className="overflow-hidden"><PhoneArt /></div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-6 pt-7">
            <h1 className="title">One record that follows you</h1>
            <Link href="/register/" className="btn">Create account <Arrow /></Link>
          </div>
        </section>

        <section className="wrap pt-32 text-center md:pt-48">
          <h2 className="display mx-auto max-w-[12ch]">Your health, all in one place</h2>
          <p className="mx-auto mt-6 max-w-[660px] text-[17px] leading-relaxed">No more paper files from clinic to clinic. Your doctors write in one record, your family stays together, and help is one message away.</p>
          <ul className="mx-auto mt-8 grid max-w-3xl grid-cols-2 gap-y-6 text-[15px] font-normal text-green md:grid-cols-4 md:divide-x md:divide-line">
            {["Only doctors you have visited", "Every view is logged", "A person checks every reply", "Separate record for each child"].map((x) => <li key={x} className="px-6">{x}</li>)}
          </ul>
          <div className="mt-20 grid gap-16 md:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.kind} id={f.kind === "family" ? "family" : undefined}>
                <FeatureArt kind={f.kind} />
                <p className={`tag mt-8 ${f.color}`}>{f.tag}</p>
                <h3 className="mt-2 text-[36px] leading-tight tracking-[-0.02em]">{f.title}</h3>
                <p className="mt-1 mb-6 text-[17px]">{f.text}</p>
                <Link href={f.href} className="btn">{f.cta} <Arrow /></Link>
              </div>
            ))}
          </div>
        </section>

        <section id="how" className="wrap pt-32 md:pt-48">
          <h2 className="title text-center">Made for everyone in the room</h2>
          <div role="tablist" aria-label="Choose a role" className="mt-9 flex flex-wrap justify-center gap-3">
            {(Object.keys(ROLES) as (keyof typeof ROLES)[]).map((r) => <button key={r} role="tab" aria-selected={role === r} onClick={() => setRole(r)} className="chip">{r}</button>)}
          </div>
          <div className="mt-14 grid gap-12 lg:grid-cols-[1.35fr_1fr] lg:gap-20">
            <div className="h-[420px] overflow-hidden bg-mist lg:h-[560px]">{role === "Patients" ? <PhoneArt whole /> : role === "Doctors" ? <BottleArt whole /> : <RecordArt whole />}</div>
            <div role="tabpanel" key={role} className="rise self-center">
              <div className="flex items-baseline justify-between gap-6"><h3 className="head">{role}</h3><Go href="/login/">Try it</Go></div>
              <ol className="rows mt-6">{ROLES[role].map((x, i) => <li key={x} className="flex gap-6 py-5 text-[17px]"><span className="text-green">{i + 1}</span>{x}</li>)}</ol>
            </div>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
