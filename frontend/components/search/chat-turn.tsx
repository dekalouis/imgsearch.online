"use client";

import { useState } from "react";
import { zipSync } from "fflate";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { MasonryGrid } from "./masonry-grid";
import { api } from "@/lib/api";
import type { ChatTurn } from "@/hooks/use-chat-search";
import type { SearchResultItem } from "@/types/api";

async function fetchBlob(r2Key: string): Promise<Uint8Array | null> {
  try {
    const res = await fetch(`/api/r2?key=${encodeURIComponent(r2Key)}`);
    if (!res.ok) return null;
    return new Uint8Array(await res.arrayBuffer());
  } catch {
    return null;
  }
}

async function downloadAsZip(items: SearchResultItem[], zipName: string) {
  const CONCURRENCY = 5;
  const files: Record<string, Uint8Array> = {};

  for (let i = 0; i < items.length; i += CONCURRENCY) {
    const batch = items.slice(i, i + CONCURRENCY);
    const results = await Promise.all(
      batch.map((item) => fetchBlob(item.preview_r2_key).then((data) => ({ item, data })))
    );
    for (const { item, data } of results) {
      if (data) files[item.filename] = data;
    }
  }

  const zipped = zipSync(files);
  const blob = new Blob([zipped.buffer as ArrayBuffer], { type: "application/zip" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = zipName;
  a.click();
  URL.revokeObjectURL(url);
}

interface ChatTurnProps {
  turn: ChatTurn;
  folderId: string;
  folderImageCount: number | null;
  onLoadMore: () => void;
  onSelectImage: (item: SearchResultItem) => void;
}

const RESPONSES = [
  (q: string, shown: number, total: number, folder: string) =>
    `${folder}here ${shown === 1 ? "is" : "are"} ${shown} of ${total} ${total === 1 ? "shot" : "shots"} matching "${q}". What do you think?`,
  (q: string, shown: number, total: number, folder: string) =>
    `${folder}found ${shown} of ${total} ${total === 1 ? "photo" : "photos"} for "${q}". Anything catch your eye?`,
  (q: string, shown: number, total: number, folder: string) =>
    `${folder}${shown} of ${total} ${total === 1 ? "photo" : "photos"} came back for "${q}". Any of these the one?`,
  (q: string, shown: number, total: number, folder: string) =>
    `${folder}pulled up ${shown} of ${total} ${total === 1 ? "photo" : "photos"} for "${q}". What do you think?`,
  (q: string, shown: number, total: number, folder: string) =>
    `${folder}here ${shown === 1 ? "is" : "are"} ${shown} of ${total} ${total === 1 ? "match" : "matches"} for "${q}". See anything you like?`,
];

function buildResponseText(
  turn: ChatTurn,
  folderImageCount: number | null
): string {
  if (turn.error) return "Something went wrong. Try again.";
  if (turn.total === 0) return `No photos matched "${turn.query}".`;

  const folderPart =
    folderImageCount != null
      ? `From the ${folderImageCount} photos in the folder, `
      : "";
  const shown = turn.results.length;
  const total = turn.total;

  // Pick a variant deterministically from the query string so it's stable
  // across re-renders but varies between different searches.
  const idx =
    turn.query.split("").reduce((acc, c) => acc + c.charCodeAt(0), 0) %
    RESPONSES.length;

  return RESPONSES[idx](turn.query, shown, total, folderPart);
}

export function ChatTurn({
  turn,
  folderId,
  folderImageCount,
  onLoadMore,
  onSelectImage,
}: ChatTurnProps) {
  const hasMore = turn.results.length < turn.total && !turn.error;
  const showSkeleton = turn.loading && turn.results.length === 0;
  const showResponse = !showSkeleton;
  const [downloading, setDownloading] = useState(false);
  const [downloadConfirmOpen, setDownloadConfirmOpen] = useState(false);

  const handleDownloadAll = async () => {
    setDownloading(true);
    try {
      let allResults = [...turn.results];
      let offset = turn.results.length;
      while (offset < turn.total) {
        const data = await api.searchImages(folderId, turn.query, 100, offset);
        allResults = [...allResults, ...data.results];
        offset += data.results.length;
        if (data.results.length === 0) break;
      }
      await downloadAsZip(allResults, `${turn.query}.zip`);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="flex flex-col gap-3 animate-in fade-in-0 slide-in-from-bottom-3 duration-300">
      {/* Query bubble — right aligned */}
      <div className="flex justify-end">
        <div className="max-w-[75%] rounded-2xl bg-primary px-4 py-2.5 text-sm text-primary-foreground shadow-sm">
          {turn.query}
        </div>
      </div>

      {/* Response text */}
      {showResponse && (
        <p className="flex items-start gap-2 text-sm text-muted-foreground">
          <span className="mt-0.5 h-2 w-2 shrink-0 rounded-full bg-primary/30" />
          {buildResponseText(turn, folderImageCount)}
        </p>
      )}

      {/* Skeleton grid */}
      {showSkeleton && (
        <div className="columns-2 gap-3 sm:columns-3 md:columns-4 lg:columns-5">
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="mb-3 break-inside-avoid">
              <Skeleton
                className="w-full rounded-lg"
                style={{ height: `${140 + (i % 3) * 60}px` }}
              />
            </div>
          ))}
        </div>
      )}

      {/* Results grid */}
      {turn.results.length > 0 && (
        <MasonryGrid items={turn.results} onSelect={onSelectImage} />
      )}

      {/* Action row */}
      {turn.results.length > 0 && (
        <div className="flex items-center gap-3 pt-0.5">
          {hasMore && (
            <button
              onClick={onLoadMore}
              disabled={turn.loading}
              className="rounded-full border border-border/60 px-3 py-1 text-xs text-muted-foreground transition-all hover:border-border hover:bg-accent hover:text-accent-foreground disabled:opacity-50"
            >
              {turn.loading
                ? "Loading…"
                : `View ${turn.total - turn.results.length} more`}
            </button>
          )}
          <button
            onClick={() => setDownloadConfirmOpen(true)}
            disabled={downloading}
            className="flex items-center gap-1.5 rounded-full border border-border/60 px-3 py-1 text-xs text-muted-foreground transition-all hover:border-border hover:bg-accent hover:text-accent-foreground disabled:cursor-not-allowed disabled:opacity-50"
          >
            {downloading && (
              <svg className="h-3 w-3 animate-spin" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
            )}
            Download all
          </button>
        </div>
      )}

      <Dialog open={downloadConfirmOpen} onOpenChange={setDownloadConfirmOpen}>
        <DialogContent showCloseButton={false}>
          <DialogHeader>
            <DialogTitle>Downloading compressed images</DialogTitle>
            <DialogDescription>
              These are compressed previews. To download the original full-quality file,
              click any image and select <strong>Download original</strong> from the side panel.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDownloadConfirmOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => { setDownloadConfirmOpen(false); handleDownloadAll(); }}>
              Download compressed
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
