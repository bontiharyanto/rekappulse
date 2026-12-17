import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Instrument_Sans, Source_Serif_4 } from "next/font/google";

import { AuthProvider } from "@/lib/auth";

import "./globals.css";

const sans = Instrument_Sans({ subsets: ["latin"], variable: "--font-sans" });
const serif = Source_Serif_4({ subsets: ["latin"], variable: "--font-serif" });

export const metadata: Metadata = {
  title: "RekapPulse",
  description: "Laporan personel bulanan, rekonsiliasi absensi, dan persetujuan bertahap.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id">
      <body className={`${sans.variable} ${serif.variable} font-sans antialiased`}>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
