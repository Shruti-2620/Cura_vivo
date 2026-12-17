"use client";

import { ChevronDown, LogOut, Menu, MessageCircle, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, Suspense, useEffect, useState } from "react";
import { Role, useAuth } from "@/lib/AuthContext";
import CuroChat from "./CuroChat";
import { first } from "./ui";

const NAV: Record<Role, [string, string][]> = {
  patient: [["Home", "/home/"], ["My history", "/history/"], ["Family", "/family/"], ["Tickets", "/tickets/"], ["Curo", "/curo/"]],
  doctor: [["Home", "/home/"], ["Patients", "/patients/"], ["Questions", "/tickets/"]],
  support: [["Home", "/home/"], ["Tickets", "/tickets/"], ["Help articles", "/knowledge/"]],
  admin: [["Home", "/home/"], ["People", "/users/"], ["Tickets", "/tickets/"], ["Help articles", "/knowledge/"], ["Audit log", "/audit/"]],
};
/** Which roles may open which page. The API enforces the same rules; this only avoids dead ends. */
const ALLOWED: Record<string, Role[]> = {
  history: ["patient"], family: ["patient"], curo: ["patient"], profile: ["patient"], "new-ticket": ["patient"],
  patients: ["doctor"], patient: ["doctor"], knowledge: ["support", "admin"], users: ["admin"], audit: ["admin"],
};

export function Logo() {
  return <Link href="/" aria-label="CURA home" className="text-[34px] font-medium leading-none tracking-[-0.06em]">cura</Link>;
}

export function Bar({ children }: { children: ReactNode }) {
  return <div className="bg-mist px-5 py-[9px] text-center text-[14px] font-normal text-green">{children}</div>;
}

export function PublicHeader() {
  const { user } = useAuth();
  return (
    <header className="wrap flex h-[76px] items-center gap-8">
      <Logo />
      <nav aria-label="Main" className="hidden gap-8 font-normal md:flex">
        <Link href="/#how">How it works</Link>
        <Link href="/#family">Families</Link>
        <Link href="/help/">Help</Link>
      </nav>
      <div className="ml-auto flex items-center gap-6 font-normal">
        <Link href="/help/" className="md:hidden">Help</Link>
        {user ? <Link href="/home/" className="btn btn-sm">Open my account</Link> : (
          <>
            <Link href="/login/">Sign in</Link>
            <Link href="/register/" className="btn btn-sm hidden sm:inline-flex">Create account</Link>
          </>
        )}
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="mt-28 border-t border-line pb-16">
      <div className="wrap flex flex-wrap items-center justify-between gap-6 py-10 text-[15px]">
        <p>In an emergency, call <a href="tel:112" className="font-medium underline underline-offset-4">112</a>. CURA is not for emergencies.</p>
        <p className="text-soft">Demo project. All patients are fictional.</p>
      </div>
    </footer>
  );
}

function PersonSwitcher() {
  const { people, person, setPerson } = useAuth();
  if (people.length < 2 || !person) return null;
  return (
    <label className="relative inline-flex items-center">
      <span className="sr-only">Show records for</span>
      <select value={person.id} onChange={(e) => setPerson(e.target.value)}
        className="chip appearance-none bg-white pr-10 pl-5 max-w-[200px]">
        {people.map((p) => <option key={p.id} value={p.id}>{p.relationship === "Me" ? `${first(p.name)} (me)` : first(p.name)}</option>)}
      </select>
      <ChevronDown size={15} strokeWidth={1.5} className="pointer-events-none absolute right-4" aria-hidden />
    </label>
  );
}

