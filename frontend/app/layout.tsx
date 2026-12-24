import type { Metadata } from "next";
import { DM_Sans } from "next/font/google";

import ErrorBanner from "@/components/ErrorBanner";
import Header from "@/components/Header";
import StepGate from "@/components/StepGate";
import StepNav from "@/components/StepNav";
import { VeilleProvider } from "@/lib/veille-context";

import "./globals.css";

const dmSans = DM_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Radar Marché — Veille concurrentielle",
  description: "Plateforme de veille concurrentielle",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fr">
      <body className={dmSans.className}>
        <VeilleProvider>
          <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
            <Header />
            <StepNav />
            <main className="page">
              <ErrorBanner />
              <StepGate>{children}</StepGate>
            </main>
          </div>
        </VeilleProvider>
      </body>
    </html>
  );
}
