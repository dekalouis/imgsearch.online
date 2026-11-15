import type { Metadata } from "next";
import { Geist } from "next/font/google";
import { ThemeProvider } from "next-themes";
import { ClerkProvider } from "@clerk/nextjs";
import { Analytics } from "@vercel/analytics/next";
import { SpeedInsights } from "@vercel/speed-insights/next";
import { Toaster } from "@/components/ui/sonner";
import Script from "next/script";
import "./globals.css";

const geist = Geist({
  variable: "--font-geist",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  metadataBase: new URL("https://imgsearch.online"),
  title: {
    default: "imgsearch — Search Google Drive photos by describing them",
    template: "%s — imgsearch",
  },
  description:
    "Can't find that one photo in Google Drive? Paste a folder link and search in plain language. No tags, no scrolling — AI finds it for you.",
  keywords: [
    "search google drive photos by description",
    "google drive image search by content",
    "find photo in google drive",
    "ai image search google drive",
    "natural language photo search",
    "visual search google drive",
  ],
  openGraph: {
    type: "website",
    siteName: "imgsearch",
    title: "Find any photo in Google Drive — just describe it",
    description:
      "Paste a folder link, AI indexes your images, search in plain language. No tags, no filename needed.",
    url: "https://imgsearch.online",
  },
  twitter: {
    card: "summary_large_image",
    title: "Find any photo in Google Drive — just describe it",
    description:
      "Paste a folder link, AI indexes your images, search in plain language. No tags, no filename needed.",
  },
  alternates: {
    canonical: "https://imgsearch.online",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const isStaging = process.env.APP_ENV === "staging";

  return (
    <ClerkProvider>
      <html lang="en" suppressHydrationWarning className={geist.variable}>
        <body className="min-h-screen bg-background font-sans antialiased">
          <Script
            src="https://www.googletagmanager.com/gtag/js?id=G-MBELBFBNLC"
            strategy="afterInteractive"
          />
          <Script id="google-analytics" strategy="afterInteractive">
            {`
              window.dataLayer = window.dataLayer || [];
              function gtag(){dataLayer.push(arguments);}
              gtag('js', new Date());
              gtag('config', 'G-MBELBFBNLC');
            `}
          </Script>
          <ThemeProvider
            attribute="class"
            defaultTheme="system"
            enableSystem
            disableTransitionOnChange
          >
            {isStaging && (
              <div className="flex items-center justify-center gap-2 bg-amber-400/20 py-1 text-xs font-medium text-amber-600 dark:text-amber-400">
                <span>⚠</span>
                <span>Staging environment — not for production use</span>
              </div>
            )}
            {children}
            <Toaster />
            <Analytics />
            <SpeedInsights />
          </ThemeProvider>
        </body>
      </html>
    </ClerkProvider>
  );
}
