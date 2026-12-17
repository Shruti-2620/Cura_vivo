"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { useAuth, User } from "@/lib/AuthContext";
import { RecordArt } from "./Art";
import { Logo } from "./Shell";
import { Arrow, Field, Problem } from "./ui";

interface Demo { accounts: { role: string; name: string; email: string; note: string }[]; password?: string }

/** Login and registration share one screen. */
export default function Entry({ mode }: { mode: "login" | "register" }) {
  const { login } = useAuth();
  const [form, setForm] = useState({ name: "", email: "", password: "", dob: "", phone: "" });
  const [demo, setDemo] = useState<Demo>({ accounts: [] });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const isNew = mode === "register";

  useEffect(() => {
    if (window.location.search.includes("expired")) setError("You were signed out. Please sign in again to carry on.");
  }, []);
  useEffect(() => {
    if (!isNew) apiRequest<Demo>("/auth/demo").then(setDemo).catch(() => {});
  }, [isNew]);

  const submit = async (data: object) => {
    setBusy(true);
    setError("");
    try {
      const res = await apiRequest<{ token: string; user: User }>(`/auth/${mode}`, "POST", data);
      await login(res.token, res.user);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  const input = (k: keyof typeof form, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}, hint?: string) => (
    <Field label={label} hint={hint}><input required value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} className="input" {...props} /></Field>
  );

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="sticky top-0 hidden h-screen overflow-hidden lg:block"><RecordArt /></div>
      <div className="flex flex-col px-6 py-7 sm:px-14">
        <Logo />
        <main className="my-auto w-full max-w-md py-12">
          <h1 className="title">{isNew ? "Start your record" : "Welcome back"}</h1>
          <p className="mt-3">
            {isNew ? "Already have an account? " : "New to CURA? "}
            <Link href={isNew ? "/login/" : "/register/"} className="font-normal underline underline-offset-4">{isNew ? "Sign in" : "Create an account"}</Link>
          </p>
          <form onSubmit={(e) => { e.preventDefault(); submit(isNew ? form : { email: form.email, password: form.password }); }} className="mt-10 space-y-6">
            {isNew && input("name", "Full name", { autoComplete: "name", minLength: 2, maxLength: 80 })}
            {input("email", "Email", { type: "email", autoComplete: "email" })}
            {input("password", "Password", { type: "password", autoComplete: isNew ? "new-password" : "current-password", minLength: isNew ? 8 : 1, maxLength: 72 }, isNew ? "At least 8 characters" : undefined)}
            {isNew && input("dob", "Date of birth", { type: "date", max: new Date().toISOString().slice(0, 10) })}
            {isNew && input("phone", "Phone (optional)", { type: "tel", autoComplete: "tel", required: false, maxLength: 20 })}
            <Problem>{error}</Problem>
            <button disabled={busy} className="btn btn-green w-full">{isNew ? "Create account" : "Sign in"} <Arrow /></button>
          </form>
          {!!demo.accounts.length && (
            <section className="mt-12">
              <h2 className="sub">Try a demo account</h2>
              <ul className="rows mt-3">
                {demo.accounts.map((a) => (
                  <li key={a.email}>
                    <button disabled={busy} onClick={() => submit({ email: a.email, password: demo.password })} className="rowlink flex w-full items-baseline justify-between gap-4 py-3 text-left">
                      <span><span className="font-normal">{a.name}</span><br /><span className="text-sm text-soft">{a.note}</span></span>
                      <span className="tag text-green">{a.role}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
