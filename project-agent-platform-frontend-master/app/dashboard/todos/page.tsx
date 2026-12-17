"use client";

import { useEffect, useState } from "react";
import DocumentViewer from "@/components/DocumentViewer";
import { ToastBanner } from "@/components/Toast";
import { EmptyState } from "@/components/ui";
import { useTodoBoard } from "./useTodoBoard";
import { extractPlans, resolveDocuments } from "./messageUtils";
import { resolveWorkspaceDocLink } from "./types";
import TaskSidebar from "./components/TaskSidebar";
import ChatThread from "./components/ChatThread";
import ReplyComposer from "./components/ReplyComposer";
import CreateObjectiveForm from "./components/CreateObjectiveForm";
import PlanPanel from "./components/PlanPanel";

type PanelView = "plan" | "docs";

export default function TodosPage() {
  const board = useTodoBoard();
  const [docPanelOpen, setDocPanelOpen] = useState(true);
  const [panelView, setPanelView] = useState<PanelView>("docs");
  const [planIndex, setPlanIndex] = useState(0);

  const plans = extractPlans(board.selectedTodo?.output?.messages);
  const awaitingApproval = board.selectedTodo?.status === "WAITING_FOR_APPROVAL";

  useEffect(() => {
    const openDocs = () => {
      setPanelView("docs");
      setDocPanelOpen(true);
    };
    const openPlan = (e: Event) => {
      const index = (e as CustomEvent<{ index?: number }>).detail?.index;
      if (typeof index === "number") setPlanIndex(index);
      setPanelView("plan");
      setDocPanelOpen(true);
    };
    window.addEventListener("twin:open-doc-panel", openDocs);
    window.addEventListener("twin:open-plan", openPlan);
    return () => {
      window.removeEventListener("twin:open-doc-panel", openDocs);
      window.removeEventListener("twin:open-plan", openPlan);
    };
  }, []);

  // When switching chats that have docs, show the panel again
  useEffect(() => {
    const docs = resolveDocuments(board.selectedTodo?.output);
    if (docs.length > 0) setDocPanelOpen(true);
  }, [board.selectedTodo?.id]);

  // A new draft (or a chat waiting on one) always opens on its latest version
  const planKey = `${board.selectedTodo?.id}:${plans.length}:${awaitingApproval}`;
  const [seenPlanKey, setSeenPlanKey] = useState("");
  if (plans.length > 0 && planKey !== seenPlanKey) {
    setSeenPlanKey(planKey);
    setPlanIndex(plans.length - 1);
    if (awaitingApproval || resolveDocuments(board.selectedTodo?.output).length === 0) {
      setPanelView("plan");
      setDocPanelOpen(true);
    }
  }

  if (!board.activeOrganization) {
    return (
      <div className="flex h-full items-center justify-center p-8">
        <EmptyState
          title="Choose a workspace"
          description="Create or select a workspace in Settings, then come back to talk to your twin."
          actionLabel="Open Settings"
          onAction={() => {
            window.location.href = "/dashboard/settings";
          }}
        />
      </div>
    );
  }

  const resolvedDocs = resolveDocuments(board.selectedTodo?.output);
  const hasDocs = resolvedDocs.length > 0;
  const hasPlans = plans.length > 0;
  const view: PanelView = !hasDocs ? "plan" : !hasPlans ? "docs" : panelView;
  const showDocPanel = (hasDocs || hasPlans) && docPanelOpen && !board.isCreating;
  const driveLink = resolveWorkspaceDocLink(board.selectedTodo);

  return (
    <div className="flex h-full min-h-0 overflow-hidden bg-[var(--surface-base)]">
      <ToastBanner toast={board.toast} onDismiss={board.dismissToast} />

      <TaskSidebar
        todos={board.todos}
        loading={board.loading}
        fetchError={board.fetchError}
        onRetry={board.retryFetch}
        selectedId={board.selectedTodo?.id}
        onSelect={board.selectTodo}
        onNewObjective={board.startCreating}
        open={board.sidebarOpen}
        onClose={() => board.setSidebarOpen(false)}
      />

      <div className="flex-1 flex flex-col xl:flex-row min-h-0 overflow-hidden">
        <div
          className={`flex flex-col relative min-h-0 overflow-hidden bg-[var(--surface-base)] ${
            showDocPanel ? "xl:w-1/2 xl:border-r border-white/8 flex-1" : "flex-1"
          }`}
        >
          {!board.selectedTodo && !board.isCreating && (
            <div className="flex-1 flex flex-col min-h-0">
              <button
                type="button"
                className="lg:hidden m-4 w-10 h-10 rounded-lg bg-white/5 text-[var(--muted)] self-start cursor-pointer"
                aria-label="Open task list"
                onClick={() => board.setSidebarOpen(true)}
              >
                ☰
              </button>
              <EmptyState
                title="Talk to your twin"
                description="Start a chat — reminders, Docs, mail, calendar. Approve before it writes."
                actionLabel="New chat"
                onAction={board.startCreating}
              />
            </div>
          )}

          {board.isCreating && (
            <CreateObjectiveForm
              selectedFile={board.selectedFile}
              setSelectedFile={board.setSelectedFile}
              fileInputRef={board.createFileInputRef}
              onFileSelect={board.handleFileSelect}
              onSubmit={board.handleCreate}
              isSubmitting={board.isSubmittingCreate}
              onToggleSidebar={() => board.setSidebarOpen(true)}
            />
          )}

          {board.selectedTodo && !board.isCreating && (
            <div className="flex flex-col flex-1 min-h-0">
              <ChatThread
                selectedTodo={board.selectedTodo}
                elapsedSeconds={board.elapsedSeconds}
                messagesEndRef={board.messagesEndRef}
                showStickyNote={board.showStickyNote}
                onCloseSticky={() => board.setShowStickyNote(false)}
                onToggleSidebar={() => board.setSidebarOpen(true)}
                onRegenerate={() => board.handleRegenerate()}
                isRegenerating={board.isReplying}
                onFollowup={(t) => {
                  board.setReplyText(t);
                  board.handleReply(t);
                }}
                hasLocalDocs={hasDocs}
                blockedSenders={board.blockedSenders}
                onToggleBlockSender={board.toggleBlockSender}
                onOpenDocPanel={() => {
                  setPanelView("docs");
                  setDocPanelOpen(true);
                }}
              />
              <ReplyComposer
                selectedTodo={board.selectedTodo}
                replyText={board.replyText}
                setReplyText={board.setReplyText}
                selectedFile={board.selectedFile}
                setSelectedFile={board.setSelectedFile}
                fileInputRef={board.chatFileInputRef}
                onFileSelect={board.handleFileSelect}
                onReply={() => board.handleReply()}
                onApprove={board.handleApprove}
                onConnect={board.handleInlineConnect}
                onStop={board.handleStop}
                isReplying={board.isReplying}
                isApproving={board.isApproving}
                isConnecting={board.isConnecting}
                isStopping={board.isStopping}
              />
            </div>
          )}
        </div>

        {showDocPanel && (
          <div className="h-[42vh] xl:h-auto xl:w-1/2 min-h-0 overflow-hidden bg-[var(--surface-base)] border-t xl:border-t-0 border-white/8 relative">
            <button
              type="button"
              onClick={() => setDocPanelOpen(false)}
              className="absolute top-3 right-3 z-20 w-8 h-8 rounded-lg bg-black/40 border border-white/10 text-[var(--muted)] hover:text-white cursor-pointer"
              aria-label="Close side panel"
            >
              ×
            </button>
            {hasDocs && hasPlans ? (
              <div className="absolute top-3 right-28 z-20 flex rounded-md border border-white/10 bg-black/40 overflow-hidden">
                {(["plan", "docs"] as const).map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => setPanelView(v)}
                    className={`text-[10px] font-mono-meta uppercase tracking-wider px-2.5 py-1.5 cursor-pointer ${
                      view === v ? "bg-white/15 text-white" : "text-[var(--muted)] hover:text-white"
                    }`}
                  >
                    {v === "plan" ? "Plan" : "Document"}
                  </button>
                ))}
              </div>
            ) : null}
            {driveLink && view === "docs" ? (
              <a
                href={driveLink}
                target="_blank"
                rel="noopener noreferrer"
                className="absolute top-3 right-12 z-20 text-[10px] font-mono-meta uppercase tracking-wider px-2 py-1.5 rounded-md bg-[var(--citrus)]/20 border border-[var(--citrus)]/35 text-[var(--citrus)] hover:bg-[var(--citrus)]/30 cursor-pointer"
              >
                Drive
              </a>
            ) : null}
            {view === "plan" ? (
              <PlanPanel
                plans={plans}
                activeIndex={planIndex}
                onSelect={setPlanIndex}
                awaitingApproval={awaitingApproval}
              />
            ) : (
              <DocumentViewer documents={resolvedDocs} />
            )}
          </div>
        )}
      </div>
    </div>
  );
}
