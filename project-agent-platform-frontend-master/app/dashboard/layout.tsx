"use client";

import { useAuth } from "@/lib/AuthContext";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import {
  IconBeau,
  IconBoard,
  IconClock,
  IconLogout,
  IconMark,
  IconPlug,
  IconSettings,
} from "@/components/icons";

const navItems = [
  { name: "Task Board", path: "/dashboard/todos", Icon: IconBoard },
  { name: "Beau", path: "/dashboard/jarvis", Icon: IconBeau },
  { name: "Integrations", path: "/dashboard/integrations", Icon: IconPlug },
  { name: "Automations", path: "/dashboard/automations", Icon: IconClock },
  { name: "Settings", path: "/dashboard/settings", Icon: IconSettings },
];

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user, activeOrganization, organizations, setActiveOrganization, logout, isLoading } =
    useAuth();
  const pathname = usePathname();
  const [googleConnected, setGoogleConnected] = useState<boolean | null>(null);

  useEffect(() => {
    if (!activeOrganization) {
      setGoogleConnected(null);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const data = await apiRequest("/api/v1/integrations/", {
          organizationId: activeOrganization.id.toString(),
        });
        if (cancelled) return;
        const list = Array.isArray(data) ? data : [];
        const ok = list.some((i: { integration_type?: string; name?: string }) => {
          const blob = `${i.integration_type || ""} ${i.name || ""}`.toLowerCase();
          return blob.includes("google") || blob.includes("gmail");
        });
        setGoogleConnected(ok);
      } catch {
        if (!cancelled) setGoogleConnected(null);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [activeOrganization]);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--surface-base)] text-[var(--muted)]">
        <span className="font-mono-meta text-xs tracking-wider uppercase">Loading…</span>
      </div>
    );
  }

  if (pathname === "/dashboard/jarvis") {
    return <>{children}</>;
  }

  const isTaskBoard = pathname.startsWith("/dashboard/todos");

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--surface-base)] text-[var(--foreground)]">
      <aside className="w-[4.5rem] lg:w-56 shrink-0 border-r border-white/8 bg-[var(--surface-panel)] flex flex-col z-20">
        <div className="h-16 flex items-center gap-2.5 px-4 border-b border-white/8">
          <span className="text-[var(--citrus)] shrink-0">
            <IconMark size={22} />
          </span>
          <span className="hidden lg:block font-semibold tracking-tight text-sm">
            Project Agent
          </span>
        </div>

        <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto min-h-0">
          {navItems.map(({ name, path, Icon }) => {
            const isActive = pathname.startsWith(path);
            return (
              <Link
                key={path}
                href={path}
                title={name}
                className={`group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors duration-200 ${
                  isActive
                    ? "bg-[var(--citrus)]/10 text-[var(--citrus)]"
                    : "text-[var(--muted)] hover:bg-white/5 hover:text-[var(--foreground)]"
                }`}
              >
                {isActive ? (
                  <span
                    className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 rounded-full bg-[var(--citrus)] animate-rail-active"
                    aria-hidden
                  />
                ) : null}
                <Icon size={20} className="shrink-0" />
                <span className="hidden lg:block font-medium truncate">{name}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-2 border-t border-white/8">
          <button
            type="button"
            onClick={logout}
            title="Log out"
            className="w-full flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-[var(--muted)] hover:text-[var(--coral)] hover:bg-[var(--coral)]/10 transition-colors cursor-pointer"
          >
            <IconLogout size={20} className="shrink-0" />
            <span className="hidden lg:block font-medium">Log out</span>
          </button>
        </div>
      </aside>

      <main className="flex-1 flex flex-col h-full min-h-0 overflow-hidden relative">
        <header className="h-16 shrink-0 border-b border-white/8 bg-[var(--surface-panel)]/80 flex items-center justify-between px-5 lg:px-8 z-10">
          <div className="flex items-center gap-3 min-w-0">
            <span className="text-xs font-mono-meta uppercase tracking-wider text-[var(--muted)] shrink-0">
              Workspace
            </span>
            {organizations.length > 0 ? (
              <select
                value={activeOrganization?.id || ""}
                onChange={(e) => {
                  const org = organizations.find((o) => o.id === parseInt(e.target.value, 10));
                  if (org) setActiveOrganization(org);
                }}
                className="bg-[var(--surface-input)] border border-white/10 rounded-md text-sm px-3 py-1.5 focus:border-[var(--citrus)] outline-none max-w-[14rem] truncate"
              >
                {organizations.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name}
                  </option>
                ))}
              </select>
            ) : (
              <Link
                href="/dashboard/settings"
                className="text-sm text-[var(--amber-wait)] hover:underline"
              >
                Create a workspace
              </Link>
            )}
          </div>

          <div className="flex items-center gap-3">
            {googleConnected !== null ? (
              <span
                className={`hidden sm:inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10px] font-mono-meta uppercase tracking-wider ${
                  googleConnected
                    ? "border-[var(--citrus)]/25 text-[var(--citrus)] bg-[var(--citrus)]/10"
                    : "border-white/10 text-[var(--muted)] bg-white/5"
                }`}
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    googleConnected ? "bg-[var(--citrus)]" : "bg-[var(--muted)]"
                  }`}
                />
                {googleConnected ? "Google on" : "Google off"}
              </span>
            ) : null}
            <div className="w-8 h-8 rounded-full bg-[var(--surface-elevated)] border border-white/10 flex items-center justify-center text-xs font-semibold text-[var(--citrus)]">
              {user?.username?.charAt(0).toUpperCase() || "U"}
            </div>
            <span className="hidden md:block text-sm font-medium truncate max-w-[8rem]">
              {user?.username}
            </span>
          </div>
        </header>

        <div
          className={
            isTaskBoard
              ? "flex-1 min-h-0 overflow-hidden relative z-0"
              : "flex-1 min-h-0 overflow-y-auto p-6 lg:p-8 relative z-0"
          }
        >
          {children}
        </div>
      </main>
    </div>
  );
}
