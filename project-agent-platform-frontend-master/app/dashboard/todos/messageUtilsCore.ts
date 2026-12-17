import type { AgentDocument } from "./types";

export type AgentDocumentLike = AgentDocument;

export function resolveDocuments(output: any): AgentDocument[] {
  if (!output) return [];
  const fromOutput = Array.isArray(output.documents)
    ? output.documents.filter(
        (d: any) => d && typeof d.content === "string" && d.content.length > 0
      )
    : [];
  if (fromOutput.length) return fromOutput;

  const recovered: AgentDocument[] = [];
  for (const m of output.messages || []) {
    const c = typeof m?.content === "string" ? m.content : "";
    if (!c.startsWith("[SYSTEM: DOCUMENT SAVED]")) continue;
    const jsonPart = c.split("[SYSTEM: DOCUMENT SAVED]\n")[1];
    if (!jsonPart || !jsonPart.trim().startsWith("{")) continue;
    try {
      const parsed = JSON.parse(jsonPart);
      if (parsed?.content) recovered.push(parsed);
    } catch {
      /* truncated summary-only */
    }
  }
  return recovered;
}

export function closeFromDocument(doc: AgentDocument | undefined): string {
  const raw = (doc?.content || "").replace(/\r/g, "");
  if (!raw.trim()) return "";
  const parts = raw.split(/#{1,3}\s*overall assessment/i);
  const body = (parts[1] || raw).replace(/[#*_`>]/g, "");
  const lines = body
    .split("\n")
    .map((ln) => ln.trim())
    .filter((ln) => ln && !ln.startsWith("-") && !/^#{1,3}\s/.test(ln));
  let snippet = lines.slice(0, 4).join("\n").trim();
  if (snippet.length > 500) snippet = snippet.slice(0, 500).replace(/\s+\S*$/, "").trim();
  return snippet;
}

export function isPointerAnswer(text: string): boolean {
  const blob = (text || "").trim().toLowerCase();
  if (!blob || blob === "task completed." || blob === "[system: completion success]") return true;
  if (blob.includes("open it in the panel") || blob.includes("open the document panel")) return true;
  if (blob.startsWith("saved ") && blob.length < 220) return true;
  return false;
}

/** Twin system prompt / playbook / judge inject accidentally shown as a chat bubble. */
export function isInternalPromptDump(text: string): boolean {
  const content = (text || "").trim();
  if (!content) return false;

  // Explicit system / rail injects (any length)
  if (/^\[SYSTEM:\s*(APPROVED|OBSERVE|UPDATE TARGET|MATERIALS|ATTACHMENT)/i.test(content)) {
    return true;
  }
  if (content.startsWith("[MISSION BRIEF")) return true;
  if (content.startsWith("[GOOGLE SURFACE")) return true;
  if (content.startsWith("[MATERIALS SEEDED]")) return true;
  if (content.startsWith("[ATTACHMENT READY]")) return true;
  if (content.startsWith("[UPDATE TARGET FROM SOURCE]")) return true;
  if (content.startsWith("System Rules:\n") || content.startsWith("System Rules:")) return true;

  // Full first-turn packs / playbooks
  if (content.length < 350) return false;
  if (content.startsWith("You are ") && content.includes("Objective:\n")) return true;
  if (content.startsWith("You are Personal Assistant")) return true;
  if (
    content.includes("DIGITAL TWIN") &&
    (content.includes("Connected providers") || content.includes("call_capability")) &&
    content.length > 1200
  ) {
    return true;
  }
  if (
    content.includes("Google Workspace") &&
    content.includes("call_capability") &&
    content.length > 1500
  ) {
    return true;
  }
  if (
    content.includes("Required behavior") &&
    content.includes("Objective:") &&
    content.length > 800
  ) {
    return true;
  }
  if (
    (content.includes("[MISSION BRIEF") || content.includes("[GOOGLE SURFACE")) &&
    content.length > 400
  ) {
    return true;
  }
  return false;
}

/** Live placeholder bubbles — shown via thinking UI, not as permanent chat. */
export function isEphemeralStatusBubble(text: string): boolean {
  const trimmed = (text || "").trim();
  if (!trimmed) return false;
  return (
    /^(Planning your objective|Starting|Working on it|🤔 Processing reply)/i.test(trimmed) ||
    trimmed.startsWith("🤔 Thinking") ||
    trimmed.startsWith("Thinking…") ||
    trimmed.startsWith("⚡ Executing") ||
    trimmed.startsWith("⚡ Preparing") ||
    trimmed.startsWith("Preparing:") ||
    trimmed.startsWith("Executing ") ||
    /^Executing[: ]/i.test(trimmed) ||
    trimmed === "🤔 Thinking..." ||
    trimmed === "🤔 Processing reply..."
  );
}

/**
 * Capability / tool / runtime noise that belongs under the thinking bubble,
 * not as open chat messages. Approval waits and saved docs stay in chat.
 */
export function isBackgroundActivityMessage(msg: {
  role?: string;
  content?: unknown;
  tool_calls?: unknown[];
}): boolean {
  const content = typeof msg.content === "string" ? msg.content : "";
  const trimmed = content.trim();
  const hasTools = Array.isArray(msg.tool_calls) && msg.tool_calls.length > 0;

  // Keep owner-facing waits / artifacts in the main thread
  if (trimmed.startsWith("[SYSTEM: WAITING FOR USER APPROVAL]")) return false;
  if (trimmed.startsWith("[SYSTEM: WAITING FOR INTEGRATION")) return false;
  if (trimmed.startsWith("[SYSTEM: DOCUMENT SAVED]")) return false;

  if (msg.role === "tool") return true;
  if (msg.role === "assistant" && hasTools && !trimmed) return true;

  if (!trimmed) return false;
  if (isEphemeralStatusBubble(trimmed)) return true;
  if (trimmed.startsWith("[SYSTEM: CAPABILITY SUCCESS]")) return true;
  if (trimmed.startsWith("[SYSTEM: CAPABILITY ERROR]")) return true;
  if (trimmed.startsWith("[SYSTEM: API SUCCESS]")) return true;
  if (trimmed.startsWith("[SYSTEM: PYTHON EXECUTION SUCCESS]")) return true;
  if (trimmed.startsWith("[SYSTEM: PYTHON EXECUTION ERROR]")) return true;
  if (trimmed.startsWith("[SYSTEM: DELEGATION SUCCESS]")) return true;
  if (trimmed.startsWith("[SYSTEM: COMPLETION SUCCESS]")) return true;
  if (trimmed.startsWith("[SYSTEM: DOCUMENT ERROR]")) return true;
  if (trimmed.startsWith("[SYSTEM: FIX THIS]")) return true;
  if (trimmed.startsWith("[SYSTEM: RESULT REJECTED]")) return true;
  if (trimmed.startsWith("write_document failed because")) return true;
  return false;
}

/** Short line for the collapsed thinking log. */
export function formatActivityStep(msg: {
  role?: string;
  content?: unknown;
  tool_calls?: Array<{ function?: { name?: string } }>;
}): string | null {
  const content = typeof msg.content === "string" ? msg.content : "";
  const trimmed = content.trim();
  const tools = Array.isArray(msg.tool_calls)
    ? msg.tool_calls
        .map((t) => t?.function?.name)
        .filter((n): n is string => Boolean(n) && n !== "complete")
    : [];

  if (tools.length && !trimmed) {
    return `Calling ${tools.join(", ")}`;
  }
  if (trimmed.startsWith("[SYSTEM: CAPABILITY SUCCESS]")) {
    return trimmed.split("\n")[0].replace("[SYSTEM: CAPABILITY SUCCESS]", "").trim() || "Capability done";
  }
  if (trimmed.startsWith("[SYSTEM: CAPABILITY ERROR]")) {
    return trimmed.split("\n")[0].replace("[SYSTEM: CAPABILITY ERROR]", "").trim() || "Capability failed";
  }
  if (trimmed.startsWith("[SYSTEM: API SUCCESS]")) return "API request completed";
  if (trimmed.startsWith("[SYSTEM: PYTHON EXECUTION SUCCESS]")) return "Python script completed";
  if (trimmed.startsWith("[SYSTEM: PYTHON EXECUTION ERROR]")) return "Python script failed";
  if (trimmed.startsWith("[SYSTEM: DELEGATION SUCCESS]")) return "Subagent finished";
  if (isEphemeralStatusBubble(trimmed)) {
    return trimmed.split("\n")[0].replace(/[🤔⚡]/g, "").trim() || "Working…";
  }
  if (msg.role === "tool" && trimmed) {
    const head = trimmed.split("\n")[0].trim();
    return head.length > 120 ? `${head.slice(0, 117)}…` : head;
  }
  if (tools.length) return `Calling ${tools.join(", ")}`;
  return null;
}

export function shouldHideChatMessage(msg: {
  role?: string;
  content?: unknown;
  live?: boolean;
  tool_calls?: unknown[];
}): boolean {
  if (msg.role === "system") return true;
  if (msg.live) return true;
  const content = typeof msg.content === "string" ? msg.content : "";
  const trimmed = content.trim();
  const hasTools = Array.isArray(msg.tool_calls) && msg.tool_calls.length > 0;

  if (msg.role === "assistant" && !trimmed && !hasTools) return true;
  if (msg.role === "assistant" && trimmed === "null") return true;
  if (isInternalPromptDump(content)) return true;
  if (isBackgroundActivityMessage(msg)) return true;
  // Internal user-role injects from the runtime (not human owner text)
  if (msg.role === "user") {
    if (isInternalPromptDump(content)) return true;
    if (/^\[SYSTEM:/i.test(trimmed)) return true;
    if (trimmed.startsWith("[MISSION BRIEF") || trimmed.startsWith("[GOOGLE SURFACE")) {
      return true;
    }
  }
  return false;
}

export function messageCorpusScore(messages: any[] | undefined): number {
  if (!Array.isArray(messages) || !messages.length) return 0;
  return messages.reduce((n, m) => {
    const c = typeof m?.content === "string" ? m.content.length : 0;
    const tools = Array.isArray(m?.tool_calls) ? m.tool_calls.length * 24 : 0;
    return n + c + tools;
  }, 0);
}

/** Prefer the richer transcript when a poll briefly returns a thinner copy. */
export function preferRicherMessages(
  prev: any[] | undefined,
  next: any[] | undefined
): any[] | undefined {
  const p = Array.isArray(prev) ? prev : [];
  const n = Array.isArray(next) ? next : [];
  if (!p.length) return next;
  if (!n.length) return prev;
  if (n.length < p.length) return prev;
  const ps = messageCorpusScore(p);
  const ns = messageCorpusScore(n);
  // Keep prev if next is same length but substantially thinner (truncation / race)
  if (n.length === p.length && ns < ps * 0.75) return prev;
  if (n.length <= p.length && ns < ps * 0.85) return prev;
  return next;
}
