import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Footer from "@/components/Footer";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://medbro.life"),
  title: "MedBro | Secure Digital Health Identity & Emergency Records",
  description: "Official MedBro website. The definitive platform for secure medical documents storage and digital health identity. MedBro ensures your encrypted health records are instantly available to hospitals in emergencies. Join the MedBro Life network today.",
  keywords: [
    "MedBro", "medbro", "MEDBRO", "Med Bro", "med bro", 
    "medbro.life", "medbro life", "life medbro life", "medbro-life",
    "medical documents storage", "medical document storage", "medical records storage",
    "digital health identity", "emergency health identity", "health identity vault",
    "secure medical records", "encrypted health records", "emergency medical access",
    "medbro app", "medbro portal", "patient portal medbro", "hospital portal medbro"
  ],
  alternates: {
    canonical: "/",
  },
  icons: {
    icon: [
      { url: "/medbro-logo-v2.png?v=3" },
      { url: "/icon.png?v=3", sizes: "32x32", type: "image/png" },
    ],
    apple: [
      { url: "/icon.png?v=3" },
    ],
  },
  openGraph: {
    title: "MedBro | Secure Digital Health Identity",
    description: "Your medical records, encrypted and accessible anywhere.",
    url: "https://medbro.life",
    siteName: "MedBro",
    images: [
      {
        url: "/medbro-logo-v2.png?v=3",
        width: 1200,
        height: 630,
        alt: "MedBro - Secure Medical Records",
      },
    ],
    locale: "en_US",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "MedBro | Secure Digital Health Identity",
    description: "Your medical records, encrypted and accessible anywhere.",
    images: ["/medbro-logo-v2.png?v=3"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.className} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="min-h-full flex flex-col" suppressHydrationWarning>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify({
              "@context": "https://schema.org",
              "@type": "Organization",
              "name": "MedBro",
              "url": "https://medbro.life",
              "logo": "https://medbro.life/medbro-logo-v2.png?v=3",
              "description": "Secure Digital Health Identity & Emergency Records platform. MedBro ensures vital medical data is instantly available to hospitals in emergencies.",
              "contactPoint": {
                "@type": "ContactPoint",
                "email": "support@medbro.life",
                "contactType": "customer support"
              },
              "sameAs": [
                "https://www.linkedin.com/company/medbro"
              ]
            }),
          }}
        />
        <div className="flex-grow flex flex-col">
          {children}
        </div>
        <Footer />
      </body>
    </html>
  );
}
