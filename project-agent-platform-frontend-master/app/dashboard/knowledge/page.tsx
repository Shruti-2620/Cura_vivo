"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function KnowledgeRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard/settings#knowledge");
  }, [router]);
  return (
    <div className="flex h-40 items-center justify-center text-[var(--muted)] font-mono-meta text-xs uppercase tracking-wider">
      Redirecting…
    </div>
  );
}
