"use client";

import { useEffect, useRef, useState } from "react";
import { useUser } from "@clerk/nextjs";
import { api } from "@/lib/api";
import { localFolders } from "@/lib/local-folders";
import type { LocalFolder } from "@/lib/local-folders";

interface UseFolderClaimResult {
  /** True when the claim prompt should be shown */
  showClaimPrompt: boolean;
  /** Number of anonymous folders eligible to claim */
  claimCount: number;
  /** Call this when user confirms — sends the claim request and clears localStorage */
  confirmClaim: () => Promise<void>;
  /** Call this when user dismisses */
  dismissClaim: () => void;
}

export function useFolderClaim(onClaimed?: () => void): UseFolderClaimResult {
  const { isSignedIn, isLoaded } = useUser();
  const hasChecked = useRef(false);
  const [showClaimPrompt, setShowClaimPrompt] = useState(false);
  const [claimItems, setClaimItems] = useState<LocalFolder[]>([]);

  useEffect(() => {
    if (!isLoaded) return;
    if (hasChecked.current) return;
    hasChecked.current = true;

    // Show claim prompt whenever auth loads and user is signed in with local anonymous folders.
    // This covers both in-page sign-in and Clerk's post-redirect re-mount.
    if (isSignedIn) {
      const items = localFolders.getAll().filter((f) => !!f.claimToken);
      if (items.length > 0) {
        setClaimItems(items);
        setShowClaimPrompt(true);
      }
    }
  }, [isSignedIn, isLoaded]);

  const confirmClaim = async () => {
    if (claimItems.length === 0) return;
    try {
      const claimable = claimItems.filter((f) => !!f.claimToken);
      if (claimable.length === 0) {
        localFolders.clear();
        onClaimed?.();
        return;
      }
      await api.claimFolders(
        claimable.map((f) => ({ folder_id: f.id, claim_token: f.claimToken }))
      );
      localFolders.clear();
      onClaimed?.();
    } catch {
      // Silent failure — folders remain in localStorage and can be claimed later
    } finally {
      setShowClaimPrompt(false);
      setClaimItems([]);
    }
  };

  const dismissClaim = () => {
    setShowClaimPrompt(false);
  };

  return {
    showClaimPrompt,
    claimCount: claimItems.length,
    confirmClaim,
    dismissClaim,
  };
}
