"use client";

import { useEffect, useState, Suspense } from "react";
import { useRouter } from "next/navigation";
import { useUser, useClerk } from "@clerk/nextjs";
import { Navbar } from "@/components/layout/navbar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { api } from "@/lib/api";

function SettingsContent() {
  const router = useRouter();
  const { isSignedIn, isLoaded } = useUser();
  const { signOut } = useClerk();

  const [userInfo, setUserInfo] = useState<{
    email: string;
    name: string;
    plan: string;
    pro_renews_at: string | null;
    pro_expires_at: string | null;
  } | null>(null);
  const [loadingInfo, setLoadingInfo] = useState(true);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [upgradingPlan, setUpgradingPlan] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [canceling, setCanceling] = useState(false);

  // Redirect anonymous users
  useEffect(() => {
    if (isLoaded && !isSignedIn) {
      router.replace("/");
    }
  }, [isLoaded, isSignedIn, router]);

  useEffect(() => {
    if (!isSignedIn) return;
    api
      .getMe()
      .then((data) => setUserInfo(data))
      .catch(() => setUserInfo(null))
      .finally(() => setLoadingInfo(false));
  }, [isSignedIn]);

  const handleDeleteAccount = async () => {
    setDeleting(true);
    try {
      await api.deleteAccount();
      await signOut();
      router.push("/");
    } catch {
      setDeleting(false);
      setDeleteOpen(false);
    }
  };

  const handleUpgrade = async () => {
    setUpgradingPlan(true);
    try {
      const { checkout_url } = await api.createCheckoutSession();
      window.location.href = checkout_url;
    } catch {
      setUpgradingPlan(false);
    }
  };

  const handleCancelSubscription = async () => {
    setCanceling(true);
    try {
      await api.cancelSubscription();
      setCancelOpen(false);
      // Refresh user info so billing dates update immediately
      const data = await api.getMe();
      setUserInfo(data);
    } catch {
      // fall through
    } finally {
      setCanceling(false);
    }
  };

  if (!isLoaded || !isSignedIn) return null;

  const isPro = userInfo?.plan === "pro";

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <main className="mx-auto max-w-2xl px-4 py-12">
        <h1 className="mb-8 text-2xl font-semibold tracking-tight">Settings</h1>

        {/* Account section */}
        <section className="mb-6 rounded-lg border border-border p-6">
          <h2 className="mb-4 text-sm font-medium text-muted-foreground uppercase tracking-wide">
            Account
          </h2>
          {loadingInfo ? (
            <div className="space-y-3">
              <Skeleton className="h-4 w-48" />
              <Skeleton className="h-4 w-64" />
              <Skeleton className="h-6 w-16" />
            </div>
          ) : userInfo ? (
            <div className="space-y-3">
              {userInfo.name && (
                <div>
                  <span className="text-xs text-muted-foreground">Name</span>
                  <p className="text-sm">{userInfo.name}</p>
                </div>
              )}
              <div>
                <span className="text-xs text-muted-foreground">Email</span>
                <p className="text-sm">{userInfo.email}</p>
              </div>
              <div>
                <span className="text-xs text-muted-foreground">Plan</span>
                <div className="mt-1">
                  <Badge variant={isPro ? "default" : "secondary"}>
                    {isPro ? "Pro" : "Free"}
                  </Badge>
                </div>
              </div>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Could not load account info.</p>
          )}
        </section>

        {/* Subscription section */}
        <section className="mb-6 rounded-lg border border-border p-6">
          <h2 className="mb-4 text-sm font-medium text-muted-foreground uppercase tracking-wide">
            Subscription
          </h2>
          {loadingInfo ? (
            <Skeleton className="h-9 w-36" />
          ) : isPro ? (
            <div className="space-y-3">
              {userInfo?.pro_renews_at ? (
                // Active subscription
                <>
                  <p className="text-sm text-muted-foreground">
                    You&apos;re on the <strong>Pro plan</strong> — up to 1,000 photos per folder,
                    up to 10 folders per day.
                  </p>
                  <p className="text-sm text-muted-foreground">
                    Next billing:{" "}
                    <span className="font-medium text-foreground">
                      {new Date(userInfo.pro_renews_at).toLocaleDateString(undefined, {
                        year: "numeric",
                        month: "long",
                        day: "numeric",
                      })}
                    </span>
                  </p>
                </>
              ) : userInfo?.pro_expires_at ? (
                // Canceled — in grace period
                <>
                  <p className="text-sm text-muted-foreground">
                    Your subscription has been canceled.
                  </p>
                  <p className="text-sm text-muted-foreground">
                    Pro access until:{" "}
                    <span className="font-medium text-foreground">
                      {new Date(userInfo.pro_expires_at).toLocaleDateString(undefined, {
                        year: "numeric",
                        month: "long",
                        day: "numeric",
                      })}
                    </span>
                  </p>
                  <Button size="sm" onClick={handleUpgrade} disabled={upgradingPlan}>
                    {upgradingPlan ? "Redirecting…" : "Resubscribe"}
                  </Button>
                </>
              ) : (
                <p className="text-sm text-muted-foreground">
                  You&apos;re on the <strong>Pro plan</strong> — up to 1,000 photos per folder,
                  up to 10 folders per day.
                </p>
              )}
              {userInfo?.pro_renews_at && (
                <Button
                  size="sm"
                  variant="outline"
                  className="text-destructive hover:text-destructive"
                  onClick={() => setCancelOpen(true)}
                >
                  Cancel subscription
                </Button>
              )}
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">
                You&apos;re on the <strong>Free plan</strong> — up to 100 photos per folder,
                3 folders per 24 hours. Upgrade for 10× more capacity.
              </p>
              <Button size="sm" onClick={handleUpgrade} disabled={upgradingPlan}>
                {upgradingPlan ? "Redirecting…" : "Upgrade to Pro"}
              </Button>
            </div>
          )}
        </section>

        {/* Danger Zone */}
        <section className="rounded-lg border border-destructive/30 p-6">
          <h2 className="mb-1 text-sm font-medium text-destructive uppercase tracking-wide">
            Danger Zone
          </h2>
          <p className="mb-4 text-sm text-muted-foreground">
            Permanently delete your account and all your photo folders.
          </p>
          {isPro ? (
            <p className="text-sm text-muted-foreground">
              Cancel your subscription before deleting your account. Use the{" "}
              <strong>Subscription</strong> section above to cancel.
            </p>
          ) : (
            <Button
              variant="destructive"
              size="sm"
              onClick={() => setDeleteOpen(true)}
            >
              Delete account
            </Button>
          )}
        </section>
      </main>

      <Dialog open={cancelOpen} onOpenChange={setCancelOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Cancel subscription?</DialogTitle>
            <DialogDescription>
              You&apos;ll keep Pro access until the end of your current billing period. After that, your account will revert to the Free plan.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCancelOpen(false)} disabled={canceling}>
              Keep Pro
            </Button>
            <Button variant="destructive" onClick={handleCancelSubscription} disabled={canceling}>
              {canceling ? "Canceling…" : "Yes, cancel"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete account?</DialogTitle>
            <DialogDescription>
              This will permanently delete your account and all folders you own.
              Folders shared with other users will remain. This cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteOpen(false)} disabled={deleting}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleDeleteAccount} disabled={deleting}>
              {deleting ? "Deleting…" : "Delete my account"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <Suspense>
      <SettingsContent />
    </Suspense>
  );
}
