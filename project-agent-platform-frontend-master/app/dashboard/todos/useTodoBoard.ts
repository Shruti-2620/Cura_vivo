"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Nango from "@nangohq/frontend";
import { useAuth } from "@/lib/AuthContext";
import { apiRequest } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { canAttachFiles, canStopChat, isRunningStatus, todoSenderEmail, type Todo } from "./types";
import { preferRicherMessages } from "./messageUtilsCore";

function isPlaceholderOutput(output: any) {
  const msgs = output?.messages;
  if (!msgs || msgs.length === 0) return true;
  if (msgs.length > 1) return false;
  const c = typeof msgs[0]?.content === "string" ? msgs[0].content : "";
  return /^(Planning your objective|Starting|Working on it|🤔)/i.test(c.trim());
}

function mergeLiveTodo(prev: Todo | null, next: Todo): Todo {
  if (!prev || prev.id !== next.id) return next;

  const richerDocs = (a: any, b: any) => {
    const da = Array.isArray(a) ? a : [];
    const db = Array.isArray(b) ? b : [];
    const score = (docs: any[]) =>
      docs.reduce((n, d) => n + (typeof d?.content === "string" ? d.content.length : 0), 0);
    return score(da) >= score(db) ? da : db;
  };

  const mergedMessages = preferRicherMessages(
    prev.output?.messages,
    next.output?.messages
  );
  const docs = richerDocs(next.output?.documents, prev.output?.documents);

  // Never keep a Stopped "Stopping…" live_status after the server moved on.
  const prevLive = prev.output?.live_status;
  const prevStopped =
    typeof prevLive?.text === "string" &&
    /^stopping/i.test(prevLive.text.trim());
  const liveStatus =
    next.output?.live_status != null
      ? next.output.live_status
      : isRunningStatus(next.status) && prevStopped
        ? undefined
        : next.output?.live_status ?? prev.output?.live_status;

  if (!isPlaceholderOutput(prev.output)) {
    const nextOutMissing = !next.output || isPlaceholderOutput(next.output);
    if (nextOutMissing) {
      return {
        ...next,
        output: {
          ...(prev.output || {}),
          ...(next.output || {}),
          messages: mergedMessages ?? prev.output?.messages,
          live_status: liveStatus,
          documents: docs.length ? docs : (next.output?.documents ?? prev.output?.documents),
          response: next.output?.response ?? prev.output?.response,
        },
      };
    }
    return {
      ...next,
      output: {
        ...(next.output || {}),
        messages: mergedMessages ?? next.output?.messages,
        documents: docs.length ? docs : next.output?.documents,
        live_status: liveStatus ?? next.output?.live_status,
        response: next.output?.response ?? prev.output?.response,
      },
    };
  }
  if (next.output && !isPlaceholderOutput(next.output)) return next;
  if (next.output?.messages?.length) return next;
  return {
    ...next,
    output: prev.output || {
      messages: [{ role: "assistant", content: "Working on it…" }],
    },
  };
}

