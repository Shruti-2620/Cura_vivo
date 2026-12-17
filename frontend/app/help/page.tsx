"use client";

import { useEffect, useState } from "react";
import { Bar, Footer, PublicHeader } from "@/components/Shell";
import { Empty, Go, Loading } from "@/components/ui";
import { useApi } from "@/lib/api";

interface Faq { id: string; question: string; answer: string; category: string; keywords: string }

export default function Help() {
  const { data, error, reload } = useApi<Faq[]>("/faqs");
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("All");
  const [target, setTarget] = useState("");
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (data && id) {
      setTarget(id);
      requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ block: "center" }));
    }
  }, [data]);

  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = data?.filter((f) => (category === "All" || f.category === category) && words.every((w) => `${f.question} ${f.answer} ${f.keywords}`.toLowerCase().includes(w)));
  return (
    <>
      <Bar>In an emergency, call 112 now.</Bar>
      <PublicHeader />
      <main className="wrap max-w-[1000px]">
        <div className="pt-14 pb-10 text-center">
          <h1 className="display">How can we help?</h1>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search bills, reports, visiting hours…" aria-label="Search help articles" className="input mx-auto mt-10 block max-w-xl text-center text-lg" />
          <div className="mt-8 flex flex-wrap justify-center gap-2.5">
            {["All", ...new Set(data?.map((f) => f.category))].map((c) => <button key={c} aria-pressed={category === c} onClick={() => setCategory(c)} className="chip">{c}</button>)}
          </div>
        </div>
        {!shown ? <Loading error={error} retry={reload} /> : shown.length === 0 ? <Empty title="No article matches that">Sign in and raise a ticket, and a person will answer you.</Empty> : (
          <div className="rows">
            {shown.map((f) => (
              <details key={`${f.id}${f.id === target}`} id={f.id} open={f.id === target} className="group py-5">
                <summary className="flex list-none items-center justify-between gap-6 text-xl [&::-webkit-details-marker]:hidden">{f.question}<span aria-hidden className="text-2xl transition-transform group-open:rotate-45">+</span></summary>
                <p className="mt-3 max-w-2xl text-[17px] leading-relaxed">{f.answer}</p>
              </details>
            ))}
          </div>
        )}
        <p className="mt-10 text-center"><Go href="/tickets/">Still stuck? Raise a ticket</Go></p>
      </main>
      <Footer />
    </>
  );
}
