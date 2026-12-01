import "./globals.css";
import type { ReactNode } from "react";
import { Atkinson_Hyperlegible, Tiro_Devanagari_Hindi, Tiro_Kannada } from "next/font/google";

const body = Atkinson_Hyperlegible({
  subsets: ["latin"],
  weight: ["400", "700"],
  style: ["normal", "italic"],
  display: "swap",
  variable: "--font-body",
});

const displayHindi = Tiro_Devanagari_Hindi({
  subsets: ["devanagari", "latin"],
  weight: "400",
  display: "swap",
  variable: "--font-display-hi",
});

const displayKannada = Tiro_Kannada({
  subsets: ["kannada", "latin"],
  weight: "400",
  display: "swap",
  variable: "--font-display-kn",
});

export const metadata = {
  title: "Sahaya — Mental health support",
  description: "Open-source multilingual Indian mental health support assistant. Not a doctor.",
};

export default async function RootLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<Record<string, string | string[]>>;
}) {
  await params;
  return (
    <html lang="en">
      <body
        className={`${body.variable} ${displayHindi.variable} ${displayKannada.variable} min-h-screen bg-grove text-leaf font-body antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
