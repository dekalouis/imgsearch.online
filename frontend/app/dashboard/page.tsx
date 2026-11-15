"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useUser } from "@clerk/nextjs";
import { Plus, FolderSearch, Sparkles } from "lucide-react";
import { Navbar } from "@/components/layout/navbar";
import { Button } from "@/components/ui/button";
import { FolderCard } from "@/components/folders/folder-card";
import { AddFolderModal } from "@/components/folders/add-folder-modal";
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
import { localFolders } from "@/lib/local-folders";
import { useFolderClaim } from "@/hooks/use-folder-claim";
import type { FolderCreated, FolderRead } from "@/types/api";

function DashboardContent() {
  const searchParams = useSearchParams();
  const prefilledUrl = searchParams.get("url") ?? "";
  const upgradedParam = searchParams.get("upgraded") === "true";
  const { isSignedIn, isLoaded: authLoaded } = useUser();

  const [proModalOpen, setProModalOpen] = useState(upgradedParam);
  useEffect(() => {
    if (upgradedParam) {
      window.history.replaceState(null, "", "/dashboard");
    }
  }, [upgradedParam]);

  const [folders, setFolders] = useState<FolderRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(!!prefilledUrl);

  const loadFolders = () => {
    setLoading(true);
    const ids = !isSignedIn ? localFolders.getIds() : undefined;
    api
      .listFolders(ids)
      .then((all) => setFolders(all))
      .catch(() => setFolders([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!authLoaded) return;
    loadFolders();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authLoaded, isSignedIn]);

  const { showClaimPrompt, claimCount, confirmClaim, dismissClaim } =
    useFolderClaim(() => {
      loadFolders();
    });

  const handleAdded = (folder: FolderCreated) => {
    if (!isSignedIn) {
      localFolders.add(folder.id, folder.claim_token);
    }
    setFolders((prev) =>
      prev.some((f) => f.id === folder.id)
        ? prev.map((f) => (f.id === folder.id ? folder : f))
        : [folder, ...prev]
    );
  };

  const handleDelete = (id: string) => {
    localFolders.remove(id);
    setFolders((prev) => prev.filter((f) => f.id !== id));
  };

  const readyCount = folders.filter((f) => f.status === "ready").length;

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <Navbar />

      <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-10">
        {/* Page header */}
        <div className="mb-8 flex items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight">Your folders</h1>
            <p className="mt-0.5 text-sm text-muted-foreground">
              {loading
                ? "Loading…"
                : folders.length === 0
                ? "No folders yet — add one to get started"
                : `${folders.length} folder${folders.length !== 1 ? "s" : ""}${readyCount > 0 ? ` · ${readyCount} ready to search` : ""}`}
            </p>
          </div>
          <Button
            onClick={() => setModalOpen(true)}
            size="sm"
            className="h-9 shrink-0 gap-1.5"
          >
            <Plus className="h-3.5 w-3.5" />
            Add folder
          </Button>
        </div>

        {/* Guest nudge */}
        {!loading && !isSignedIn && folders.length > 0 && (
          <div className="mb-6 flex items-start gap-3 rounded-xl border border-warm/25 bg-warm/5 px-4 py-3.5">
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-warm" />
            <p className="text-sm text-muted-foreground">
              <span className="font-medium text-foreground">Sign in to keep these folders.</span>{" "}
              Guest folders expire after 3 days of inactivity.
            </p>
          </div>
        )}

        {/* Loading skeletons */}
        {loading && (
          <div className="flex flex-col gap-3">
            {[1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-[72px] w-full rounded-xl" />
            ))}
          </div>
        )}

        {/* Empty state */}
        {!loading && folders.length === 0 && (
          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border/70 bg-muted/20 py-20 text-center">
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-border/60 bg-background shadow-sm">
              <FolderSearch className="h-6 w-6 text-muted-foreground/60" />
            </div>
            <h3 className="mb-1.5 text-sm font-semibold">
              Add your first Google Drive folder
            </h3>
            <p className="mb-6 max-w-xs text-sm text-muted-foreground">
              Paste a public Drive folder link and search your photos by
              describing what you remember.
            </p>
            <Button
              onClick={() => setModalOpen(true)}
              size="sm"
              className="gap-1.5"
            >
              <Plus className="h-3.5 w-3.5" />
              Add folder
            </Button>
          </div>
        )}

        {/* Folder list */}
        {!loading && folders.length > 0 && (
          <div className="flex flex-col gap-2.5">
            {folders.map((folder) => (
              <FolderCard
                key={folder.id}
                folder={folder}
                onDelete={handleDelete}
              />
            ))}
          </div>
        )}
      </main>

      <AddFolderModal
        open={modalOpen}
        onOpenChange={setModalOpen}
        onAdded={handleAdded}
        defaultUrl={prefilledUrl}
      />

      {/* Welcome to Pro */}
      <Dialog open={proModalOpen} onOpenChange={setProModalOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>You&apos;re now on Pro</DialogTitle>
            <DialogDescription>
              You can now scan up to 1,000 photos per folder and add up to 10
              folders per day. Your new limits are active immediately.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button onClick={() => setProModalOpen(false)}>Got it</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Folder claim prompt */}
      <Dialog
        open={showClaimPrompt}
        onOpenChange={(open) => !open && dismissClaim()}
      >
        <DialogContent showCloseButton={false}>
          <DialogHeader>
            <DialogTitle>Save your folders to your account?</DialogTitle>
            <DialogDescription>
              You have {claimCount} folder{claimCount !== 1 ? "s" : ""} from
              this browser. Add them to your account so they&apos;re available
              everywhere and never expire.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={dismissClaim}>
              Not now
            </Button>
            <Button onClick={confirmClaim}>Save to account</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense>
      <DashboardContent />
    </Suspense>
  );
}
