"use client";

import ThoughtBlock from "../../components/ThoughtBlock";

export default function ThinkingBubble({
  message,
  streamingText,
  steps,
  elapsedSeconds,
  active = true,
}: {
  message?: string;
  streamingText?: string;
  steps?: string[];
  elapsedSeconds?: number | null;
  /** False = finished run, show "Thought for N seconds" */
  active?: boolean;
}) {
  return (
    <div className="flex justify-start my-3" aria-live={active ? "polite" : undefined}>
      <ThoughtBlock
        active={active}
        label={message}
        content={streamingText}
        steps={steps}
        elapsedSeconds={elapsedSeconds}
        defaultOpen={false}
      />
    </div>
  );
}
