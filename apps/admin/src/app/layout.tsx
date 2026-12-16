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
  title: "ANYTIME Admin — Internal Operations Console",
  description:
    "Internal administration for membership plans, disputes, partner approvals, and audit.",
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
        <AuthProvider apiBaseUrl={apiBaseUrl} storageKey="anytime_admin_tokens">
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
