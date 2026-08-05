import type { Metadata } from "next";
import { Geist_Mono, Orbitron, Rajdhani } from "next/font/google";
import "./globals.css";

/**
 * Orbitron is the wide squared face used for the wordmark, buttons and node
 * titles; Rajdhani is the condensed UI face that carries body text, labels
 * and typed input. Both are scoped through --font-display / --font-body in
 * globals.css rather than being referenced by name in components.
 */
const orbitron = Orbitron({
  variable: "--font-display",
  subsets: ["latin"],
});

const rajdhani = Rajdhani({
  variable: "--font-body",
  weight: ["400", "500", "600", "700"],
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ETL Anything",
  description: "Load the cargo, tune the run, cross the line",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${orbitron.variable} ${rajdhani.variable} ${geistMono.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
