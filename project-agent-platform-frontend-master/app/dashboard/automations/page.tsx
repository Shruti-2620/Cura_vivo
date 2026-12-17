"use client";

import { useState, useEffect, useCallback } from "react";
import { useAuth } from "@/lib/AuthContext";
import { CronJob, fetchCronJobs, createCronJob, deleteCronJob } from "@/lib/cron";
import CreateAutomationModal from "@/components/CreateAutomationModal";
import cronstrue from "cronstrue";
import { Button, EmptyState, PageHeader } from "@/components/ui";
import { IconPlus } from "@/components/icons";

export default function AutomationsPage() {
  const { activeOrganization } = useAuth();
  const [jobs, setJobs] = useState<CronJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const loadJobs = useCallback(async () => {
    if (!activeOrganization) return;
    try {
      const data = await fetchCronJobs(activeOrganization.id.toString());
      setJobs(data || []);
    } catch (err) {
      console.error("Failed to load jobs", err);
    } finally {
      setLoading(false);
    }
  }, [activeOrganization]);

  useEffect(() => {
    loadJobs();
    const interval = setInterval(loadJobs, 30000);
    return () => clearInterval(interval);
  }, [loadJobs]);

  const handleCreate = async (data: {
    title: string;
    description: string;
    cron_expression: string;
    timezone: string;
  }) => {
    if (!activeOrganization) return;
    setIsSubmitting(true);
    try {
      await createCronJob(activeOrganization.id.toString(), data);
      setIsModalOpen(false);
      await loadJobs();
    } catch (err) {
      console.error(err);
      alert("Failed to create automation");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!activeOrganization) return;
    if (!confirm("Delete this automation?")) return;
    try {
      await deleteCronJob(activeOrganization.id.toString(), id);
      await loadJobs();
    } catch (err) {
      console.error(err);
      alert("Failed to delete automation");
    }
  };

  if (!activeOrganization) {
    return (
      <EmptyState
        title="Choose a workspace"
        description="Select or create a workspace in Settings to manage schedules."
        actionLabel="Open Settings"
        onAction={() => {
          window.location.href = "/dashboard/settings";
        }}
      />
    );
  }

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeader
        title="Automations"
        description="Scheduled twin jobs — cron expressions, timezone aware."
        actions={
          <Button onClick={() => setIsModalOpen(true)}>
            <IconPlus size={16} />
            New automation
          </Button>
        }
      />

      {loading ? (
        <div className="flex justify-center py-16">
          <span className="font-mono-meta text-xs text-[var(--muted)] uppercase tracking-wider">
            Loading…
          </span>
        </div>
      ) : jobs.length === 0 ? (
        <EmptyState
          title="No automations yet"
          description="Schedule background work — inbox sweeps, reports, recurring notes."
          actionLabel="Create automation"
          onAction={() => setIsModalOpen(true)}
        />
      ) : (
        <ul className="divide-y divide-white/8 rounded-xl border border-white/8 overflow-hidden bg-[var(--surface-panel)]">
          {jobs.map((job) => (
            <li
              key={job.id}
              className="flex flex-col sm:flex-row sm:items-center gap-3 px-4 py-4 hover:bg-white/[0.03]"
            >
              <div className="flex items-start gap-3 min-w-0 flex-1">
                <span
                  className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${
                    job.is_active ? "bg-[var(--citrus)]" : "bg-[var(--muted)]"
                  }`}
                />
                <div className="min-w-0">
                  <h3 className="font-medium truncate">{job.title}</h3>
                  <p className="text-sm text-[var(--muted)] line-clamp-2 mt-0.5">
                    {job.description || "—"}
                  </p>
                  <p className="text-xs font-mono-meta text-[var(--citrus)]/90 mt-2">
                    {(() => {
                      try {
                        return cronstrue.toString(job.cron_expression);
                      } catch {
                        return job.cron_expression;
                      }
                    })()}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-3 sm:flex-col sm:items-end shrink-0">
                <span className="text-xs font-mono-meta text-[var(--muted)]">
                  Next{" "}
                  {job.next_run
                    ? new Date(
                        job.next_run + (job.next_run.endsWith("Z") ? "" : "Z")
                      ).toLocaleString([], { dateStyle: "short", timeStyle: "short" })
                    : "—"}
                </span>
                <Button variant="ghost" className="!text-[var(--coral)] text-xs" onClick={() => handleDelete(job.id)}>
                  Delete
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <CreateAutomationModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSubmit={handleCreate}
        loading={isSubmitting}
      />
    </div>
  );
}
