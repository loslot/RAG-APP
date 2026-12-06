import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";

import AppShell from "@/components/AppShell";
import { ChatProvider } from "@/lib/chat-store";
import { LangProvider } from "@/lib/i18n";
import { THEME_INIT_SCRIPT } from "@/lib/theme-script";
import "./globals.css";

// Brand font for the "LosRAG" name. Downloaded at build time and served by
// this app itself (no requests to Google from the browser).
const brandFont = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["700", "800"],
  variable: "--font-plus-jakarta",
  display: "swap",
});

export const metadata: Metadata = {
  title: "LosRAG — chat with your documents",
  description: "Personal RAG app for Khmer and English documents",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // charset utf-8 is set by Next.js automatically; `lang` follows the EN/KH toggle
    // suppressHydrationWarning: the theme script below may set data-theme before React loads
    <html lang="en" className={`h-full ${brandFont.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="h-full bg-bg font-sans text-ink antialiased">
        <LangProvider>
          <ChatProvider>
            <AppShell>{children}</AppShell>
          </ChatProvider>
        </LangProvider>
      </body>
    </html>
  );
}
