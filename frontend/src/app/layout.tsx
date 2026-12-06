import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Auron | Autonomous Procurement & Bid-Leveling Command Center",
  description:
    "AI-native construction & MEP bid-leveling, vertical specialist agents, and crash-recoverable DAG copilot.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full antialiased">
      <body className="h-full overflow-hidden bg-[#0c0e12] text-zinc-100">
        {children}
      </body>
    </html>
  );
}
