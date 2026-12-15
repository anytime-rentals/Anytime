import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { AuthProvider } from "@anytime/design-system";
import "./globals.css";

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

const apiBaseUrl =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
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
