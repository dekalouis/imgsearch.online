"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Navbar } from "@/components/layout/navbar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SearchDemo } from "@/components/landing/search-demo";
import {
  ArrowRight,
  FolderSearch,
  Scan,
  Search,
  Check,
  Zap,
  Lock,
  Image,
  Sparkles,
} from "lucide-react";

const STEPS = [
  {
    icon: FolderSearch,
    title: "Paste your Drive folder",
    description:
      "Share any public Google Drive folder link. Your originals stay in Drive — we never move or copy them.",
  },
  {
    icon: Scan,
    title: "AI indexes every image",
    description:
      "Our CLIP model reads colors, subjects, and scenes in every photo. No tags, no manual work needed.",
  },
  {
    icon: Search,
    title: "Describe what you remember",
    description:
      '"Sunset over mountains" or "team photo outdoors" — type anything and we surface the best matches instantly.',
  },
];

const EXAMPLE_QUERIES = [
  "sunset over mountains",
  "team photo at the office",
  "white sandy beach",
  "product flat lay on marble",
  "kids playing in the park",
  "cozy coffee shop vibes",
  "golden hour portrait",
  "city skyline at night",
];

const TIERS = [
  {
    name: "Free",
    price: "Free",
    priceNote: "No account required",
    description: "Try it right now without signing up.",
    features: [
      "Up to 100 photos per folder",
      "3 folders per day",
      "Sign in to save folders permanently",
      "Public Drive folders only",
    ],
    cta: "Start for free",
    ctaHref: "/dashboard",
    highlight: false,
  },
  {
    name: "Pro",
    price: "$7.99",
    priceNote: "/ month",
    description: "For photographers and creatives with bigger libraries.",
    features: [
      "Up to 1,000 photos per folder",
      "Up to 10 folders per day",
      "Folders saved permanently",
      "Public Drive folders only",
      "Priority indexing",
    ],
    cta: "Upgrade to Pro",
    ctaHref: "/pricing",
    highlight: true,
  },
  {
    name: "Max",
    price: "≈ $20",
    priceNote: "/ month · Coming soon",
    description: "Unlimited power for professional workflows.",
    features: [
      "Unlimited photos per folder",
      "Unlimited folders",
      "Private Drive folder support",
      "Folders saved permanently",
      "Priority indexing",
    ],
    cta: "See details",
    ctaHref: "/pricing",
    comingSoon: true,
    highlight: false,
  },
];


