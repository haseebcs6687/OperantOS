import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { OperatingModeProvider } from "@/components/OperatingModeContext";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
});

export const metadata: Metadata = {
  title: "OperantOS — Tactile Command Canvas",
  description:
    "Agent-Native Business Operating System for unified human operators and authorized AI agents.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-[#FAFAF9] text-[#111827] antialiased">
        <OperatingModeProvider>{children}</OperatingModeProvider>
      </body>
    </html>
  );
}
