"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { CATEGORIES, Ticket } from "@/components/tickets";
import { Arrow, Dialog, Empty, Field, Loading, Opening, Problem } from "@/components/ui";
import { apiRequest, useApi } from "@/lib/api";

interface Faq { id?: string; question: string; answer: string; category: string; keywords: string; used?: number }

export default function Knowledge() {
  const { data, error, reload } = useApi<Faq[]>("/faqs");
  const [editing, setEditing] = useState<Faq | null>(null);
  const [q, setQ] = useState("");
  const params = useSearchParams();
  const router = useRouter();
  const from = params.get("from");

  useEffect(() => {
    // Opened from a ticket: start a new article with the answer that was sent
    if (!from) return;
    apiRequest<Ticket>(`/tickets/${encodeURIComponent(from)}`).then((t) => {
      const sent = [...t.messages].reverse().find((m) => m.from !== "patient");
      const answer = (sent?.body ?? "").replace(/^Hi [^\n]*\n+/, "").replace(/\n+CURA Support\s*$/, "").trim();
      const category = params.get("category") ?? "";
      setEditing({ question: params.get("question") ?? "", answer, category: CATEGORIES.includes(category) ? category : "General", keywords: "" });
    }).catch(() => {});
    router.replace("/knowledge/");
  }, [from, params, router]);

  if (!data) return <Loading error={error} retry={reload} />;
  const shown = data.filter((f) => `${f.question} ${f.answer} ${f.category} ${f.keywords}`.toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <>
      <Opening title="Help articles" action={<button onClick={() => setEditing({ question: "", answer: "", category: "General", keywords: "" })} className="btn btn-green">New article <Arrow /></button>}>
        {data.length} articles. Curo answers patients and drafts replies from these, so a fix here fixes every future answer.
      </Opening>
      <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search articles" aria-label="Search articles" className="input mb-8 max-w-md" />
      {shown.length ? (
        <div className="rows">
          {shown.map((f) => (
            <button key={f.id} onClick={() => setEditing(f)} className="rowlink grid w-full gap-x-10 gap-y-1 py-5 text-left md:grid-cols-[150px_1fr_90px]">
              <span className="tag text-green">{f.category}</span>
              <span><span className="sub block">{f.question}</span><span className="mt-1 block max-w-3xl text-soft">{f.answer}</span></span>
              <span className="text-sm text-soft md:text-right">{f.used ? `Used ${f.used}×` : "Not used yet"}</span>
            </button>
          ))}
        </div>
      ) : <Empty title="No article matches" />}
      {editing && <Editor key={editing.id ?? "new"} faq={editing} onClose={() => setEditing(null)} onDone={() => { setEditing(null); reload(); }} />}
    </>
  );
}

function Editor({ faq, onClose, onDone }: { faq: Faq; onClose: () => void; onDone: () => void }) {
  const [form, setForm] = useState({ question: faq.question, answer: faq.answer, category: faq.category, keywords: faq.keywords });
  const [error, setError] = useState("");
  const [sure, setSure] = useState(false);
  const set = (k: string) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const run = async (method: string, body?: object) => {
    setError("");
    try {
      await apiRequest(faq.id ? `/faqs/${faq.id}` : "/faqs", method, body);
      onDone();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <Dialog title={faq.id ? "Edit article" : "New article"} onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); run(faq.id ? "PUT" : "POST", form); }} className="space-y-5">
        {!faq.id && faq.answer && <p className="border-l-2 border-clay pl-4">Remove anything personal. Articles are public.</p>}
        <Field label="Question"><input required minLength={8} maxLength={200} value={form.question} onChange={set("question")} className="input" /></Field>
        <Field label="Answer"><textarea required minLength={10} maxLength={2000} rows={6} value={form.answer} onChange={set("answer")} className="input" /></Field>
        <Field label="Category"><select value={form.category} onChange={set("category")} className="input">{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></Field>
        <Field label="Other words patients use (optional)"><input maxLength={200} value={form.keywords} onChange={set("keywords")} className="input" /></Field>
        <Problem>{error}</Problem>
        <div className="flex flex-wrap items-center gap-3">
          <button className="btn btn-green">Save article</button>
          {faq.id && (sure ? <button type="button" onClick={() => run("DELETE")} className="btn border-berry text-berry">Yes, delete it</button> : <button type="button" onClick={() => setSure(true)} className="btn">Delete</button>)}
        </div>
      </form>
    </Dialog>
  );
}
