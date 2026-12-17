"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

/** Agents gallery removed — twin work lives on Task Board. */
export default function AgentsRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard/todos");
  }, [router]);
  return (
    <div className="flex h-40 items-center justify-center text-[var(--muted)] font-mono-meta text-xs uppercase tracking-wider">
      Redirecting…
    </div>
  );
}
