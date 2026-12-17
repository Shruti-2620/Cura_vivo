import CuroChat from "@/components/CuroChat";

export default function Curo() {
  return (
    <div className="mx-auto flex h-[calc(100dvh-130px)] max-w-[860px] flex-col pt-8">
      <h1 className="sr-only">Curo assistant</h1>
      <CuroChat />
    </div>
  );
}
