export interface Todo {
  id: number;
  title: string;
  description: string;
  status: string;
  agent_id: number | null;
  plan_data: any;
  output?: any;
  error_message?: any;
}

export type AgentDocument = {
  title: string;
  content_type: string;
  content: string;
};

export const RUNNING_STATUSES = ["EXECUTING", "PENDING", "PLANNING", "RUNNING"] as const;

export const REPLY_STATUSES = [
  "WAITING_FOR_REPLY",
  "WAITING_FOR_APPROVAL",
  "COMPLETED",
  "FAILED",
  "CANCELLED",
] as const;

/** Owner can stop while running or while waiting on approve/reply/connect. */
export function canStopChat(status?: string): boolean {
  return [
    "EXECUTING",
    "PENDING",
    "PLANNING",
    "RUNNING",
    "WAITING_FOR_APPROVAL",
    "WAITING_FOR_REPLY",
    "WAITING_FOR_INTEGRATION",
  ].includes(status || "");
}

export function isRunningStatus(status?: string): boolean {
  return RUNNING_STATUSES.includes((status || "") as (typeof RUNNING_STATUSES)[number]);
}

export function canAttachFiles(status?: string): boolean {
  return REPLY_STATUSES.includes((status || "") as (typeof REPLY_STATUSES)[number]);
}

/** Needs owner attention — pin these at the top of the board. */
export function needsOwnerAttention(status?: string): boolean {
  return [
    "WAITING_FOR_APPROVAL",
    "WAITING_FOR_REPLY",
    "WAITING_FOR_INTEGRATION",
  ].includes(status || "");
}

export function isGmailBoardTodo(todo: Pick<Todo, "title" | "plan_data" | "description">): boolean {
  const plan = todo.plan_data && typeof todo.plan_data === "object" ? todo.plan_data : {};
  if (plan.board_kind === "gmail" || plan.gmail_message_id || plan.digital_twin) return true;
  return /^Incoming Gmail Event\b/i.test(String(todo.title || ""));
}

/** Triage/promo/bounce rejects — should not clutter the main board. */
export function isGmailNoiseTodo(todo: Pick<Todo, "title" | "status" | "description" | "plan_data">): boolean {
  const plan = todo.plan_data && typeof todo.plan_data === "object" ? todo.plan_data : {};
  if (plan.gmail_noise || plan.triage_reject) return true;
  const desc = String(todo.description || "");
  const title = String(todo.title || "");
  const sender = String(plan.sender || "");
  const subject = String(plan.subject || plan.board_title || "");
  const blob = `${sender}\n${subject}\n${title}\n${desc}`.toLowerCase();
  if (
    /mailer-daemon|delivery status notification|undeliverable|mail delivery (subsystem|failed)|cronitor/.test(
      blob
    )
  ) {
    return true;
  }
  if (
    todo.status === "COMPLETED" &&
    /^Incoming Gmail Event\b/i.test(title) &&
    (/^Rejected by mini triage/i.test(desc) ||
      /^Blocked promotional/i.test(desc) ||
      /^Ignored inbox noise/i.test(desc))
  ) {
    return true;
  }
  return false;
}

/** Sidebar label — prefer mail subject over opaque msg-id titles. */
export function displayTodoTitle(todo: Pick<Todo, "title" | "plan_data" | "description">): string {
  const plan = todo.plan_data && typeof todo.plan_data === "object" ? todo.plan_data : {};
  const board = String(plan.board_title || "").trim();
  if (board) return board;
  const subject = String(plan.subject || "").trim();
  if (subject && isGmailBoardTodo(todo)) {
    const short = subject.length > 64 ? `${subject.slice(0, 61).trim()}…` : subject;
    return `Mail · ${short}`;
  }
  const title = String(todo.title || "").trim() || "Untitled";
  if (/^Incoming Gmail Event\b/i.test(title)) {
    // Fall back: first line of description if not the twin dump
    const desc = String(todo.description || "").trim();
    if (desc && !/^DIGITAL TWIN/i.test(desc) && !/^Rejected by/i.test(desc) && !/^Blocked /i.test(desc)) {
      const line = desc.split("\n")[0].trim();
      if (line.length > 8 && line.length < 80) return line;
    }
    return "Mail";
  }
  return title;
}

