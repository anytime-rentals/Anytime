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
  title: "ANYTIME Admin — Internal Operations Console",
  description:
    "Internal administration for membership plans, disputes, partner approvals, and audit.",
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
        <AuthProvider apiBaseUrl={apiBaseUrl} storageKey="anytime_admin_tokens">
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
