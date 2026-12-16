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
  title: "ANYTIME Delivery — Partner Operations",
  description:
    "Dedicated partner interface for pickup and return rental delivery legs.",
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
        <AuthProvider
          apiBaseUrl={apiBaseUrl}
          storageKey="anytime_delivery_tokens"
        >
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
