"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { SignInButton, useUser } from "@clerk/nextjs";
import {
  Check,
  Camera,
  FolderOpen,
  Globe,
  Lock,
  Infinity,
  Zap,
  ChevronDown,
  Minus,
} from "lucide-react";
import { Navbar } from "@/components/layout/navbar";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

/* ── Tier data ──────────────────────────────────────────────────────────── */

interface TierFeature {
  icon: React.ElementType;
  text: string;
}

interface Tier {
  name: string;
  tagline: string;
  price: string;
  priceNote?: string;
  features: TierFeature[];
  highlight?: boolean;
  comingSoon?: boolean;
}

const TIERS: Tier[] = [
  {
    name: "Free",
    tagline: "No account needed",
    price: "Free",
    features: [
      { icon: Camera, text: "Up to 100 photos per folder" },
      { icon: FolderOpen, text: "Up to 3 folders per day" },
      { icon: Globe, text: "Public Drive folders only" },
      { icon: Check, text: "Sign in to save folders permanently" },
    ],
  },
  {
    name: "Pro",
    tagline: "For bigger libraries",
    price: "$7.99",
    priceNote: "/month",
    highlight: true,
    features: [
      { icon: Camera, text: "Up to 1,000 photos per folder" },
      { icon: FolderOpen, text: "Up to 10 folders per day" },
      { icon: Globe, text: "Public Drive folders only" },
      { icon: Check, text: "Folders saved permanently" },
      { icon: Zap, text: "Priority indexing" },
    ],
  },
  {
    name: "Max",
    tagline: "Coming soon",
    price: "≈ $20",
    priceNote: "/month",
    comingSoon: true,
    features: [
      { icon: Camera, text: "Unlimited photos per folder" },
      { icon: Infinity, text: "Unlimited folders" },
      { icon: Lock, text: "Private Drive folder support" },
      { icon: Check, text: "Folders saved permanently" },
      { icon: Zap, text: "Priority indexing" },
    ],
  },
];

/* ── FAQ data ───────────────────────────────────────────────────────────── */

const FAQS = [
  {
    q: "What counts as a photo?",
    a: "JPG, PNG, WebP, and GIF files. We skip documents, videos, and other non-image files automatically.",
  },
  {
    q: "How long does indexing take?",
    a: "It depends on the folder size. A folder with 100 photos typically takes a few minutes. Larger folders take longer — you'll see progress in the dashboard. Searching is fast once indexing is done.",
  },
  {
    q: "What happens when a folder expires?",
    a: "Guest folders are cleaned up after 3 days of inactivity to free space. Sign in to keep your folders permanently. You can always re-add the same folder — we'll scan it again.",
  },
  {
    q: "Can I search private Google Drive folders?",
    a: "Not yet. Private folder support is planned for the Max plan, which is not available for purchase yet.",
  },
  {
    q: "What if my folder has more than 100 photos?",
    a: "The free plan scans the first 100 photos. Upgrade to Pro to scan up to 1,000 photos per folder.",
  },
  {
    q: "Do you store my photos?",
    a: "We generate thumbnails and search embeddings so you can find your photos. The originals always stay in your Google Drive.",
  },
];

/* ── FAQ Item ───────────────────────────────────────────────────────────── */

