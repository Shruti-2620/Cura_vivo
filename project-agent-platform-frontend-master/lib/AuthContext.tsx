"use client";

import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { useRouter, usePathname } from "next/navigation";
import { API_BASE_URL, clearAuthAndRedirectToLogin } from "./api";

interface User {
  id: number;
  email: string;
  username: string;
  total_tokens_used?: number;
}

interface Organization {
  id: number;
  name: string;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  activeOrganization: Organization | null;
  organizations: Organization[];
  login: (token: string, user: User) => void;
  logout: () => void;
  setActiveOrganization: (org: Organization) => void;
  refreshOrganizations: () => Promise<void>;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [activeOrganization, setActiveOrganization] = useState<Organization | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    const storedToken = localStorage.getItem("access_token");
    const storedUser = localStorage.getItem("user");
    const storedOrg = localStorage.getItem("active_org");

    if (storedToken && storedUser) {
      setToken(storedToken);
      setUser(JSON.parse(storedUser));
      if (storedOrg) {
        setActiveOrganization(JSON.parse(storedOrg));
      }
      refreshOrganizations(storedToken);
    } else if (!pathname.startsWith("/auth")) {
      router.push("/auth/login");
    }
    setIsLoading(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount / route gate only
  }, [pathname, router]);

  const refreshOrganizations = async (authToken?: string) => {
    try {
      const activeToken = authToken || token;
      if (!activeToken) return;

      const res = await fetch(`${API_BASE_URL}/api/v1/organizations/`, {
        headers: { Authorization: `Bearer ${activeToken}` },
      });
      if (res.status === 401) {
        setToken(null);
        setUser(null);
        setActiveOrganization(null);
        setOrganizations([]);
        clearAuthAndRedirectToLogin();
        return;
      }
      if (res.ok) {
        const orgs = await res.json();
        setOrganizations(orgs);

        let currentActive = activeOrganization;
        if (!currentActive) {
          const stored = localStorage.getItem("active_org");
          if (stored) currentActive = JSON.parse(stored);
        }

        const isValid =
          currentActive && orgs.some((o: Organization) => o.id === currentActive?.id);

        if (orgs.length > 0 && (!currentActive || !isValid)) {
          setActiveOrganization(orgs[0]);
          localStorage.setItem("active_org", JSON.stringify(orgs[0]));
        }
      }
    } catch (e) {
      console.error("Failed to load orgs", e);
    }
  };

  const login = (newToken: string, userData: User) => {
    localStorage.setItem("access_token", newToken);
    localStorage.setItem("user", JSON.stringify(userData));
    setToken(newToken);
    setUser(userData);
    refreshOrganizations(newToken);
    router.push("/dashboard");
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    setActiveOrganization(null);
    setOrganizations([]);
    clearAuthAndRedirectToLogin();
  };

  const handleSetActiveOrg = (org: Organization) => {
    setActiveOrganization(org);
    localStorage.setItem("active_org", JSON.stringify(org));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        activeOrganization,
        organizations,
        login,
        logout,
        setActiveOrganization: handleSetActiveOrg,
        refreshOrganizations,
        isLoading,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
