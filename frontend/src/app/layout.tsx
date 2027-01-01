import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agent Execution Engine",
  description:
    "Configure agents, run bounded multi-step tasks, and inspect every trace step.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full antialiased">{children}</body>
    </html>
  );
}
