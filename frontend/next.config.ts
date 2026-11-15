import type { NextConfig } from "next";
import { withSentryConfig } from "@sentry/nextjs";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "";

const csp = [
  "default-src 'self'",
  `connect-src 'self' ${apiUrl} https://*.ingest.sentry.io https://*.clerk.accounts.dev https://clerk.imgsearch.online https://www.googletagmanager.com https://www.google-analytics.com`,
  `script-src 'self' 'unsafe-inline' ${process.env.NODE_ENV === "development" ? "'unsafe-eval'" : ""} https://*.clerk.accounts.dev https://clerk.imgsearch.online https://www.googletagmanager.com https://challenges.cloudflare.com`,
  "frame-src https://*.clerk.accounts.dev https://clerk.imgsearch.online https://challenges.cloudflare.com",
  "img-src 'self' data: blob: https://*.r2.dev https://*.cloudflarestorage.com https://*.clerk.accounts.dev https://clerk.imgsearch.online https://img.clerk.com https://bucket.imgsearch.online https://www.google-analytics.com https://www.googletagmanager.com",
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self'",
  "worker-src blob:",
  "object-src 'none'",
  "base-uri 'self'",
].join("; ");

const nextConfig: NextConfig = {
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "**.r2.dev",
      },
      {
        protocol: "https",
        hostname: "**.cloudflarestorage.com",
      },
    ],
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains",
          },
          { key: "Content-Security-Policy", value: csp },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=(), display-capture=(), usb=()",
          },
        ],
      },
      // Prevent CDN/browser caching of user-specific API proxy responses
      {
        source: "/api/:path*",
        headers: [
          { key: "Cache-Control", value: "no-store" },
        ],
      },
    ];
  },
};

export default withSentryConfig(nextConfig, {
  silent: true,
  disableLogger: true,
});
