"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

/** Home retired — Task Board is the twin hub. */
export default function HomeRedirect() {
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
