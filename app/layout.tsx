import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "First Principles AI — مختبر البحث",
  description:
    "منصة بحثية قابلة للتفسير لفحص جودة استخراج النص العربي من PDF وتجربة تقطيع المستندات.",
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
