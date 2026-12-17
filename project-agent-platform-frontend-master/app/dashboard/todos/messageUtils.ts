import type { AgentDocument } from "./types";
import {
  closeFromDocument,
  formatActivityStep,
  isBackgroundActivityMessage,
  isEphemeralStatusBubble,
  isInternalPromptDump,
  isPointerAnswer,
  preferRicherMessages,
  resolveDocuments,
  shouldHideChatMessage,
} from "./messageUtilsCore";

export {
  resolveDocuments,
  closeFromDocument,
  isPointerAnswer,
  isInternalPromptDump,
  isEphemeralStatusBubble,
  isBackgroundActivityMessage,
  formatActivityStep,
  shouldHideChatMessage,
  preferRicherMessages,
};

export type ChatMessage = {
  role?: string;
  content?: unknown;
  live?: boolean;
  tool_calls?: Array<{ id?: string; function?: { name?: string } }>;
  id?: string | number;
};

export type PreparedThread = {
  filteredMsgs: ChatMessage[];
  thinkingLabel?: string;
  /** Activity lines under the thinking chip (capabilities, tools, phases). */
  thinkingSteps: string[];
  streamingText: string;
  finalClose: string | null;
  /** Show thinking UI while running, or a finished collapsed log. */
  showThinking: boolean;
};

function dedupeSteps(steps: string[]): string[] {
  const out: string[] = [];
  for (const s of steps) {
    const t = s.trim();
    if (!t) continue;
    if (out[out.length - 1] === t) continue;
    out.push(t);
  }
  return out;
}

