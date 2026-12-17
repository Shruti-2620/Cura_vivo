"use client";

import { FormEvent, useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { Button } from "@/components/ui";

const BLOCKLIST_ENDPOINT = "/api/v1/gmail/blocked-senders";

export default function BlockedSenders() {
  const [emails, setEmails] = useState<string[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  useEffect(() => {
    apiRequest(BLOCKLIST_ENDPOINT, { method: "GET" })
      .then((res: { emails?: string[] }) => setEmails(Array.isArray(res?.emails) ? res.emails : []))
      .catch((err) => {
        console.error(err);
        setStatus("Could not load blocked senders.");
      })
      .finally(() => setLoaded(true));
  }, []);

  const handleBlock = async (e: FormEvent) => {
    e.preventDefault();
    const email = newEmail.trim();
    if (!email) return;
    setBusy(true);
    setStatus("");
    try {
      const res = await apiRequest(BLOCKLIST_ENDPOINT, {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      const saved = String(res?.email || email.toLowerCase());
      setEmails((prev) => (prev.includes(saved) ? prev : [saved, ...prev]));
      setNewEmail("");
    } catch (err) {
      console.error(err);
      setStatus(err instanceof Error ? err.message : "Failed to block sender.");
    } finally {
      setBusy(false);
    }
  };

  const handleUnblock = async (email: string) => {
    setStatus("");
    try {
      await apiRequest(`${BLOCKLIST_ENDPOINT}/${encodeURIComponent(email)}`, { method: "DELETE" });
      setEmails((prev) => prev.filter((e) => e !== email));
    } catch (err) {
      console.error(err);
      setStatus(err instanceof Error ? err.message : "Failed to unblock sender.");
    }
  };

  return (
    <section id="blocked-senders" className="space-y-4 scroll-mt-8">
      <h2 className="text-sm font-mono-meta uppercase tracking-wider text-[var(--muted)]">
        Blocked senders
      </h2>
      <p className="text-sm text-[var(--muted)]">
        Mail from these addresses is ignored before your twin reads it — no task, no tokens.
      </p>

      <form onSubmit={handleBlock} className="flex gap-2">
        <input
          type="email"
          value={newEmail}
          onChange={(e) => setNewEmail(e.target.value)}
          className="flex-1 glass-input"
          placeholder="someone@example.com"
          aria-label="Email address to block"
        />
        <Button type="submit" variant="secondary" disabled={busy || !newEmail.trim()}>
          {busy ? "Blocking…" : "Block"}
        </Button>
      </form>

      {status ? <p className="text-xs text-red-300">{status}</p> : null}

      {!loaded ? null : emails.length === 0 ? (
        <div className="rounded-xl border border-dashed border-white/10 px-6 py-8 text-center text-sm text-[var(--muted)]">
          No blocked senders. Use “Block sender” on a mail task or add one above.
        </div>
      ) : (
        <ul className="divide-y divide-white/8 rounded-xl border border-white/8 overflow-hidden bg-[var(--surface-panel)]">
          {emails.map((email) => (
            <li key={email} className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-white/[0.03]">
              <span className="font-mono-meta text-sm truncate">{email}</span>
              <Button variant="ghost" className="text-xs" onClick={() => handleUnblock(email)}>
                Unblock
              </Button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
