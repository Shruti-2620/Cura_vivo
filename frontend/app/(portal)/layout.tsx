import Portal from "@/components/Shell";

export default function Layout({ children }: { children: React.ReactNode }) {
  return <Portal>{children}</Portal>;
}
