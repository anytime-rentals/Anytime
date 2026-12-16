import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { resolveServerApiBaseUrl } from "@anytime/api-client";
import { AuthProvider } from "@anytime/design-system";
import "./globals.css";

export const dynamic = "force-dynamic";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "ANYTIME — Peer-to-Peer Rental Marketplace",
  description:
    "Rent nearby items from verified owners with independent pickup and return options.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const apiBaseUrl = resolveServerApiBaseUrl();
  return (
    <html lang="en" className={inter.variable}>
      <body className="font-sans antialiased">
        <AuthProvider apiBaseUrl={apiBaseUrl} storageKey="anytime_web_tokens">
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
