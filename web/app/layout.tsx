import type { Metadata } from "next";
import { Sidebar } from "@/components/Sidebar";
import { AuthGate } from "@/components/AuthGate";
import "./globals.css";

export const metadata: Metadata = {
  title: "Q-hub",
  description: "QA 테스트 관리 도구",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="flex min-h-screen">
        <Sidebar />
        <main className="flex-1 p-6"><AuthGate>{children}</AuthGate></main>
      </body>
    </html>
  );
}