/** Bare sender address of a mail-triggered task, or "" for owner-created tasks. */
export function todoSenderEmail(todo: Pick<Todo, "plan_data"> | null | undefined): string {
  const plan = todo?.plan_data && typeof todo.plan_data === "object" ? todo.plan_data : {};
  const sender = String(plan.sender || "").trim();
  const m = sender.match(/<([^>]+@[^>]+)>/) || sender.match(/([^\s<>@]+@[^\s<>]+)/);
  return m ? m[1].toLowerCase() : "";
}

export function displayTodoSubtitle(todo: Pick<Todo, "description" | "plan_data" | "status">): string {
  const plan = todo.plan_data && typeof todo.plan_data === "object" ? todo.plan_data : {};
  const sender = String(plan.sender || "").trim();
  if (sender) {
    const m = sender.match(/<([^>]+)>/) || sender.match(/([^\s@]+@[^\s]+)/);
    return m ? m[1] : sender.slice(0, 48);
  }
  const desc = String(todo.description || "").trim();
  if (!desc || /^DIGITAL TWIN/i.test(desc)) return "";
  return desc.split("\n")[0].slice(0, 72);
}

/** Local write_document panel docs and/or a Google Drive/Docs link from this run. */
export function resolveWorkspaceDocLink(todo: Pick<Todo, "plan_data" | "output"> | null | undefined): string | null {
  if (!todo) return null;
  const plan = todo.plan_data && typeof todo.plan_data === "object" ? todo.plan_data : {};
  for (const key of ["document_link", "prior_document_link", "event_link"]) {
    const u = String(plan[key] || "").trim();
    if (u.startsWith("http") && /docs\.google|drive\.google|spreadsheets|presentation/.test(u)) {
      return u.replace(/[.,);]+$/, "");
    }
  }
  const out = todo.output && typeof todo.output === "object" ? todo.output : {};
  const fromOut = String((out as any).document_link || "").trim();
  if (fromOut.startsWith("http")) return fromOut.replace(/[.,);]+$/, "");
  return null;
}


export function formatStatusLabel(status?: string): string {
  if (!status) return "PENDING";
  if (status === "COMPLETED") return "Done";
  return status.replace("WAITING_FOR_", "WAIT_");
}

export function getStatusColor(status: string): string {
  switch (status?.toUpperCase()) {
    case "CREATED":
      return "text-gray-400 bg-gray-500/10";
    case "PLANNING":
      return "text-blue-400 bg-blue-500/10 motion-safe:animate-pulse";
    case "WAITING_FOR_APPROVAL":
      return "text-purple-400 bg-purple-500/10 motion-safe:animate-pulse";
    case "WAITING_FOR_REPLY":
      return "text-pink-400 bg-pink-500/10 motion-safe:animate-pulse";
    case "WAITING_FOR_INTEGRATION":
      return "text-orange-400 bg-orange-500/10 motion-safe:animate-pulse";
    case "PENDING":
      return "text-yellow-400 bg-yellow-500/10";
    case "RUNNING":
    case "EXECUTING":
      return "text-blue-400 bg-blue-500/10";
    case "COMPLETED":
      return "text-green-400 bg-green-500/10";
    case "FAILED":
      return "text-red-400 bg-red-500/10";
    case "CANCELLED":
      return "text-gray-400 bg-gray-500/10";
    default:
      return "text-gray-400 bg-gray-500/10";
  }
}

export function formatElapsed(seconds: number | null | undefined): string | null {
  if (seconds == null) return null;
  const m = Math.floor(seconds / 60)
    .toString()
    .padStart(2, "0");
  const s = (seconds % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}
