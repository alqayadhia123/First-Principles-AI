import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "First Principles AI — Research Lab",
  description:
    "Bilingual research workspace for Arabic PDF diagnostics, structure-aware chunking, BM25 retrieval evaluation, and reproducible experiment summaries.",
  applicationName: "First Principles AI",
  robots: { index: true, follow: true },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ar" dir="rtl">
      <body>{children}</body>
    </html>
  );
}