export function prepareThreadMessages(
  messages: ChatMessage[] | undefined,
  opts: {
    running: boolean;
    liveStatus?: { phase?: string; text?: string; tools?: string[] };
    status?: string;
    finalResponse?: string;
    documents?: AgentDocument[];
  }
): PreparedThread {
  const msgs = messages || [];
  const liveStatus = opts.liveStatus;
  let liveStateMessage = "";
  let streamingText = "";
  const displayMsgs = [...msgs];
  const activitySteps: string[] = [];

  // Reconstruct prior capability / tool activity for the thinking log
  for (const msg of msgs) {
    if (isBackgroundActivityMessage(msg) || (msg as ChatMessage).live) {
      const step = formatActivityStep(msg as ChatMessage);
      if (step) activitySteps.push(step);
      continue;
    }
    // Assistant text + tool_calls: keep text in chat, fold calls into thinking
    const tools = Array.isArray(msg.tool_calls) ? msg.tool_calls : [];
    const names = tools
      .map((t) => t?.function?.name)
      .filter((n): n is string => Boolean(n) && n !== "complete");
    if (names.length) activitySteps.push(`Calling ${names.join(", ")}`);
  }

  if (opts.running && liveStatus?.phase) {
    if (liveStatus.phase === "thinking") {
      liveStateMessage = "Thinking…";
      streamingText = liveStatus.text || "";
    } else if (liveStatus.phase === "preparing_tools") {
      const names = (liveStatus.tools || []).join(", ") || "tools";
      liveStateMessage = `Preparing: ${names}…`;
      const progress = (liveStatus.text || "").trim();
      streamingText = progress
        ? progress
        : names.includes("write_document")
          ? "Composing document content into the tool call…"
          : names.includes("execute_python")
            ? "Building the Python script…"
            : "Filling tool arguments…";
      activitySteps.push(`Preparing ${names}`);
    } else if (liveStatus.phase === "tool") {
      const names = (liveStatus.tools || []).join(", ") || "tool";
      liveStateMessage = `Executing ${names}…`;
      streamingText = "Tool is running — this can take a bit.";
      activitySteps.push(`Running ${names}`);
    }
  }

  if (displayMsgs.length > 0) {
    const lastMsg = displayMsgs[displayMsgs.length - 1];
    const lastContent = typeof lastMsg.content === "string" ? lastMsg.content : "";
    const isLiveBubble =
      lastMsg.live === true ||
      (lastMsg.role === "assistant" && isEphemeralStatusBubble(lastContent));
    if (isLiveBubble) {
      if (!liveStateMessage) {
        const [head, ...rest] = lastContent.split("\n");
        liveStateMessage = head || lastContent;
        streamingText = rest.join("\n").trim();
      } else if (!streamingText && lastContent.includes("\n")) {
        streamingText = lastContent.split("\n").slice(1).join("\n").trim();
      }
      displayMsgs.pop();
    }
  }

  const filteredMsgs = displayMsgs.filter((msg, idx, arr) => {
    if (shouldHideChatMessage(msg)) return false;

    const content = typeof msg.content === "string" ? msg.content : "";
    const trimmed = content.trim();
    const hasTools = Array.isArray(msg.tool_calls) && msg.tool_calls.length > 0;

    if (
      msg.role === "assistant" &&
      !trimmed &&
      hasTools &&
      msg.tool_calls!.every((t) => t?.function?.name === "complete")
    ) {
      return false;
    }

    // Dedupe identical consecutive assistant text
    if (msg.role === "assistant" && trimmed && !hasTools && idx > 0) {
      const prev = arr[idx - 1];
      const prevContent =
        prev && typeof prev.content === "string" ? prev.content.trim() : "";
      if (
        prev?.role === "assistant" &&
        !prev?.live &&
        !(Array.isArray(prev?.tool_calls) && prev.tool_calls.length) &&
        prevContent === trimmed
      ) {
        return false;
      }
    }

    if (
      opts.running &&
      msg.role === "assistant" &&
      /^(Planning your objective|Starting|Working on it|🤔 Processing reply)/i.test(trimmed)
    ) {
      return false;
    }

    if (!opts.running && msg.role === "assistant" && isPointerAnswer(trimmed)) {
      const otherAssistant = displayMsgs.some(
        (m) =>
          m !== msg &&
          m.role === "assistant" &&
          typeof m.content === "string" &&
          m.content.trim() &&
          !isPointerAnswer(m.content.trim()) &&
          !shouldHideChatMessage(m)
      );
      if (otherAssistant) return false;
    }
    return true;
  });

  const thinkingLabel =
    liveStateMessage ||
    (opts.status === "PLANNING" ? "Planning…" : opts.running ? "Thinking…" : undefined);

  const thinkingSteps = dedupeSteps(activitySteps);

  let finalClose: string | null = null;
  if (!opts.running) {
    const stored = String(opts.finalResponse || "").trim();
    const fromDoc = closeFromDocument(opts.documents?.[0]);
    const finalResp = !isPointerAnswer(stored) && !isInternalPromptDump(stored) ? stored : fromDoc;
    if (finalResp && !isInternalPromptDump(finalResp)) {
      const alreadyShown = filteredMsgs.some((m) => {
        const c = typeof m.content === "string" ? m.content.trim() : "";
        return (
          c === finalResp ||
          (c.length > 40 && finalResp && c.includes(finalResp.slice(0, 80)))
        );
      });
      if (!alreadyShown) finalClose = finalResp;
    }
  }

  const showThinking =
    opts.running || Boolean(thinkingLabel) || thinkingSteps.length > 0;

  return {
    filteredMsgs,
    thinkingLabel,
    thinkingSteps,
    streamingText,
    finalClose,
    showThinking,
  };
}

export const PLAN_CARD_PREFIX = "[SYSTEM: WAITING FOR USER APPROVAL]";

export function isPlanCard(content: unknown): boolean {
  return typeof content === "string" && content.trim().startsWith(PLAN_CARD_PREFIX);
}

/** Every plan/draft the twin asked approval for, oldest first. */
export function extractPlans(messages: ChatMessage[] | undefined): string[] {
  return (messages || [])
    .filter((m) => isPlanCard(m.content))
    .map((m) => String(m.content).replace(PLAN_CARD_PREFIX, "").trim());
}

export function messageKey(msg: ChatMessage, index: number): string {
  if (msg.id != null) return `m-${msg.id}`;
  const tc = msg.tool_calls?.[0]?.id;
  if (tc) return `tc-${tc}`;
  const c = typeof msg.content === "string" ? msg.content : JSON.stringify(msg.content ?? "");
  return `${msg.role || "x"}-${c.slice(0, 48)}-${c.length}-${index}`;
}
