"use client";

import { useState } from "react";
import { ArrowUp, FolderOpen, SlidersHorizontal } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";

interface ChatInputBarProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onChangeFolderLink: () => void;
  loading?: boolean;
  hasHistory?: boolean;
  onClearHistory?: () => void;
}

export function ChatInputBar({
  value,
  onChange,
  onSubmit,
  onChangeFolderLink,
  loading,
  hasHistory,
  onClearHistory,
}: ChatInputBarProps) {
  const [deleteHistoryOpen, setDeleteHistoryOpen] = useState(false);
  const canSubmit = !loading && !!value.trim();

  return (
    <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 pt-4 pb-8">
      {/* Unified pill input */}
      <div
        className={cn(
          "flex flex-1 items-center rounded-full border border-input bg-background px-4 shadow-sm",
          "transition-all duration-200 focus-within:shadow-md focus-within:ring-1 focus-within:ring-ring/50"
        )}
      >
        <input
          placeholder="Describe the photo you're looking for…"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && canSubmit) onSubmit();
          }}
          className="h-11 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/70"
        />
        <button
          onClick={onSubmit}
          disabled={!canSubmit}
          aria-label="Search"
          className={cn(
            "ml-2 flex h-7 w-7 shrink-0 items-center justify-center rounded-full transition-all duration-150",
            canSubmit
              ? "bg-primary text-primary-foreground hover:opacity-90 active:scale-95"
              : "bg-muted text-muted-foreground opacity-40"
          )}
        >
          {loading ? (
            <svg className="h-3.5 w-3.5 animate-spin" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
            </svg>
          ) : (
            <ArrowUp className="h-3.5 w-3.5" />
          )}
        </button>
      </div>

      {/* Change folder icon button */}
      <button
        onClick={onChangeFolderLink}
        title="Change folder"
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
      >
        <FolderOpen className="h-4 w-4" />
      </button>

      {/* Settings dropdown */}
      <DropdownMenu>
        <DropdownMenuTrigger
          title="Settings"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          <SlidersHorizontal className="h-4 w-4" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem
            disabled={!hasHistory}
            onClick={() => hasHistory && setDeleteHistoryOpen(true)}
            className="text-sm"
          >
            Clear search history
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={deleteHistoryOpen} onOpenChange={setDeleteHistoryOpen}>
        <DialogContent showCloseButton={false}>
          <DialogHeader>
            <DialogTitle>Clear search history?</DialogTitle>
            <DialogDescription>
              All your saved searches for this folder will be permanently removed. This cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteHistoryOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => {
                onClearHistory?.();
                setDeleteHistoryOpen(false);
              }}
            >
              Clear history
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
