"use client";

import { useState } from "react";
import { useUser } from "@clerk/nextjs";
import Link from "next/link";
import { toast } from "sonner";
import {
  MoreHorizontal,
  RefreshCw,
  Trash2,
  Search,
  Globe,
  Lock,
  Loader2,
  Images,
  Clock,
} from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import { IndexingProgress } from "./indexing-progress";
import { useFolderPoll } from "@/hooks/use-folder-poll";
import { api } from "@/lib/api";
import { localFolders } from "@/lib/local-folders";
import type { FolderRead, FolderStatus, FolderStatusResponse } from "@/types/api";

/* ── Status config ────────────────────────────────────────────────────── */

const STATUS_CONFIG: Record<
  FolderStatus,
  { dot: string; label: string }
> = {
  pending:    { dot: "bg-amber-400",        label: "Queued" },
  processing: { dot: "bg-blue-400 animate-pulse", label: "Scanning" },
  ready:      { dot: "bg-green-500",        label: "Ready" },
  error:      { dot: "bg-destructive",      label: "Error" },
};

/* ── Helpers ──────────────────────────────────────────────────────────── */

function formatTTL(expiresAt: string): string {
  const ms = new Date(expiresAt).getTime() - Date.now();
  if (ms <= 0) return "Expired";
  const mins = Math.floor(ms / 60000);
  const days = Math.floor(mins / 1440);
  const hours = Math.floor((mins % 1440) / 60);
  const rem = mins % 60;
  if (days > 0) return `${days}d ${hours}h left`;
  if (hours > 0) return `${hours}h ${rem}m left`;
  return `${rem}m left`;
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

/* ── Props ────────────────────────────────────────────────────────────── */

interface FolderCardProps {
  folder: FolderRead;
  onDelete: (id: string) => void;
}

/* ── Component ────────────────────────────────────────────────────────── */

export function FolderCard({ folder: initial, onDelete }: FolderCardProps) {
  const { isSignedIn } = useUser();
  const [folder, setFolder] = useState<FolderRead>(initial);
  const [deleting, setDeleting] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const claimToken = localFolders.getToken(folder.id);
  const canMutate = isSignedIn || !!claimToken;

  const isActive = folder.status === "pending" || folder.status === "processing";
  const isPartial =
    folder.status === "ready" &&
    folder.images_processed > 0 &&
    folder.images_processed < folder.image_count;
  const isEmpty = folder.status === "ready" && folder.images_processed === 0;
  const isReady = folder.status === "ready" && !isEmpty;

  const effectiveStatus: FolderStatus =
    isPartial || isEmpty ? "error" : folder.status;

  useFolderPoll(folder.id, isActive, (update: FolderStatusResponse) => {
    setFolder((prev) => ({
      ...prev,
      status: update.status,
      error_message: update.error_message,
      image_count: update.image_count,
      images_processed: update.images_processed,
    }));
  });

  const handleResume = async () => {
    try {
      await api.resumeFolder(folder.id, claimToken);
      setFolder((prev) => ({ ...prev, status: "pending" }));
      toast.success("Resuming scan");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to resume");
    }
  };

  const handleReindex = async () => {
    try {
      await api.reindexFolder(folder.id, claimToken);
      setFolder((prev) => ({ ...prev, status: "pending", images_processed: 0 }));
      toast.success("Re-scanning started");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to re-index");
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    setDeleteOpen(false);
    try {
      if (isSignedIn || claimToken) {
        await api.deleteFolder(folder.id, claimToken);
      }
      onDelete(folder.id);
      toast.success("Folder removed");
    } catch (e) {
      setDeleting(false);
      toast.error(e instanceof Error ? e.message : "Failed to delete");
    }
  };

  const { dot, label } = STATUS_CONFIG[effectiveStatus] ?? STATUS_CONFIG["pending"];
  const displayLabel = isPartial ? "Partial" : isEmpty ? "Failed" : label;

  return (
    <>
      <div
        className={cn(
          "group rounded-xl border border-border/60 bg-card px-4 py-3.5 transition-colors",
          isReady && "hover:border-border"
        )}
      >
        <div className="flex items-center gap-3">
          {/* Status dot */}
          <span className={cn("h-2 w-2 shrink-0 rounded-full", dot)} />

          {/* Main info */}
          <div className="flex min-w-0 flex-1 flex-col gap-0.5">
            <div className="flex items-center gap-2">
              <span className="truncate text-sm font-medium">{folder.name}</span>
              <span className="text-muted-foreground/50 shrink-0">
                {folder.is_public ? (
                  <Globe className="h-3 w-3" />
                ) : (
                  <Lock className="h-3 w-3" />
                )}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
              {/* Status label */}
              <span
                className={cn(
                  "text-xs",
                  effectiveStatus === "ready"
                    ? "text-muted-foreground"
                    : effectiveStatus === "error"
                    ? "text-destructive"
                    : effectiveStatus === "processing"
                    ? "text-blue-500 dark:text-blue-400"
                    : "text-amber-500"
                )}
              >
                {displayLabel}
              </span>

              {/* Photo count */}
              {isReady && !isPartial && (
                <span className="flex items-center gap-1 text-xs text-muted-foreground">
                  <Images className="h-2.5 w-2.5" />
                  {folder.image_count.toLocaleString()} photos
                </span>
              )}
              {(isPartial || isEmpty) && (
                <span className="text-xs text-muted-foreground">
                  {folder.images_processed} / {folder.image_count} scanned
                </span>
              )}
              {isActive && folder.image_count > 0 && (
                <span className="text-xs text-muted-foreground">
                  {folder.images_processed} / {folder.image_count}
                </span>
              )}

              {/* Expiry */}
              {folder.expires_at && (
                <span className="flex items-center gap-1 text-xs text-muted-foreground">
                  <Clock className="h-2.5 w-2.5" />
                  {formatTTL(folder.expires_at)}
                </span>
              )}

              {/* Last indexed */}
              {isReady && folder.last_indexed_at && (
                <span className="text-xs text-muted-foreground/60">
                  Scanned {formatDate(folder.last_indexed_at)}
                </span>
              )}
            </div>
          </div>

          {/* Actions */}
          <div className="flex shrink-0 items-center gap-1.5">
            {isReady && (
              <Link
                href={`/search/${folder.id}`}
                className={cn(
                  buttonVariants({ variant: "outline", size: "sm" }),
                  "h-8 gap-1.5 text-xs"
                )}
              >
                <Search className="h-3 w-3" />
                Search
              </Link>
            )}
            {(isPartial || isEmpty) && canMutate && (
              <Button
                variant="outline"
                size="sm"
                className="h-8 gap-1.5 text-xs"
                onClick={handleResume}
              >
                <RefreshCw className="h-3 w-3" />
                {isEmpty ? "Retry" : "Resume"}
              </Button>
            )}

            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    disabled={deleting}
                    className="h-8 w-8 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100"
                  />
                }
              >
                <MoreHorizontal className="h-4 w-4" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                {canMutate && (
                  <>
                    <DropdownMenuItem onClick={handleReindex} disabled={isActive}>
                      <RefreshCw className="mr-2 h-3.5 w-3.5" />
                      Re-scan folder
                    </DropdownMenuItem>
                    <DropdownMenuSeparator />
                  </>
                )}
                <DropdownMenuItem
                  onClick={() => setDeleteOpen(true)}
                  className="text-destructive focus:text-destructive"
                >
                  <Trash2 className="mr-2 h-3.5 w-3.5" />
                  {canMutate ? "Delete" : "Remove from list"}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>

        {/* Indexing progress bar */}
        {folder.status === "processing" && (
          <div className="mt-3 pl-5">
            <IndexingProgress
              processed={folder.images_processed}
              total={folder.image_count}
            />
          </div>
        )}

        {/* Error message */}
        {folder.status === "error" && folder.error_message && (
          <p className="mt-2 pl-5 text-xs text-destructive">
            {folder.error_message}
          </p>
        )}
      </div>

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent showCloseButton={false}>
          <DialogHeader>
            <DialogTitle>Delete folder?</DialogTitle>
            <DialogDescription>
              &ldquo;{folder.name}&rdquo; and all its scanned data will be
              permanently removed. This cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={deleting}
            >
              {deleting && (
                <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
              )}
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