export function useTodoBoard() {
  const { activeOrganization, user } = useAuth();
  const { toast, showToast, dismissToast } = useToast();

  const [todos, setTodos] = useState<Todo[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const [isCreating, setIsCreating] = useState(false);
  const [isSubmittingCreate, setIsSubmittingCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  const [selectedTodo, setSelectedTodo] = useState<Todo | null>(null);
  const [replyText, setReplyText] = useState("");
  const [isReplying, setIsReplying] = useState(false);
  const [isApproving, setIsApproving] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [isStopping, setIsStopping] = useState(false);
  const [showStickyNote, setShowStickyNote] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [blockedSenders, setBlockedSenders] = useState<string[]>([]);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState<number | null>(null);
  const [completedElapsed, setCompletedElapsed] = useState<number | null>(null);
  const executionStartRef = useRef<number | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const lastRunningIdRef = useRef<number | null>(null);

  const fetchIdRef = useRef(0);
  const pollFastRef = useRef(false);
  const selectedIdRef = useRef<number | null>(null);
  const pendingOptimisticRef = useRef<Todo | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const createFileInputRef = useRef<HTMLInputElement | null>(null);
  const chatFileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) setSelectedFile(file);
    e.target.value = "";
  };

  const uploadChatDocument = async (todoId: number, file: File) => {
    if (!activeOrganization) throw new Error("No organization");
    const formData = new FormData();
    formData.append("file", file);
    formData.append("todo_id", todoId.toString());
    return apiRequest("/api/v1/knowledge/documents", {
      method: "POST",
      body: formData,
      organizationId: activeOrganization.id.toString(),
    });
  };

  const buildAttachmentMessage = (fileName: string, uploadRes: any, userText: string) => {
    const preview = (uploadRes?.text_preview || "").trim();
    const header = `[Attached Document: ${fileName}]`;
    const body = preview
      ? `${header}\n--- begin excerpt ---\n${preview}\n--- end excerpt ---\n\nSeeded as inbound materials for this task. Use the excerpt (and search_knowledge if needed).`
      : `${header}\nDocument indexed and seeded as inbound materials. Use search_knowledge if needed.`;
    return userText.trim() ? `${body}\n\n${userText.trim()}` : body;
  };

  // Live timer — persist final elapsed when leaving running states
  useEffect(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    const todoId = selectedTodo?.id;
    const running = !!todoId && isRunningStatus(selectedTodo?.status);

    if (!running) {
      if (
        executionStartRef.current &&
        lastRunningIdRef.current === todoId &&
        (selectedTodo?.status === "COMPLETED" || selectedTodo?.status === "FAILED")
      ) {
        const secs = Math.max(
          0,
          Math.min(Math.floor((Date.now() - executionStartRef.current) / 1000), 24 * 3600)
        );
        setCompletedElapsed(secs);
        setElapsedSeconds(secs);
      } else if (lastRunningIdRef.current !== todoId) {
        setCompletedElapsed(null);
        setElapsedSeconds(null);
      }
      executionStartRef.current = null;
      return;
    }

    if (lastRunningIdRef.current !== todoId) {
      setCompletedElapsed(null);
      executionStartRef.current = Date.now();
      setElapsedSeconds(0);
      lastRunningIdRef.current = todoId ?? null;
    } else if (!executionStartRef.current) {
      executionStartRef.current = Date.now();
      setElapsedSeconds(0);
    }

    const tick = () => {
      const start = executionStartRef.current;
      if (!start) return;
      const secs = Math.max(0, Math.min(Math.floor((Date.now() - start) / 1000), 24 * 3600));
      setElapsedSeconds(secs);
    };
    tick();
    timerRef.current = setInterval(tick, 1000);

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [selectedTodo?.status, selectedTodo?.id]);

  const selectTodo = useCallback((todo: Todo | null) => {
    if (todo) {
      selectedIdRef.current = todo.id;
      setSelectedTodo((prev) => (prev?.id === todo.id ? mergeLiveTodo(prev, todo) : todo));
      setIsCreating(false);
      setShowStickyNote(true);
      setSelectedFile(null);
      setReplyText("");
      setSidebarOpen(false);
    } else {
      selectedIdRef.current = null;
      setSelectedTodo(null);
    }
  }, []);

  const fetchTodos = useCallback(async () => {
    if (!activeOrganization) return;
    const currentFetchId = ++fetchIdRef.current;
    try {
      const todosData = await apiRequest("/api/v1/todos/", {
        organizationId: activeOrganization.id.toString(),
      });

      if (currentFetchId !== fetchIdRef.current) return;
      setFetchError(null);

      const sorted = Array.isArray(todosData)
        ? [...todosData].sort((a, b) => (b.id || 0) - (a.id || 0))
        : [];

      setTodos(() => {
        const pending = pendingOptimisticRef.current;
        if (pending && pending.id < 0 && !sorted.some((t) => t.id === pending.id)) {
          return [pending, ...sorted];
        }
        return sorted;
      });

      const selId = selectedIdRef.current;
      if (selId != null) {
        const match = sorted.find((t) => t.id === selId);
        if (match) {
          setSelectedTodo((prev) => mergeLiveTodo(prev, match));
        }
      }
    } catch (err) {
      console.error(err);
      setFetchError(err instanceof Error ? err.message : "Failed to load tasks");
    } finally {
      setLoading(false);
    }
  }, [activeOrganization]);

  useEffect(() => {
    pollFastRef.current =
      todos.some((t) => isRunningStatus(t.status)) || isRunningStatus(selectedTodo?.status);
  }, [todos, selectedTodo?.status]);

  useEffect(() => {
    let isMounted = true;
    let timeoutId: ReturnType<typeof setTimeout>;

    const poll = async () => {
      if (!isMounted) return;
      await fetchTodos();
      if (isMounted) {
        timeoutId = setTimeout(poll, pollFastRef.current ? 400 : 2000);
      }
    };

    poll();

    return () => {
      isMounted = false;
      clearTimeout(timeoutId);
    };
  }, [fetchTodos]);

  useEffect(() => {
    const selId = selectedIdRef.current ?? selectedTodo?.id;
    if (selId == null) return;
    const backendTodo = todos.find((t) => t.id === selId);
    if (!backendTodo) return;
    setSelectedTodo((prev) => mergeLiveTodo(prev, backendTodo));
  }, [todos]);

  useEffect(() => {
    const el = messagesEndRef.current?.parentElement;
    if (!el || !messagesEndRef.current) return;
    const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (distFromBottom < 140) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [selectedTodo?.output]);

  useEffect(() => {
    if (todos.length > 0 && !selectedTodo) {
      const searchParams = new URLSearchParams(window.location.search);
      const idParam = searchParams.get("id");
      if (idParam) {
        const todoId = parseInt(idParam, 10);
        const match = todos.find((t) => t.id === todoId);
        if (match) {
          selectTodo(match);
          window.history.replaceState({}, document.title, window.location.pathname);
        }
      }
    }
  }, [todos, selectedTodo, selectTodo]);

  const startCreating = () => {
    selectedIdRef.current = null;
    setSelectedTodo(null);
    setIsCreating(true);
    setSelectedFile(null);
    setSidebarOpen(false);
  };

  const handleCreate = async (messageText: string) => {
    if (!activeOrganization) {
      showToast("Session expired. Please log in again.");
      return;
    }
    const raw = messageText.trim();
    const createFile = selectedFile;
    if (!raw && !createFile) return;

    const createDescription = raw || (createFile ? `See attached: ${createFile.name}` : "");
    const firstLine = createDescription.split("\n")[0]?.trim() || "New chat";
    const createTitle = firstLine.length > 72 ? `${firstLine.slice(0, 69).trim()}…` : firstLine;

    setIsSubmittingCreate(true);
    setIsCreating(false);
    setTitle("");
    setDescription("");
    setSelectedFile(null);

    const tempId = -Date.now();
    const optimistic: Todo = {
      id: tempId,
      title: createTitle,
      description: createDescription,
      status: "EXECUTING",
      agent_id: null,
      plan_data: null,
      output: {
        messages: [
          {
            role: "assistant",
            content: createFile ? `Working on it… (attaching ${createFile.name})` : "Working on it…",
          },
        ],
      },
    };
    pendingOptimisticRef.current = optimistic;
    selectedIdRef.current = tempId;
    setTodos((prev) => [optimistic, ...prev.filter((t) => t.id !== tempId)]);
    setSelectedTodo(optimistic);

    try {
      const res = await apiRequest("/api/v1/todos/", {
        method: "POST",
        body: JSON.stringify({
          title: createTitle,
          description: createDescription,
          agent_id: null,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        }),
        organizationId: activeOrganization.id.toString(),
      });

      const realId = res?.todo?.id ?? res?.todo_id;
      if (!realId) throw new Error("Create succeeded but no todo id returned");

      const created: Todo = {
        ...(res.todo || {}),
        id: realId,
        title: res.todo?.title ?? createTitle,
        description: res.todo?.description ?? createDescription,
        status: res.todo?.status === "PLANNING" ? "EXECUTING" : res.todo?.status ?? "EXECUTING",
        agent_id: res.todo?.agent_id ?? null,
        plan_data: res.todo?.plan_data ?? null,
        output: res.todo?.output || {
          messages: [{ role: "assistant", content: "Working on it…" }],
        },
      };

      pendingOptimisticRef.current = null;
      selectedIdRef.current = created.id;
      setTodos((prev) => [created, ...prev.filter((t) => t.id !== tempId && t.id !== created.id)]);
      setSelectedTodo(created);

      if (createFile) {
        try {
          const uploadRes = await uploadChatDocument(realId, createFile);
          const attachMsg = buildAttachmentMessage(createFile.name, uploadRes, "");
          await apiRequest(`/api/v1/todos/${realId}/reply`, {
            method: "POST",
            body: JSON.stringify({ message: attachMsg }),
            organizationId: activeOrganization.id.toString(),
          });
        } catch (uploadErr: any) {
          console.error(uploadErr);
          showToast(uploadErr?.message || "Task created, but file upload failed.");
        }
      }

      void fetchTodos();
    } catch (err) {
      console.error(err);
      pendingOptimisticRef.current = null;
      selectedIdRef.current = null;
      setTodos((prev) => prev.filter((t) => t.id !== tempId));
      setSelectedTodo(null);
      setIsCreating(true);
      setTitle(createTitle);
      setDescription(createDescription);
      if (createFile) setSelectedFile(createFile);
      showToast("Failed to create objective");
    } finally {
      setIsSubmittingCreate(false);
    }
  };

  const handleReply = async (autoMessage?: string) => {
    if (!selectedTodo || !activeOrganization) return;
    if (isReplying || isRunningStatus(selectedTodo.status)) return;
    if (selectedTodo.id < 0) return;

    const baseMessage = autoMessage || replyText;
    if (!baseMessage.trim() && !selectedFile) return;

    setIsReplying(true);
    let finalMessage = baseMessage;
    const fileBeingUploaded = selectedFile;

    if (fileBeingUploaded) {
      const uploadingTodo = { ...selectedTodo };
      if (!uploadingTodo.output) uploadingTodo.output = { messages: [] };
      if (!uploadingTodo.output.messages) uploadingTodo.output.messages = [];
      uploadingTodo.output.messages.push({
        role: "user",
        content: `[System Update] Uploading document: ${fileBeingUploaded.name}...`,
      });
      setSelectedTodo(uploadingTodo);

      try {
        const uploadRes = await uploadChatDocument(selectedTodo.id, fileBeingUploaded);
        if (uploadRes?.document_status === "FAILED") {
          throw new Error("Document processing failed");
        }
        finalMessage = buildAttachmentMessage(fileBeingUploaded.name, uploadRes, baseMessage);
      } catch (err: any) {
        console.error(err);
        showToast(err?.message || "Failed to upload document.");
        setSelectedFile(null);
        setIsReplying(false);
        await fetchTodos();
        return;
      }
      setSelectedFile(null);
    }

    const updatedTodo = { ...selectedTodo };
    if (!updatedTodo.output) updatedTodo.output = { messages: [] };
    if (!updatedTodo.output.messages) updatedTodo.output.messages = [];

    updatedTodo.output.messages = updatedTodo.output.messages.filter(
      (m: any) =>
        !m.content?.startsWith("[System Update] Uploading document:") && !m?.live
    );

    updatedTodo.output.messages.push({ role: "user", content: finalMessage });
    updatedTodo.output.messages.push({ role: "assistant", content: "🤔 Processing reply..." });
    updatedTodo.status = "EXECUTING";
    if (updatedTodo.output) {
      const { cancel_requested: _c, live_status: _ls, ...rest } = updatedTodo.output as any;
      updatedTodo.output = { ...rest, messages: updatedTodo.output.messages };
    }
    setSelectedTodo(updatedTodo);
    setTodos((prev) => prev.map((t) => (t.id === updatedTodo.id ? updatedTodo : t)));
    setReplyText("");

    try {
      await apiRequest(`/api/v1/todos/${selectedTodo.id}/reply`, {
        method: "POST",
        body: JSON.stringify({ message: finalMessage }),
        organizationId: activeOrganization.id.toString(),
      });
    } catch (err: any) {
      console.error("Reply error:", err);
      showToast(err?.message || "Failed to send message");
    } finally {
      await fetchTodos();
      setIsReplying(false);
    }
  };

  const handleApprove = async () => {
    if (!selectedTodo || !activeOrganization) return;
    if (selectedTodo.id < 0) return;

    if (selectedFile) {
      await handleReply(
        replyText.trim()
          ? `Approved with notes:\n${replyText.trim()}`
          : "Approved. Proceed with the attached document."
      );
      return;
    }

    const answers: Record<string, string> = {};
    if (replyText.trim()) answers["owner_notes"] = replyText.trim();

    setIsApproving(true);
    const updatedTodo = { ...selectedTodo, status: "EXECUTING" };
    if (!updatedTodo.output) updatedTodo.output = { messages: [] };
    if (!updatedTodo.output.messages) updatedTodo.output.messages = [];
    updatedTodo.output.messages.push({
      role: "user",
      content: replyText.trim() || "Approved. Proceed.",
    });
    setSelectedTodo(updatedTodo);
    setTodos((prev) => prev.map((t) => (t.id === updatedTodo.id ? updatedTodo : t)));
    setReplyText("");

    try {
      await apiRequest(`/api/v1/todos/${selectedTodo.id}/approve`, {
        method: "POST",
        body: JSON.stringify({ answers }),
        organizationId: activeOrganization.id.toString(),
      });
    } catch (err: any) {
      console.error("Approve error:", err);
      showToast(err?.message || "Failed to approve");
    } finally {
      await fetchTodos();
      setIsApproving(false);
    }
  };

  const handleStop = async () => {
    if (!selectedTodo || !activeOrganization) return;
    if (selectedTodo.id < 0) return;
    if (!canStopChat(selectedTodo.status) || isStopping) return;

    setIsStopping(true);
    const optimistic: Todo = {
      ...selectedTodo,
      status: isRunningStatus(selectedTodo.status) ? selectedTodo.status : "CANCELLED",
      output: {
        ...(selectedTodo.output || {}),
        live_status: { phase: "thinking", text: "Stopping…", tools: [] },
        messages: [
          ...((selectedTodo.output?.messages || []).filter((m: any) => !m?.live) || []),
          { role: "assistant", content: "Stopping…", live: true },
        ],
      },
    };
    setSelectedTodo(optimistic);
    setTodos((prev) => prev.map((t) => (t.id === optimistic.id ? optimistic : t)));

    try {
      await apiRequest(`/api/v1/todos/${selectedTodo.id}/stop`, {
        method: "POST",
        organizationId: activeOrganization.id.toString(),
      });
    } catch (err: any) {
      console.error("Stop error:", err);
      showToast(err?.message || "Failed to stop");
    } finally {
      await fetchTodos();
      setIsStopping(false);
    }
  };

  const handleInlineConnect = async (provider: string) => {
    if (!activeOrganization) return;
    setIsConnecting(true);
    try {
      if (!user?.id) {
        showToast("Sign in again, then Connect Google so scopes bind to your user.");
        return;
      }
      const host = process.env.NEXT_PUBLIC_NANGO_HOST || "http://localhost:3003";
      const publicKey = process.env.NEXT_PUBLIC_NANGO_PUBLIC_KEY || "";
      const nango = new Nango({ publicKey, host });
      // Always use user id — org id fallback left tokens under the wrong connection_id.
      await nango.auth(provider, user.id.toString());
      await handleReply(`Successfully connected ${provider}!`);
    } catch (err) {
      console.error(err);
      showToast("Failed to connect integration or user cancelled.");
    } finally {
      setIsConnecting(false);
    }
  };

  const handleRegenerate = async () => {
    if (!selectedTodo || !activeOrganization) return;
    if (isReplying || isRunningStatus(selectedTodo.status)) return;
    if (selectedTodo.id < 0) return;
    if (!["COMPLETED", "FAILED", "CANCELLED", "WAITING_FOR_REPLY", "WAITING_FOR_INTEGRATION"].includes(selectedTodo.status)) {
      return;
    }
    setIsReplying(true);
    try {
      await apiRequest(`/api/v1/todos/${selectedTodo.id}/regenerate`, {
        method: "POST",
        body: JSON.stringify({ directive: "" }),
        organizationId: activeOrganization.id.toString(),
      });
      setSelectedTodo({ ...selectedTodo, status: "EXECUTING" });
      await fetchTodos();
    } catch (err: any) {
      console.error(err);
      showToast(err?.message || "Failed to regenerate");
    } finally {
      setIsReplying(false);
    }
  };

  useEffect(() => {
    if (!activeOrganization) return;
    apiRequest("/api/v1/gmail/blocked-senders", {
      organizationId: activeOrganization.id.toString(),
    })
      .then((res: { emails?: string[] }) => setBlockedSenders(Array.isArray(res?.emails) ? res.emails : []))
      .catch((err) => console.error("Blocked senders load error:", err));
  }, [activeOrganization]);

  const toggleBlockSender = async (email: string) => {
    if (!activeOrganization || !email) return;
    const blocked = blockedSenders.includes(email);
    try {
      if (blocked) {
        await apiRequest(`/api/v1/gmail/blocked-senders/${encodeURIComponent(email)}`, {
          method: "DELETE",
          organizationId: activeOrganization.id.toString(),
        });
        setBlockedSenders((prev) => prev.filter((e) => e !== email));
        showToast(`Unblocked ${email}`);
      } else {
        await apiRequest("/api/v1/gmail/blocked-senders", {
          method: "POST",
          body: JSON.stringify({ email }),
          organizationId: activeOrganization.id.toString(),
        });
        setBlockedSenders((prev) => [...prev, email]);
        const live = todos.filter((t) => todoSenderEmail(t) === email && canStopChat(t.status));
        await Promise.allSettled(
          live.map((t) =>
            apiRequest(`/api/v1/todos/${t.id}/stop`, {
              method: "POST",
              organizationId: activeOrganization.id.toString(),
            }),
          ),
        );
        if (todoSenderEmail(selectedTodo) === email) selectTodo(null);
        showToast(`Mail from ${email} will be ignored and hidden`);
      }
      await fetchTodos();
    } catch (err) {
      console.error("Block sender error:", err);
      showToast(err instanceof Error ? err.message : "Failed to update blocked senders");
    }
  };

  const displayElapsed =
    isRunningStatus(selectedTodo?.status)
      ? elapsedSeconds
      : completedElapsed ?? (selectedTodo?.status === "COMPLETED" || selectedTodo?.status === "FAILED"
          ? elapsedSeconds
          : null);

  return {
    activeOrganization,
    todos,
    loading,
    fetchError,
    retryFetch: fetchTodos,
    isCreating,
    isSubmittingCreate,
    title,
    setTitle,
    description,
    setDescription,
    selectedTodo,
    selectTodo,
    startCreating,
    replyText,
    setReplyText,
    isReplying,
    isApproving,
    isConnecting,
    isStopping,
    showStickyNote,
    setShowStickyNote,
    sidebarOpen,
    setSidebarOpen,
    messagesEndRef,
    elapsedSeconds: displayElapsed,
    selectedFile,
    setSelectedFile,
    createFileInputRef,
    chatFileInputRef,
    handleFileSelect,
    handleCreate,
    handleReply,
    handleRegenerate,
    handleApprove,
    handleStop,
    handleInlineConnect,
    blockedSenders,
    toggleBlockSender,
    canAttachFiles,
    toast,
    dismissToast,
  };
}
