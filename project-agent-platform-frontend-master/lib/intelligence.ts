import { apiRequest } from "./api";

export interface Signal {
  id: number;
  source: string;
  signal_type: string;
  title: string;
  body: string | null;
  action_url: string | null;
  is_read: boolean;
  requires_approval: boolean;
  approval_payload: any;
  created_at: string;
}

export async function fetchSignals(organizationId: string): Promise<Signal[]> {
  return await apiRequest("/intelligence/signals", {
    method: "GET",
    organizationId,
  });
}

export interface PendingAction {
  id: number;
  type: string; // "SIGNAL" | "TODO_APPROVAL" | "EXECUTION_REPLY"
  source: string;
  title: string;
  body: string | null;
  action_url: string | null;
  created_at: string;
}

export async function fetchPendingActions(organizationId: string): Promise<PendingAction[]> {
  return await apiRequest("/intelligence/pending_actions", {
    method: "GET",
    organizationId,
  });
}

export async function markSignalRead(signalId: number, organizationId: string): Promise<void> {
  await apiRequest(`/intelligence/signals/${signalId}/read`, {
    method: "PATCH",
    organizationId,
  });
}

export async function approveSignal(signalId: number, approved: boolean, organizationId: string): Promise<{ status: string; todo_id?: number }> {
  return await apiRequest(`/intelligence/signals/${signalId}/approve`, {
    method: "POST",
    organizationId,
    body: JSON.stringify({ approved }),
    headers: {
      "Content-Type": "application/json",
    },
  });
}
