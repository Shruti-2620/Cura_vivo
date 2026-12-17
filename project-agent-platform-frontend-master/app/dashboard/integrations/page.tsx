"use client";

import { useState, useEffect, useRef } from "react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";
import Nango from '@nangohq/frontend';

type Integration = {
  id: string;
  integration_type: string;
  name: string;
  needs_reauth?: boolean;
};

type Provider = {
  provider_config_key: string;
  name: string;
  ui_type: string;
  icon: string;
  color: string;
  description: string;
  supported_webhooks?: string[];
};

type SaveState = "idle" | "saving" | "saved" | "error";

export default function IntegrationsPage() {
  const { activeOrganization, user } = useAuth();
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [availableProviders, setAvailableProviders] = useState<Provider[]>([]);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState<string | null>(null);
  const [expandedCard, setExpandedCard] = useState<string | null>(null);
  const [directives, setDirectives] = useState<Record<string, Record<string, {enabled: boolean, instructions: string}>>>({});
  const [saveState, setSaveState] = useState<Record<string, SaveState>>({});
  const textareaRefs = useRef<Record<string, HTMLTextAreaElement | null>>({});

  const fetchIntegrations = async () => {
    if (!activeOrganization) return;
    try {
      const [data, providersData] = await Promise.all([
        apiRequest("/api/v1/integrations/", { organizationId: activeOrganization.id.toString() }),
        apiRequest("/api/v1/integrations/providers", { organizationId: activeOrganization.id.toString() }),
      ]);
      setIntegrations(data);
      setAvailableProviders(providersData);
      return providersData;
    } catch (err) {
      console.error(err);
      return [];
    } finally {
      setLoading(false);
    }
  };

  const fetchPreferences = async (providerKey: string, supportedWebhooks: string[] = []) => {
    try {
      const data = await apiRequest(`/api/v1/integrations/${providerKey}/preferences`, {
        organizationId: activeOrganization?.id.toString(),
      });
      let prefs = data.custom_instructions || {};
      if (Object.keys(prefs).length === 0 && supportedWebhooks.length > 0) {
        prefs = supportedWebhooks.reduce((acc, webhook) => ({
          ...acc,
          [webhook]: { enabled: true, instructions: "" }
        }), {});
      }
      setDirectives(prev => ({ ...prev, [providerKey]: prefs }));
    } catch {
      let prefs = {};
      if (supportedWebhooks.length > 0) {
        prefs = supportedWebhooks.reduce((acc, webhook) => ({
          ...acc,
          [webhook]: { enabled: true, instructions: "" }
        }), {});
      }
      setDirectives(prev => ({ ...prev, [providerKey]: prefs }));
    }
  };

  const handleSaveDirectives = async (providerKey: string) => {
    setSaveState(prev => ({ ...prev, [providerKey]: "saving" }));
    try {
      await apiRequest(`/api/v1/integrations/${providerKey}/preferences`, {
        method: "PUT",
        organizationId: activeOrganization?.id.toString(),
        body: JSON.stringify({ custom_instructions: directives[providerKey] || {} }),
      });
      setSaveState(prev => ({ ...prev, [providerKey]: "saved" }));
      setTimeout(() => setSaveState(prev => ({ ...prev, [providerKey]: "idle" })), 2500);
    } catch {
      setSaveState(prev => ({ ...prev, [providerKey]: "error" }));
      setTimeout(() => setSaveState(prev => ({ ...prev, [providerKey]: "idle" })), 2500);
    }
  };

  const handleToggleExpand = (providerKey: string, isConnected: boolean, supportedWebhooks: string[] = []) => {
    if (!isConnected) return;
    if (expandedCard === providerKey) {
      setExpandedCard(null);
    } else {
      setExpandedCard(providerKey);
      if (directives[providerKey] === undefined) {
        fetchPreferences(providerKey, supportedWebhooks);
      }
    }
  };

  useEffect(() => {
    if (activeOrganization) fetchIntegrations();
  }, [activeOrganization]);

  const handleConnect = async (type: string, nangoKey: string, name: string) => {
    if (!activeOrganization) return;
    setConnecting(type);
    try {
      if (!user?.id) {
        alert("Sign in again, then Connect Google so Classroom scopes bind to your user.");
        return;
      }
      const host = process.env.NEXT_PUBLIC_NANGO_HOST || "http://localhost:3003";
      const publicKey = process.env.NEXT_PUBLIC_NANGO_PUBLIC_KEY || "";
      const nango = new Nango({ publicKey, host });
      // Always use user id — org id fallback left tokens under the wrong connection_id.
      await nango.auth(nangoKey, user.id.toString());
      await fetchIntegrations();
      await apiRequest(`/api/v1/integrations/sync`, {
        method: "POST",
        organizationId: activeOrganization.id.toString(),
      });
    } catch (err) {
      console.error(err);
      alert("Failed to connect integration or user cancelled.");
    } finally {
      setConnecting(null);
    }
  };

  const handleDisconnect = async (nangoKey: string) => {
    if (!confirm(`Are you sure you want to disconnect ${nangoKey}?`)) return;
    try {
      await apiRequest(`/api/v1/integrations/${nangoKey}`, {
        method: "DELETE",
        organizationId: activeOrganization?.id.toString(),
      });
      setExpandedCard(null);
      await fetchIntegrations();
    } catch (err) {
      console.error(err);
      alert("Failed to disconnect integration.");
    }
  };

  const connectedCount = availableProviders.filter(p =>
    integrations.some(i => i.integration_type === p.ui_type)
  ).length;

  return (
    <div className="animate-fade-in space-y-8 max-w-5xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--foreground)]">
            Integrations
          </h1>
          <p className="text-[var(--muted)] mt-1 text-sm">
            Connect apps your twin can use. Directives shape background behavior.
          </p>
        </div>
        {connectedCount > 0 && (
          <div className="flex items-center gap-2 border border-[var(--citrus)]/25 bg-[var(--citrus)]/10 rounded-md px-3 py-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--citrus)]" />
            <span className="text-[10px] font-mono-meta uppercase tracking-wider text-[var(--citrus)]">
              {connectedCount} live
            </span>
          </div>
        )}
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6 mt-4">
          {[1, 2, 3].map(i => (
            <div key={i} className="glass-panel rounded-2xl h-56 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {availableProviders.map((app, idx) => {
            const connectedInstances = integrations.filter(i => i.integration_type === app.ui_type);
            const isConnected = connectedInstances.length > 0;
            const isExpanded = expandedCard === app.provider_config_key;
            const currentSaveState = saveState[app.provider_config_key] || "idle";
            const needsReauth = connectedInstances.some(i => i.needs_reauth);

            return (
              <div
                key={app.ui_type}
                style={{ animationDelay: `${idx * 60}ms` }}
                className={[
                  "glass-panel rounded-2xl overflow-hidden transition-all duration-500 animate-fade-in relative group",
                  isConnected ? "border border-white/10 hover:border-white/20" : "hover:-translate-y-1",
                  isExpanded ? "ring-1 ring-[var(--citrus)]/30" : "",
                ].join(" ")}
              >
                {/* Status Badge */}
                {isConnected && (
                  <div className="absolute top-3 right-3 z-10">
                    {needsReauth ? (
                      <span className="text-[10px] font-bold tracking-wide uppercase bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 px-2 py-0.5 rounded-full">
                        Action Required
                      </span>
                    ) : (
                      <span className="flex items-center gap-1.5 text-[10px] font-bold tracking-wide uppercase bg-green-500/15 text-green-400 border border-green-500/20 px-2 py-0.5 rounded-full">
                        <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
                        Live
                      </span>
                    )}
                  </div>
                )}

                <div className="p-6">
                  {/* Icon + Title */}
                  <div className="flex items-center gap-4 mb-4">
                    <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${app.color} flex items-center justify-center shadow-lg border border-white/10 group-hover:scale-105 transition-transform duration-300 shrink-0`}>
                      <span className="text-xl drop-shadow">{app.icon}</span>
                    </div>
                    <div className="min-w-0">
                      <h3 className="text-base font-semibold text-white leading-tight">{app.name}</h3>
                      <p className="text-xs text-gray-500 mt-0.5 truncate">{app.description}</p>
                    </div>
                  </div>

                  {/* Connected account rows */}
                  {isConnected && (
                    <div className="space-y-2 mb-4">
                      {connectedInstances.map(instance => (
                        <div key={instance.id} className="flex items-center justify-between bg-white/5 rounded-lg px-3 py-2 border border-white/5">
                          <div className="flex items-center gap-2 min-w-0">
                            <div className="w-6 h-6 rounded-full bg-[var(--citrus)] text-[var(--citrus-ink)] flex items-center justify-center shrink-0 text-[10px] font-bold">
                              {instance.name?.charAt(0)?.toUpperCase() || "?"}
                            </div>
                            <span className="text-xs text-gray-300 truncate">{instance.name}</span>
                          </div>
                          <button
                            onClick={() => handleDisconnect(app.provider_config_key)}
                            className="text-[11px] text-red-400/70 hover:text-red-400 transition-colors shrink-0 ml-2"
                          >
                            Disconnect
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Reauth warning */}
                  {needsReauth && (
                    <div className="mb-4 flex items-center justify-between bg-yellow-500/10 border border-yellow-500/20 rounded-lg p-3">
                      <span className="text-xs text-yellow-400 flex items-center gap-1.5">
                        <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                        </svg>
                        Update permissions
                      </span>
                      <button
                        onClick={() => handleConnect(app.ui_type, app.provider_config_key, app.name)}
                        disabled={connecting === app.ui_type}
                        className="text-[11px] bg-yellow-500 hover:bg-yellow-400 text-black px-2.5 py-1 rounded-md font-bold transition-colors"
                      >
                        Re-authenticate
                      </button>
                    </div>
                  )}

                  {/* Action buttons */}
                  <div className="flex items-center gap-2">
                    {isConnected ? (
                      <>
                        <button
                          onClick={() => handleToggleExpand(app.provider_config_key, isConnected, app.supported_webhooks)}
                          className={[
                            "flex-1 flex items-center justify-center gap-2 h-9 rounded-xl text-xs font-medium transition-all duration-300 border",
                            isExpanded
                              ? "bg-[var(--citrus)]/15 text-[var(--citrus)] border-[var(--citrus)]/35"
                              : "bg-white/5 text-gray-400 hover:text-white hover:bg-white/10 border-white/5 hover:border-white/15",
                          ].join(" ")}
                        >
                          <svg className={`w-3.5 h-3.5 transition-transform duration-300 ${isExpanded ? "rotate-180" : ""}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 3H5a2 2 0 00-2 2v4m6-6h10a2 2 0 012 2v4M9 3v18m0 0h10a2 2 0 002-2V9M9 21H5a2 2 0 01-2-2V9m0 0h18" />
                          </svg>
                          {isExpanded ? "Hide Directives" : "AI Directives"}
                        </button>

                        {!needsReauth && (
                          <button
                            onClick={() => handleConnect(app.ui_type, app.provider_config_key, app.name)}
                            disabled={connecting === app.ui_type}
                            className="h-9 px-3 rounded-xl text-xs text-gray-500 hover:text-gray-300 transition-colors border border-white/5 hover:border-white/15 hover:bg-white/5"
                          >
                            + Account
                          </button>
                        )}
                      </>
                    ) : (
                      <button
                        onClick={() => handleConnect(app.ui_type, app.provider_config_key, app.name)}
                        disabled={connecting === app.ui_type}
                        className="w-full glass-button flex justify-center items-center h-10 rounded-xl text-sm"
                      >
                        {connecting === app.ui_type ? (
                          <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                        ) : (
                          `Connect ${app.name}`
                        )}
                      </button>
                    )}
                  </div>
                </div>

                {/* AI Directives Expandable Panel */}
                <div className={`transition-all duration-500 ease-in-out overflow-hidden ${isExpanded ? "max-h-96 opacity-100" : "max-h-0 opacity-0"}`}>
                  <div className="mx-4 mb-4 rounded-xl border border-white/10 bg-gradient-to-b from-white/[0.04] to-transparent overflow-hidden">
                    {/* Panel Header */}
                    <div className="px-4 py-3 border-b border-white/8 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <div className="w-5 h-5 rounded-md bg-[var(--citrus)]/20 flex items-center justify-center">
                          <span className="w-1.5 h-1.5 rounded-full bg-[var(--citrus)]" />
                        </div>
                        <span className="text-xs font-semibold text-white">AI Automation Directives</span>
                      </div>
                      <span className="text-[10px] text-gray-600 uppercase tracking-wider">Background AI</span>
                    </div>

                    <div className="p-4 space-y-4">
                      {Object.entries(directives[app.provider_config_key] || {}).map(([serviceKey, config]) => (
                        <div key={serviceKey} className="bg-black/20 rounded-lg p-4 border border-white/5 space-y-3">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-semibold text-white capitalize">{serviceKey} Webhook</span>
                            </div>
                            <button
                              onClick={() => setDirectives(prev => ({
                                ...prev,
                                [app.provider_config_key]: {
                                  ...prev[app.provider_config_key],
                                  [serviceKey]: { ...config, enabled: !config.enabled }
                                }
                              }))}
                              className={`w-10 h-5 rounded-full transition-colors relative flex items-center ${config.enabled ? 'bg-[var(--citrus)]' : 'bg-gray-700'}`}
                            >
                              <div className={`w-3.5 h-3.5 bg-white rounded-full transition-transform absolute ${config.enabled ? 'translate-x-5' : 'translate-x-1'}`} />
                            </button>
                          </div>
                          
                          {config.enabled && (
                            <div className="relative">
                              <textarea
                                value={config.instructions}
                                onChange={e => setDirectives(prev => ({
                                  ...prev,
                                  [app.provider_config_key]: {
                                    ...prev[app.provider_config_key],
                                    [serviceKey]: { ...config, instructions: e.target.value }
                                  }
                                }))}
                                placeholder={`Specific rules for ${serviceKey}...`}
                                rows={3}
                                className="w-full bg-black/40 text-xs text-gray-200 placeholder-gray-600 border border-white/10 focus:border-brand-500/50 focus:ring-1 focus:ring-brand-500/30 rounded-lg px-3 py-2.5 resize-none outline-none transition-all duration-200 font-mono"
                              />
                            </div>
                          )}
                        </div>
                      ))}

                      {/* Save button */}
                      <button
                        onClick={() => handleSaveDirectives(app.provider_config_key)}
                        disabled={currentSaveState === "saving"}
                        className={[
                          "w-full h-9 rounded-lg text-xs font-semibold transition-all duration-300 flex items-center justify-center gap-2",
                          currentSaveState === "saved"
                            ? "bg-green-500/20 text-green-400 border border-green-500/30"
                            : currentSaveState === "error"
                            ? "bg-red-500/20 text-red-400 border border-red-500/30"
                            : "bg-[var(--citrus)] text-[var(--citrus-ink)] border border-[var(--citrus)]/40 hover:brightness-110",
                        ].join(" ")}
                      >
                        {currentSaveState === "saving" && (
                          <div className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                        )}
                        {currentSaveState === "saved" && (
                          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M5 13l4 4L19 7" />
                          </svg>
                        )}
                        {currentSaveState === "error" && "Failed — try again"}
                        {currentSaveState === "saved" && "Directives Saved!"}
                        {currentSaveState === "saving" && "Saving..."}
                        {currentSaveState === "idle" && (
                          <>
                            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                            </svg>
                            Save Directives
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Empty state */}
      {!loading && availableProviders.length === 0 && (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <div className="w-16 h-16 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center mb-4">
            <svg className="w-8 h-8 text-gray-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
            </svg>
          </div>
          <h3 className="text-sm font-medium text-gray-400 mb-1">No integrations configured</h3>
          <p className="text-xs text-gray-600 max-w-xs">Your admin has not set up any integration providers yet.</p>
        </div>
      )}
    </div>
  );
}
