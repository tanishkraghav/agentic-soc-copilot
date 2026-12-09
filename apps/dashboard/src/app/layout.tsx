import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agentic SOC Copilot",
  description: "ML intrusion detection, LangGraph investigation, and HITL triage console.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#0b0d13] font-sans text-slate-200 antialiased">
        {children}
      </body>
    </html>
  );
}