export function HomeClient() {
  const router = useRouter();
  const [url, setUrl] = useState("");

  const handleStart = () => {
    if (url.trim()) {
      router.push(`/dashboard?url=${encodeURIComponent(url.trim())}`);
    } else {
      router.push("/dashboard");
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <Navbar />

      {/* ── Hero ──────────────────────────────────────────────── */}
      <section className="relative overflow-hidden border-b border-border/40">
        {/* Subtle radial gradient background */}
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 -z-10"
          style={{
            background:
              "radial-gradient(ellipse 80% 60% at 50% -10%, oklch(0.75 0.14 65 / 0.08) 0%, transparent 70%)",
          }}
        />

        <div className="mx-auto flex w-full max-w-6xl flex-col items-center gap-12 px-4 py-20 lg:flex-row lg:items-center lg:gap-20 lg:py-28">
          {/* Left: Copy */}
          <div className="flex flex-col items-center text-center lg:items-start lg:text-left lg:max-w-[480px]">
            <span className="mb-6 inline-flex items-center gap-1.5 rounded-full border border-warm/25 bg-warm/8 px-3 py-1 text-xs font-medium text-warm">
              <Sparkles className="h-3 w-3" />
              AI-powered visual search for Google Drive
            </span>

            <h1 className="mb-5 text-4xl font-bold tracking-tight sm:text-5xl lg:text-[3.25rem] lg:leading-[1.1]">
              Find any photo
              <br />
              <span className="text-muted-foreground font-normal">
                just by describing it
              </span>
            </h1>

            <p className="mb-8 text-base leading-relaxed text-muted-foreground sm:text-lg">
              Buried in thousands of Drive photos? Paste a folder link and
              search by describing what you&apos;re looking for — no tags, no
              scrolling.
            </p>

            {/* URL input + CTA */}
            <div className="flex w-full flex-col gap-3 sm:flex-row">
              <Input
                placeholder="Paste a Google Drive folder link..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleStart()}
                className="h-11 flex-1 text-sm"
              />
              <Button
                onClick={handleStart}
                size="lg"
                className="h-11 gap-1.5 shrink-0 font-medium"
              >
                Try it free
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>

            <p className="mt-3 text-xs text-muted-foreground">
              No account needed. Free for up to 100 photos.
            </p>

            {/* Example query chips */}
            <div className="mt-6 hidden flex-wrap gap-2 lg:flex">
              {EXAMPLE_QUERIES.slice(0, 5).map((q) => (
                <span
                  key={q}
                  className="rounded-full border border-border/60 bg-muted/50 px-3 py-1 text-xs text-muted-foreground"
                >
                  &ldquo;{q}&rdquo;
                </span>
              ))}
            </div>
          </div>

          {/* Right: Live Demo */}
          <div className="w-full lg:flex-1 flex justify-center lg:justify-end">
            <SearchDemo />
          </div>
        </div>
      </section>

      {/* ── Trust bar ─────────────────────────────────────────── */}
      <section className="border-b border-border/40 bg-muted/20">
        <div className="mx-auto flex max-w-4xl flex-col items-center gap-6 px-4 py-8 sm:flex-row sm:justify-around sm:gap-0">
          {[
            { icon: Image, label: "No manual tagging required" },
            { icon: Zap, label: "Search results in under 2 seconds" },
            { icon: Lock, label: "Your originals stay in Drive" },
          ].map(({ icon: Icon, label }) => (
            <div key={label} className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-warm/10">
                <Icon className="h-4 w-4 text-warm" />
              </div>
              <span className="text-sm font-medium text-foreground/80">{label}</span>
            </div>
          ))}
        </div>
      </section>

      {/* ── How it works ──────────────────────────────────────── */}
      <section className="border-b border-border/40">
        <div className="mx-auto max-w-4xl px-4 py-20">
          <div className="mb-12 text-center">
            <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-warm">
              How it works
            </p>
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
              From Drive link to search results in minutes
            </h2>
          </div>

          <div className="flex flex-col gap-0">
            {STEPS.map((step, i) => (
              <div key={i} className="flex gap-6 pb-10 last:pb-0">
                {/* Left: number column with connecting line */}
                <div className="flex flex-col items-center">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-warm/30 bg-warm/8">
                    <step.icon className="h-4.5 w-4.5 text-warm" />
                  </div>
                  {i < STEPS.length - 1 && (
                    <div className="mt-2 w-px flex-1 bg-border/50" />
                  )}
                </div>
                {/* Right: text */}
                <div className="flex flex-col gap-1.5 pt-1.5 pb-2">
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] font-bold tabular-nums text-warm/70">
                      0{i + 1}
                    </span>
                    <h3 className="text-sm font-semibold">{step.title}</h3>
                  </div>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {step.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Pricing ───────────────────────────────────────────── */}
      <section className="border-b border-border/40">
        <div className="mx-auto max-w-5xl px-4 py-20">
          <div className="mb-14 text-center">
            <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-warm">
              Pricing
            </p>
            <h2 className="mb-3 text-2xl font-bold tracking-tight sm:text-3xl">
              Start free, upgrade when you need more
            </h2>
            <p className="text-sm text-muted-foreground max-w-md mx-auto">
              No credit card needed to get started. Upgrade anytime for bigger libraries.
            </p>
          </div>

          <div className="grid gap-5 sm:grid-cols-3">
            {TIERS.map((tier) => (
              <div
                key={tier.name}
                className={`relative flex flex-col rounded-xl border p-6 transition-shadow ${
                  tier.highlight
                    ? "border-warm/50 bg-warm/5 shadow-md shadow-warm/5"
                    : "border-border bg-background"
                } ${tier.comingSoon ? "opacity-70" : ""}`}
              >
                {tier.highlight && (
                  <span className="absolute -top-3 left-5 rounded-full bg-warm px-3 py-0.5 text-[10px] font-bold uppercase tracking-wider text-warm-foreground shadow-sm">
                    Most popular
                  </span>
                )}
                {tier.comingSoon && (
                  <span className="absolute -top-3 left-5 rounded-full border border-border bg-background px-3 py-0.5 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                    Coming soon
                  </span>
                )}

                <div className="mb-5">
                  <h3 className="mb-1 text-base font-bold">{tier.name}</h3>
                  <p className="mb-3 text-xs text-muted-foreground">
                    {tier.description}
                  </p>
                  <div className="flex items-baseline gap-1">
                    <span className="text-3xl font-bold tracking-tight">
                      {tier.price}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {tier.priceNote}
                    </span>
                  </div>
                </div>

                <ul className="mb-6 flex flex-col gap-2.5">
                  {tier.features.map((feature) => (
                    <li
                      key={feature}
                      className="flex items-start gap-2 text-sm text-muted-foreground"
                    >
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warm" />
                      {feature}
                    </li>
                  ))}
                </ul>

                <div className="mt-auto">
                  {tier.comingSoon ? (
                    <Link href={tier.ctaHref}>
                      <Button
                        variant="outline"
                        className="w-full"
                        size="sm"
                      >
                        {tier.cta}
                      </Button>
                    </Link>
                  ) : tier.highlight ? (
                    <Link href={tier.ctaHref}>
                      <Button className="w-full" size="sm">
                        {tier.cta}
                      </Button>
                    </Link>
                  ) : (
                    <Link href={tier.ctaHref}>
                      <Button variant="outline" className="w-full" size="sm">
                        {tier.cta}
                      </Button>
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>

          <p className="mt-8 text-center text-xs text-muted-foreground">
            <Link
              href="/pricing"
              className="underline decoration-dotted underline-offset-2 transition-colors hover:text-foreground"
            >
              Compare all plan features in detail &rarr;
            </Link>
          </p>
        </div>
      </section>

      {/* ── Bottom CTA ────────────────────────────────────────── */}
      <section className="relative overflow-hidden border-b border-border/40 bg-foreground text-background">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              "radial-gradient(ellipse 60% 80% at 80% 50%, oklch(0.75 0.14 65 / 0.15) 0%, transparent 70%)",
          }}
        />
        <div className="relative mx-auto flex max-w-3xl flex-col items-center gap-6 px-4 py-20 text-center">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Your photos are in there somewhere.
            <br />
            <span className="text-warm">Let&apos;s find them.</span>
          </h2>
          <p className="text-base text-background/70 max-w-md">
            Paste a Google Drive folder link and get searchable results in
            minutes — no signup, no credit card.
          </p>

          <div className="flex w-full max-w-md flex-col gap-3 sm:flex-row">
            <Input
              placeholder="Paste a Google Drive folder link..."
              className="h-11 flex-1 border-background/20 bg-background/10 text-background placeholder:text-background/40 focus-visible:ring-warm"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleStart()}
            />
            <Button
              onClick={handleStart}
              className="h-11 shrink-0 gap-1.5 bg-warm text-warm-foreground hover:bg-warm/90"
            >
              Get started free
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-4 text-xs text-background/50">
            <span className="flex items-center gap-1.5">
              <Check className="h-3 w-3" /> No account needed
            </span>
            <span className="flex items-center gap-1.5">
              <Check className="h-3 w-3" /> First 100 photos free
            </span>
            <span className="flex items-center gap-1.5">
              <Check className="h-3 w-3" /> Results in minutes
            </span>
          </div>
        </div>
      </section>

      {/* ── Footer ────────────────────────────────────────────── */}
      <footer className="bg-background">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 sm:flex-row sm:items-center sm:justify-between sm:gap-0">
          <div className="flex flex-col gap-1">
            <span className="text-sm font-semibold tracking-tight">imgsearch</span>
            <span className="text-xs text-muted-foreground">
              &copy; 2026 imgsearch.online
            </span>
          </div>
          <nav className="flex flex-wrap gap-x-5 gap-y-2">
            <Link
              href="/pricing"
              className="text-xs text-muted-foreground transition-colors hover:text-foreground"
            >
              Pricing
            </Link>
            <Link
              href="/blog"
              className="text-xs text-muted-foreground transition-colors hover:text-foreground"
            >
              Blog
            </Link>
            <Link
              href="/privacy"
              className="text-xs text-muted-foreground transition-colors hover:text-foreground"
            >
              Privacy
            </Link>
            <Link
              href="/terms"
              className="text-xs text-muted-foreground transition-colors hover:text-foreground"
            >
              Terms
            </Link>
            <Link
              href="/cookies"
              className="text-xs text-muted-foreground transition-colors hover:text-foreground"
            >
              Cookies
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
