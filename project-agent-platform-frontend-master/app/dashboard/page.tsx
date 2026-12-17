"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function DashboardIndex() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/dashboard/todos");
  }, [router]);

  return (
    <div className="flex h-full items-center justify-center bg-[var(--surface-base)]">
      <p className="font-mono-meta text-xs uppercase tracking-wider text-[var(--muted)]">
        Opening Task Board…
      </p>
    </div>
  );
}
