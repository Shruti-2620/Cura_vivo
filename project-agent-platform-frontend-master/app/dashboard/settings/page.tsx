"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/AuthContext";
import { apiRequest } from "@/lib/api";
import { Button, EmptyState, PageHeader } from "@/components/ui";
import BlockedSenders from "./BlockedSenders";

interface KnowledgeBase {
  id: number;
  name: string;
  description: string;
  created_at: string;
}

export default function SettingsPage() {
  const { activeOrganization, organizations, refreshOrganizations, logout, setActiveOrganization } =
    useAuth();

  const [orgName, setOrgName] = useState("");
  const [orgDescription, setOrgDescription] = useState("");
  const [creatingOrg, setCreatingOrg] = useState(false);
  const [orgBusy, setOrgBusy] = useState(false);

  const [bases, setBases] = useState<KnowledgeBase[]>([]);
  const [kbName, setKbName] = useState("");
  const [kbDescription, setKbDescription] = useState("");
  const [creatingKb, setCreatingKb] = useState(false);
  const [kbBusy, setKbBusy] = useState(false);
  const [selectedKb, setSelectedKb] = useState<KnowledgeBase | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [fullName, setFullName] = useState("");
  const [aboutMe, setAboutMe] = useState("");
  const [role, setRole] = useState("");
  const [company, setCompany] = useState("");
  const [tone, setTone] = useState("");
  const [profileBusy, setProfileBusy] = useState(false);
  const [profileStatus, setProfileStatus] = useState("");

  const loadProfile = async () => {
    try {
      const data = await apiRequest("/api/users/me/profile", { method: "GET" });
      const p = data?.profile || {};
      setFullName(p.full_name || "");
      setAboutMe(p.about_me || "");
      setRole(p.role || "");
      setCompany(p.company || "");
      setTone(p.tone || "");
    } catch (err) {
      console.error(err);
    }
  };

  const loadBases = async () => {
    if (!activeOrganization) {
      setBases([]);
      return;
    }
    try {
      const data = await apiRequest("/api/v1/knowledge/bases", {
        method: "GET",
        organizationId: activeOrganization.id.toString(),
      });
      setBases(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadBases();
  }, [activeOrganization]);

  useEffect(() => {
    loadProfile();
  }, []);

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.hash === "#knowledge") {
      document.getElementById("knowledge")?.scrollIntoView({ behavior: "smooth" });
    }
  }, []);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setProfileBusy(true);
    setProfileStatus("");
    try {
      await apiRequest("/api/users/me/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName,
          about_me: aboutMe,
          role,
          company,
          tone,
        }),
      });
      setProfileStatus("Saved — your twin will use this on every run.");
    } catch (err) {
      console.error(err);
      setProfileStatus("Failed to save profile.");
    } finally {
      setProfileBusy(false);
    }
  };

  const handleCreateOrg = async (e: FormEvent) => {
    e.preventDefault();
    setOrgBusy(true);
    try {
      await apiRequest("/api/v1/organizations/", {
        method: "POST",
        body: JSON.stringify({ name: orgName, description: orgDescription }),
      });
      await refreshOrganizations();
      setCreatingOrg(false);
      setOrgName("");
      setOrgDescription("");
    } catch (err) {
      console.error(err);
      alert("Failed to create organization");
    } finally {
      setOrgBusy(false);
    }
  };

  const handleCreateKb = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeOrganization) return;
    setKbBusy(true);
    const formData = new FormData();
    formData.append("name", kbName);
    if (kbDescription) formData.append("description", kbDescription);
    try {
      await apiRequest("/api/v1/knowledge/bases", {
        method: "POST",
        body: formData,
        organizationId: activeOrganization.id.toString(),
      });
      await loadBases();
      setCreatingKb(false);
      setKbName("");
      setKbDescription("");
    } catch (err) {
      console.error(err);
      alert("Failed to create knowledge base");
    } finally {
      setKbBusy(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedKb || !activeOrganization) return;
    setUploading(true);
    setUploadStatus(`Parsing ${file.name}…`);
    const formData = new FormData();
    formData.append("kb_id", selectedKb.id.toString());
    formData.append("file", file);
    try {
      const res = await apiRequest("/api/v1/knowledge/documents", {
        method: "POST",
        body: formData,
        organizationId: activeOrganization.id.toString(),
      });
      setUploadStatus(`Uploaded — status: ${res.document_status}`);
      setTimeout(() => {
        setSelectedKb(null);
        setUploadStatus("");
      }, 2500);
    } catch (err) {
      console.error(err);
      setUploadStatus("Upload failed.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-12 pb-16">
      <PageHeader
        title="Settings"
        description="Tell your twin who you are, then workspace and knowledge."
      />

      <section id="about-me" className="space-y-4">
        <h2 className="text-sm font-mono-meta uppercase tracking-wider text-[var(--muted)]">
          About you (for your twin)
        </h2>
        <p className="text-sm text-[var(--muted)]">
          The agent loads this first on every chat — who you are, how you work, and how you sound.
        </p>
        <form
          onSubmit={handleSaveProfile}
          className="glass-panel rounded-xl p-5 space-y-4 border border-white/10"
        >
          <div>
            <label className="block text-xs text-[var(--muted)] mb-1.5">Full name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full glass-input"
              placeholder="Pat Owner"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-[var(--muted)] mb-1.5">Role / title</label>
              <input
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className="w-full glass-input"
                placeholder="Founder, PM, …"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--muted)] mb-1.5">Company</label>
              <input
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                className="w-full glass-input"
                placeholder="Optional"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[var(--muted)] mb-1.5">Tone / voice</label>
            <input
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="w-full glass-input"
              placeholder="Direct, warm, formal…"
            />
          </div>
          <div>
            <label className="block text-xs text-[var(--muted)] mb-1.5">About me</label>
            <textarea
              value={aboutMe}
              onChange={(e) => setAboutMe(e.target.value)}
              className="w-full glass-input min-h-[120px] resize-y"
              placeholder="Who you are, what you care about, how you like work done (scheduling, docs, mail)…"
            />
          </div>
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={profileBusy}>
              {profileBusy ? "Saving…" : "Save for twin"}
            </Button>
            {profileStatus ? (
              <span className="text-xs text-[var(--muted)]">{profileStatus}</span>
            ) : null}
          </div>
        </form>
      </section>

      <section className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-sm font-mono-meta uppercase tracking-wider text-[var(--muted)]">
            Workspaces
          </h2>
          <Button variant="secondary" onClick={() => setCreatingOrg(true)}>
            New workspace
          </Button>
        </div>

        {creatingOrg ? (
          <form
            onSubmit={handleCreateOrg}
            className="glass-panel rounded-xl p-5 space-y-4 border border-[var(--citrus)]/20"
          >
            <div>
              <label className="block text-xs text-[var(--muted)] mb-1.5">Name</label>
              <input
                value={orgName}
                onChange={(e) => setOrgName(e.target.value)}
                className="w-full glass-input"
                required
                placeholder="Acme"
              />
            </div>
            <div>
              <label className="block text-xs text-[var(--muted)] mb-1.5">Description</label>
              <input
                value={orgDescription}
                onChange={(e) => setOrgDescription(e.target.value)}
                className="w-full glass-input"
                placeholder="Optional"
              />
            </div>
            <div className="flex gap-2">
              <Button type="submit" disabled={orgBusy}>
                {orgBusy ? "Saving…" : "Save workspace"}
              </Button>
              <Button type="button" variant="ghost" onClick={() => setCreatingOrg(false)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : null}

        {organizations.length === 0 && !creatingOrg ? (
          <EmptyState
            title="No workspace yet"
            description="Create one to run the twin on Task Board."
            actionLabel="Create workspace"
            onAction={() => setCreatingOrg(true)}
          />
        ) : (
          <ul className="divide-y divide-white/8 rounded-xl border border-white/8 overflow-hidden bg-[var(--surface-panel)]">
            {organizations.map((org) => {
              const active = activeOrganization?.id === org.id;
              return (
                <li
                  key={org.id}
                  className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-white/[0.03]"
                >
                  <div className="min-w-0">
                    <p className="font-medium truncate">{org.name}</p>
                    <p className="text-xs font-mono-meta text-[var(--muted)]">id {org.id}</p>
                  </div>
                  {active ? (
                    <span className="text-[10px] font-mono-meta uppercase tracking-wider text-[var(--citrus)]">
                      Active
                    </span>
                  ) : (
                    <Button
                      variant="ghost"
                      className="text-xs"
                      onClick={() => setActiveOrganization(org)}
                    >
                      Switch
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section id="knowledge" className="space-y-4 scroll-mt-8">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-sm font-mono-meta uppercase tracking-wider text-[var(--muted)]">
            Knowledge
          </h2>
          <Button
            variant="secondary"
            onClick={() => setCreatingKb(true)}
            disabled={!activeOrganization}
          >
            New base
          </Button>
        </div>

        {!activeOrganization ? (
          <p className="text-sm text-[var(--muted)]">Select a workspace to manage knowledge.</p>
        ) : (
          <>
            {creatingKb ? (
              <form
                onSubmit={handleCreateKb}
                className="glass-panel rounded-xl p-5 space-y-4 border border-[var(--citrus)]/20"
              >
                <div>
                  <label className="block text-xs text-[var(--muted)] mb-1.5">Name</label>
                  <input
                    value={kbName}
                    onChange={(e) => setKbName(e.target.value)}
                    className="w-full glass-input"
                    required
                    placeholder="Policies"
                  />
                </div>
                <div>
                  <label className="block text-xs text-[var(--muted)] mb-1.5">Description</label>
                  <input
                    value={kbDescription}
                    onChange={(e) => setKbDescription(e.target.value)}
                    className="w-full glass-input"
                    placeholder="Optional"
                  />
                </div>
                <div className="flex gap-2">
                  <Button type="submit" disabled={kbBusy}>
                    {kbBusy ? "Saving…" : "Save base"}
                  </Button>
                  <Button type="button" variant="ghost" onClick={() => setCreatingKb(false)}>
                    Cancel
                  </Button>
                </div>
              </form>
            ) : null}

            {bases.length === 0 && !creatingKb ? (
              <div className="rounded-xl border border-dashed border-white/10 px-6 py-10 text-center text-sm text-[var(--muted)]">
                No knowledge bases yet. Add one to upload reference docs.
              </div>
            ) : (
              <ul className="divide-y divide-white/8 rounded-xl border border-white/8 overflow-hidden bg-[var(--surface-panel)]">
                {bases.map((kb) => (
                  <li key={kb.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedKb(kb)}
                      className="w-full text-left px-4 py-3 hover:bg-white/[0.03] transition-colors cursor-pointer"
                    >
                      <p className="font-medium">{kb.name}</p>
                      <p className="text-xs text-[var(--muted)] truncate mt-0.5">
                        {kb.description || "No description"}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </section>

      <BlockedSenders />

      <section className="space-y-3 pt-4 border-t border-white/8">
        <h2 className="text-sm font-mono-meta uppercase tracking-wider text-[var(--muted)]">
          Account
        </h2>
        <Button variant="danger" onClick={logout}>
          Log out
        </Button>
      </section>

      {selectedKb ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 animate-fade-in">
          <div className="bg-[var(--surface-elevated)] border border-white/10 max-w-md w-full p-6 rounded-xl relative">
            <button
              type="button"
              onClick={() => setSelectedKb(null)}
              className="absolute top-3 right-3 text-[var(--muted)] hover:text-white text-sm cursor-pointer"
            >
              Close
            </button>
            <h3 className="text-lg font-semibold mb-1">Upload document</h3>
            <p className="text-sm text-[var(--muted)] mb-5">
              To <span className="text-[var(--citrus)]">{selectedKb.name}</span>
            </p>
            <label
              className={`flex flex-col items-center justify-center border border-dashed rounded-xl p-8 cursor-pointer transition-colors ${
                uploading
                  ? "border-[var(--citrus)]/40 bg-[var(--citrus)]/5"
                  : "border-white/15 hover:border-[var(--citrus)]/40"
              }`}
            >
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleFileUpload}
                accept=".pdf,.docx,.xlsx,.pptx,.txt,.csv,.md,.png,.jpg,.jpeg,.webp"
                className="hidden"
                disabled={uploading}
              />
              <span className="text-sm text-[var(--citrus)] font-medium">Choose file</span>
              <span className="text-xs text-[var(--muted)] mt-1">PDF, DOCX, TXT, CSV, MD</span>
            </label>
            {uploadStatus ? (
              <p className="mt-4 text-center text-sm text-[var(--muted)] font-mono-meta">
                {uploadStatus}
              </p>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
