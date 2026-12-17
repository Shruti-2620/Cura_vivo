import type { Metadata } from "next";
import { Figtree, Hepta_Slab } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/lib/AuthContext";

const figtree = Figtree({ variable: "--font-figtree", subsets: ["latin"] });
const hepta = Hepta_Slab({ variable: "--font-hepta", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "CURA | Health records for the whole family",
  description: "One secure health record that follows the patient, with help from Curo.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${figtree.variable} ${hepta.variable}`}>
      <body><AuthProvider>{children}</AuthProvider></body>
    </html>
  );
}