export default function Portal({ children }: { children: ReactNode }) {
  const { user, isLoading, person, logout } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const [menu, setMenu] = useState(false);
  const page = path.split("/")[1];
  const allowed = !ALLOWED[page] || (user && ALLOWED[page].includes(user.role));

  useEffect(() => {
    if (isLoading) return;
    if (!user) router.replace("/login/");
    else if (!allowed) router.replace("/home/");
  }, [isLoading, user, allowed, router]);
  useEffect(() => setMenu(false), [path]);

  if (!user || !allowed) return <p className="py-32 text-center text-soft" role="status">Loading…</p>;

  const nav = NAV[user.role];
  const active = (href: string) => path === href || (href === "/tickets/" && ["ticket", "new-ticket"].includes(page)) || (href === "/patients/" && page === "patient");
  const viewing = person && person.relationship !== "Me" ? person : null;
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-white focus:p-3">Skip to content</a>
      <Bar>
        {viewing ? <>You are viewing {first(viewing.name)}&rsquo;s records. {first(viewing.name)} has their own separate history.</>
          : user.role === "patient" ? <>Only you, your linked family and doctors you have agreed to can open your records.</>
          : user.role === "doctor" ? <>You can open a record only with the patient&rsquo;s consent. Every view is logged under your name.</>
          : <>Medical records are not visible to this account.</>}
      </Bar>
      <header className="sticky top-0 z-30 bg-white">
        <div className="wrap flex h-[76px] items-center gap-9">
          <Logo />
          <nav aria-label="Main" className="hidden gap-8 font-normal lg:flex">
            {nav.map(([label, href]) => (
              <Link key={href} href={href} aria-current={active(href) ? "page" : undefined}
                className={`border-b py-1 transition-colors ${active(href) ? "border-green text-green" : "border-transparent hover:border-ink"}`}>{label}</Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-5 font-normal">
            {user.role === "patient" && <PersonSwitcher />}
            {user.role === "patient" && <Link href="/profile/" className="hidden lg:block">Profile</Link>}
            {user.role !== "patient" && <span className="hidden sm:block">{user.name}</span>}
            <button onClick={logout} className="hidden lg:block" aria-label="Sign out" title="Sign out"><LogOut size={19} strokeWidth={1.4} /></button>
            <button onClick={() => setMenu(!menu)} className="lg:hidden" aria-expanded={menu} aria-label="Menu">
              {menu ? <X size={24} strokeWidth={1.4} /> : <Menu size={24} strokeWidth={1.4} />}
            </button>
          </div>
        </div>
        {menu && (
          <nav aria-label="Menu" className="wrap rows border-b border-line pb-6 lg:hidden">
            {[...nav, ...(user.role === "patient" ? [["Profile", "/profile/"]] : [])].map(([label, href]) => (
              <Link key={href} href={href} className="block py-4 text-xl">{label}</Link>
            ))}
            <button onClick={logout} className="block w-full py-4 text-left text-xl">Sign out</button>
          </nav>
        )}
      </header>
      <main id="main" className="wrap flex-1"><Suspense fallback={null}>{children}</Suspense></main>
      <Footer />
      {user.role === "patient" && page !== "curo" && <Launcher />}
    </div>
  );
}

/** Floating assistant in the corner, on every patient page. */
function Launcher() {
  const [open, setOpen] = useState(false);
  return (
    <>
      {open && (
        <section aria-label="Curo assistant" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
          className="rise fixed inset-0 z-40 flex flex-col bg-white sm:inset-auto sm:right-6 sm:bottom-24 sm:h-[min(640px,calc(100vh-130px))] sm:w-[410px] sm:rounded-[20px] sm:shadow-[0_12px_50px_rgba(67,76,78,0.25)]">
          <CuroChat compact onClose={() => setOpen(false)} />
        </section>
      )}
      <button onClick={() => setOpen(!open)} aria-expanded={open}
        className="fixed right-5 bottom-5 z-30 inline-flex items-center gap-2.5 rounded-full bg-white px-6 py-3.5 font-normal shadow-[0_4px_24px_rgba(67,76,78,0.22)] transition-colors hover:bg-mist sm:right-6 sm:bottom-6">
        <MessageCircle size={18} strokeWidth={1.4} aria-hidden /> {open ? "Close Curo" : "Ask Curo…"}
      </button>
    </>
  );
}
