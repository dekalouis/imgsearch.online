"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { SignInButton, UserButton, useUser } from "@clerk/nextjs";
import { Menu, X } from "lucide-react";
import { ThemeToggle } from "./theme-toggle";
import { api } from "@/lib/api";

const ADMIN_USER_ID = process.env.NEXT_PUBLIC_ADMIN_USER_ID;

function PlanRefresher({ onRefresh }: { onRefresh: () => void }) {
  const searchParams = useSearchParams();
  useEffect(() => {
    if (searchParams.get("upgraded") === "true") onRefresh();
  }, [searchParams, onRefresh]);
  return null;
}

interface NavbarProps {
  showDashboard?: boolean;
}

export function Navbar({ showDashboard }: NavbarProps) {
  const { isSignedIn, isLoaded, user } = useUser();
  const isAdmin = !!(ADMIN_USER_ID && user?.id === ADMIN_USER_ID);
  const shouldShowDashboard = showDashboard ?? !!isSignedIn;
  const [isPro, setIsPro] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  const fetchPlan = () => {
    api.getMe().then((d) => setIsPro(d.plan === "pro")).catch(() => {});
  };

  useEffect(() => {
    if (!isSignedIn) return;
    fetchPlan();
  }, [isSignedIn]);

  // Close menu on outside click
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    if (menuOpen) document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [menuOpen]);

  const navLinks = (
    <>
      {shouldShowDashboard && (
        <Link href="/dashboard" onClick={() => setMenuOpen(false)}
          className="text-sm text-muted-foreground transition-colors hover:text-foreground">
          Dashboard
        </Link>
      )}
      <Link href="/blog" onClick={() => setMenuOpen(false)}
        className="text-sm text-muted-foreground transition-colors hover:text-foreground">
        Blog
      </Link>
      <Link href="/pricing" onClick={() => setMenuOpen(false)}
        className="text-sm text-muted-foreground transition-colors hover:text-foreground">
        Pricing
      </Link>
      {isSignedIn && (
        <Link href="/settings" onClick={() => setMenuOpen(false)}
          className="text-sm text-muted-foreground transition-colors hover:text-foreground">
          Settings
        </Link>
      )}
      {isAdmin && (
        <Link href="/admin/blog" onClick={() => setMenuOpen(false)}
          className="text-sm text-muted-foreground transition-colors hover:text-foreground">
          Admin
        </Link>
      )}
    </>
  );

  return (
    <header className="sticky top-0 z-50 border-b border-border/40 bg-background/80 backdrop-blur">
      {isSignedIn && (
        <Suspense fallback={null}>
          <PlanRefresher onRefresh={fetchPlan} />
        </Suspense>
      )}

      <div className="mx-auto flex h-14 max-w-6xl items-center px-4">

        {/* ── Mobile layout ── */}
        <div className="flex w-full items-center justify-between md:hidden">
          {/* Left: kebab/hamburger */}
          <div className="relative" ref={menuRef}>
            <button
              onClick={() => setMenuOpen((o) => !o)}
              className="flex h-8 w-8 items-center justify-center rounded-md text-muted-foreground hover:text-foreground transition-colors"
              aria-label="Open menu"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            {menuOpen && (
              <div className="absolute left-0 top-10 z-50 flex min-w-[160px] flex-col gap-1 rounded-xl border border-border/60 bg-background/95 p-2 shadow-lg backdrop-blur">
                {navLinks}
              </div>
            )}
          </div>

          {/* Center: logo */}
          <Link href="/" className="absolute left-1/2 -translate-x-1/2 flex items-center gap-1.5 text-sm font-semibold tracking-tight text-[oklch(0.52_0.16_55)] dark:text-warm">
            imgsearch
            {isPro && (
              <span className="rounded-full bg-warm px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-warm-foreground">
                Pro
              </span>
            )}
          </Link>

          {/* Right: theme + auth */}
          <div className="flex items-center gap-2">
            <ThemeToggle />
            {isLoaded && (
              isSignedIn ? (
                <UserButton />
              ) : (
                <SignInButton mode="modal">
                  <button className="rounded-md bg-foreground px-3 py-1.5 text-xs font-medium text-background transition-opacity hover:opacity-80">
                    Sign in
                  </button>
                </SignInButton>
              )
            )}
          </div>
        </div>

        {/* ── Desktop layout ── */}
        <div className="hidden w-full items-center justify-between md:flex">
          <Link href="/" className="flex items-center gap-1.5 text-sm font-semibold tracking-tight text-[oklch(0.52_0.16_55)] dark:text-warm">
            imgsearch
            {isPro && (
              <span className="rounded-full bg-warm px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-warm-foreground">
                Pro
              </span>
            )}
          </Link>
          <div className="flex items-center gap-3">
            {navLinks}
            <ThemeToggle />
            {isLoaded && (
              isSignedIn ? (
                <UserButton />
              ) : (
                <SignInButton mode="modal">
                  <button className="rounded-md bg-foreground px-3 py-1.5 text-xs font-medium text-background transition-opacity hover:opacity-80">
                    Sign in
                  </button>
                </SignInButton>
              )
            )}
          </div>
        </div>

      </div>
    </header>
  );
}
