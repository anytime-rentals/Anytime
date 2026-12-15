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
  title: "ANYTIME Delivery — Partner Operations",
  description:
    "Dedicated partner interface for pickup and return rental delivery legs.",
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
