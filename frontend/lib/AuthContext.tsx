"use client";

import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest, clearAuthAndRedirectToLogin } from "./api";

export type Role = "patient" | "doctor" | "support" | "admin";
export interface User { id: string; name: string; email: string; role: Role; patient_id?: string; specialty?: string; clinic?: string }
export interface Person {
  id: string; name: string; relationship: string; dob: string; blood_group: string; allergies: string; has_login: boolean; visits: number;
  open_tickets: number; last_visit: { date: string; doctor: string; reason: string } | null;
}

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  /** Everyone this patient may act for, themselves first. Empty for staff. */
  people: Person[];
  /** The family member currently on screen. */
  person: Person | null;
  setPerson: (id: string) => void;
  refreshPeople: () => Promise<void>;
  login: (token: string, user: User) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [people, setPeople] = useState<Person[]>([]);
  const [personId, setPersonId] = useState("");
  const router = useRouter();

  const refreshPeople = useCallback(async () => {
    const family = await apiRequest<{ members: Person[] }>("/family");
    setPeople(family.members);
  }, []);

  const enter = useCallback(async (u: User) => {
    if (u.role === "patient") await refreshPeople();
    setUser(u);
  }, [refreshPeople]);

  useEffect(() => {
    (async () => {
      try {
        if (sessionStorage.getItem("access_token")) {
          setPersonId(sessionStorage.getItem("person") || "");
          await enter(await apiRequest<User>("/auth/me"));
        }
      } catch {
        /* a 401 already cleared the session */
      }
      setIsLoading(false);
    })();
  }, [enter]);

  const login = async (token: string, u: User) => {
    sessionStorage.setItem("access_token", token);
    sessionStorage.removeItem("person");
    setPersonId("");
    await enter(u);
    router.push("/home/");
  };

  const logout = async () => {
    await apiRequest("/auth/logout", "POST").catch(() => {}); // signing out is logged, but must never be blocked
    setUser(null);
    setPeople([]);
    clearAuthAndRedirectToLogin();
  };

  const setPerson = (id: string) => {
    sessionStorage.setItem("person", id);
    setPersonId(id);
  };

  const person = people.find((p) => p.id === personId) ?? people[0] ?? null;
  return (
    <AuthContext.Provider value={{ user, isLoading, people, person, setPerson, refreshPeople, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within an AuthProvider");
  return context;
}