function FaqItem({ q, a }: { q: string; a: string }) {
  const [open, setOpen] = useState(false);

  return (
    <div className="border-b border-border/50 last:border-0">
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between gap-4 py-5 text-left"
      >
        <span className="text-sm font-medium text-foreground">{q}</span>
        <ChevronDown
          className={`h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-200 ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>
      <div
        className={`grid transition-[grid-template-rows] duration-200 ease-out ${
          open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"
        }`}
      >
        <div className="overflow-hidden">
          <p className="pb-5 text-sm leading-relaxed text-muted-foreground">{a}</p>
        </div>
      </div>
    </div>
  );
}

/* ── Page ───────────────────────────────────────────────────────────────── */

export default function PricingPage() {
  const router = useRouter();
  const { isSignedIn, isLoaded } = useUser();
  const [upgrading, setUpgrading] = useState(false);
  const [isPro, setIsPro] = useState(false);
  const [isGracePeriod, setIsGracePeriod] = useState(false);

  useEffect(() => {
    if (!isSignedIn) return;
    api
      .getMe()
      .then((data) => {
        setIsPro(data.plan === "pro");
        setIsGracePeriod(
          data.plan === "pro" && !!data.pro_expires_at && !data.pro_renews_at
        );
      })
      .catch(() => {});
  }, [isSignedIn]);

  const handleUpgrade = async () => {
    setUpgrading(true);
    try {
      const { checkout_url } = await api.createCheckoutSession();
      window.location.href = checkout_url;
    } catch {
      setUpgrading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <Navbar />

      <main className="flex-1">
        {/* ── Header ── */}
        <div className="border-b border-border/40">
          <div className="mx-auto max-w-3xl px-4 py-16 text-center">
            <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-warm">
              Pricing
            </p>
            <h1 className="mb-4 text-3xl font-bold tracking-tight sm:text-4xl">
              Start free. Upgrade when you need more.
            </h1>
            <p className="mx-auto max-w-lg text-base text-muted-foreground">
              Search any public Google Drive folder without an account. Sign in
              to keep your folders, or go Pro for bigger libraries.
            </p>
          </div>
        </div>

        {/* ── Tier cards ── */}
        <div className="mx-auto max-w-4xl px-4 py-14">
          <div className="grid gap-5 sm:grid-cols-3">
            {TIERS.map((tier) => (
              <div
                key={tier.name}
                className={`relative flex flex-col rounded-xl border p-6 ${
                  tier.highlight
                    ? "border-warm/40 bg-warm/[0.04] shadow-sm shadow-warm/10"
                    : "border-border bg-card"
                } ${tier.comingSoon ? "opacity-65" : ""}`}
              >
                {tier.highlight && (
                  <span className="absolute -top-3 left-5 rounded-full bg-warm px-3 py-0.5 text-[10px] font-bold uppercase tracking-wider text-warm-foreground">
                    Most popular
                  </span>
                )}
                {tier.comingSoon && (
                  <span className="absolute -top-3 left-5 rounded-full border border-border bg-background px-3 py-0.5 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                    Coming soon
                  </span>
                )}

                {/* Header */}
                <div className="mb-6">
                  <h3 className="text-base font-bold">{tier.name}</h3>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {tier.tagline}
                  </p>
                  <div className="mt-4 flex items-baseline gap-1">
                    <span className="text-3xl font-bold tracking-tight">
                      {tier.price}
                    </span>
                    {tier.priceNote && (
                      <span className="text-sm text-muted-foreground">
                        {tier.priceNote}
                      </span>
                    )}
                  </div>
                </div>

                {/* Features */}
                <ul className="mb-7 flex flex-1 flex-col gap-3">
                  {tier.features.map((f) => (
                    <li
                      key={f.text}
                      className="flex items-start gap-2.5 text-sm text-muted-foreground"
                    >
                      <f.icon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-foreground/60" />
                      {f.text}
                    </li>
                  ))}
                </ul>

                {/* CTA */}
                {tier.name === "Free" &&
                  (isLoaded && isSignedIn ? (
                    <Button
                      variant="outline"
                      className="w-full"
                      onClick={() => router.push("/dashboard")}
                    >
                      Go to dashboard
                    </Button>
                  ) : (
                    <Button
                      variant="outline"
                      className="w-full"
                      onClick={() => router.push("/dashboard")}
                    >
                      Get started free
                    </Button>
                  ))}

                {tier.name === "Pro" &&
                  (isLoaded && isSignedIn ? (
                    isPro ? (
                      isGracePeriod ? (
                        <Button
                          className="w-full bg-warm text-warm-foreground hover:bg-warm/90"
                          onClick={handleUpgrade}
                          disabled={upgrading}
                        >
                          {upgrading ? "Opening…" : "Resubscribe"}
                        </Button>
                      ) : (
                        <Button
                          variant="outline"
                          className="w-full"
                          onClick={() => router.push("/settings")}
                        >
                          Manage subscription
                        </Button>
                      )
                    ) : (
                      <Button
                        className="w-full bg-warm text-warm-foreground hover:bg-warm/90"
                        onClick={handleUpgrade}
                        disabled={upgrading}
                      >
                        {upgrading ? "Opening…" : "Upgrade to Pro"}
                      </Button>
                    )
                  ) : (
                    <SignInButton mode="modal">
                      <Button className="w-full bg-warm text-warm-foreground hover:bg-warm/90">
                        Sign in to upgrade
                      </Button>
                    </SignInButton>
                  ))}

                {tier.name === "Max" && (
                  <Button variant="outline" className="w-full" disabled>
                    Not yet available
                  </Button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* ── Comparison table ── */}
        <div className="border-t border-border/40 bg-muted/20">
          <div className="mx-auto max-w-2xl px-4 py-14">
            <h2 className="mb-8 text-center text-lg font-bold tracking-tight">
              Plan comparison
            </h2>

            <div className="overflow-x-auto rounded-xl border border-border bg-card">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border/60">
                    <th className="px-5 py-4 text-left text-xs font-medium text-muted-foreground w-1/2" />
                    <th className="px-4 py-4 text-center text-xs font-medium text-muted-foreground">
                      Free
                    </th>
                    <th className="px-4 py-4 text-center text-xs font-bold text-warm">
                      Pro
                    </th>
                    <th className="px-4 py-4 text-center text-xs font-medium text-muted-foreground">
                      Max
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40">
                  {[
                    {
                      label: "Photos per folder",
                      free: "100",
                      pro: "1,000",
                      max: "Unlimited",
                    },
                    {
                      label: "Folders per day",
                      free: "3",
                      pro: "10",
                      max: "Unlimited",
                    },
                    {
                      label: "Folder retention",
                      free: "3 days (guest)",
                      pro: "Permanent",
                      max: "Permanent",
                    },
                    {
                      label: "Private Drive folders",
                      free: null,
                      pro: null,
                      max: "Coming soon",
                    },
                    {
                      label: "Priority indexing",
                      free: null,
                      pro: true,
                      max: true,
                    },
                  ].map((row) => (
                    <tr key={row.label}>
                      <td className="px-5 py-3.5 text-sm text-muted-foreground">
                        {row.label}
                      </td>
                      {(["free", "pro", "max"] as const).map((plan) => {
                        const val = row[plan];
                        return (
                          <td
                            key={plan}
                            className={`px-4 py-3.5 text-center text-sm ${plan === "pro" ? "font-medium text-warm" : "text-muted-foreground"}`}
                          >
                            {val === true ? (
                              <Check className="mx-auto h-4 w-4 text-warm" />
                            ) : val === null ? (
                              <Minus className="mx-auto h-3.5 w-3.5 text-border" />
                            ) : (
                              val
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <p className="mt-4 text-center text-xs text-muted-foreground">
              Guest folders expire after 3 days of inactivity.{" "}
              <Link
                href="/dashboard"
                className="underline decoration-dotted underline-offset-2 hover:text-foreground transition-colors"
              >
                Sign in to keep them permanently.
              </Link>
            </p>
          </div>
        </div>

        {/* ── FAQ ── */}
        <div className="border-t border-border/40">
          <div className="mx-auto max-w-2xl px-4 py-14">
            <h2 className="mb-8 text-center text-lg font-bold tracking-tight">
              Frequently asked questions
            </h2>
            <div>
              {FAQS.map((faq) => (
                <FaqItem key={faq.q} q={faq.q} a={faq.a} />
              ))}
            </div>
          </div>
        </div>
      </main>

      <footer className="border-t border-border/40">
        <div className="mx-auto flex h-12 max-w-6xl items-center justify-between px-4">
          <span className="text-xs text-muted-foreground">
            &copy; 2026 imgsearch.online
          </span>
          <nav className="flex items-center gap-5">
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
          </nav>
        </div>
      </footer>
    </div>
  );
}
