"use client";

import Image from "next/image";
import { ExternalLink, Copy, X, Download } from "lucide-react";
import { toast } from "sonner";
import {
  Sheet,
  SheetContent,
  SheetTitle,
} from "@/components/ui/sheet";
import { Button, buttonVariants } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import type { SearchResultItem } from "@/types/api";

const R2_URL = process.env.NEXT_PUBLIC_R2_PUBLIC_URL ?? "";

function formatBytes(bytes: number): string {
  if (bytes === 0) return "—";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

interface ImageSidePanelProps {
  item: SearchResultItem | null;
  onClose: () => void;
}

export function ImageSidePanel({ item, onClose }: ImageSidePanelProps) {
  const copyLink = async () => {
    await navigator.clipboard.writeText(window.location.href);
    toast.success("Link copied");
  };

  return (
    <Sheet open={!!item} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="w-105 p-0 sm:max-w-105" showCloseButton={false}>
        {item && (
          <ScrollArea className="h-full">
            <div className="flex flex-col">
              {/* Header */}
              <div className="flex items-center justify-between px-4 pt-4 pb-2">
                <SheetTitle className="text-sm font-medium truncate max-w-[320px] p-0">
                  {item.filename}
                </SheetTitle>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  className="shrink-0 ml-2"
                  onClick={onClose}
                >
                  <X className="h-4 w-4" />
                </Button>
              </div>

              {/* Preview image */}
              <div className="relative bg-muted">
                <Image
                  src={`${R2_URL}/${item.preview_r2_key}`}
                  alt={item.filename}
                  width={1024}
                  height={768}
                  className="h-auto w-full object-contain"
                  unoptimized
                />
              </div>

              <div className="flex flex-col gap-4 p-4">
                {/* Dev: score */}
                {process.env.NODE_ENV === "development" && (
                  <div className="rounded-md bg-muted px-3 py-2 text-xs text-muted-foreground font-mono">
                    similarity score: {item.score}
                  </div>
                )}

                {/* Metadata */}
                {(item.width > 0 || item.file_size > 0) && (
                  <div className="text-xs text-muted-foreground space-y-1">
                    {item.width > 0 && item.height > 0 && (
                      <p>{item.width} × {item.height}</p>
                    )}
                    {item.file_size > 0 && (
                      <p>{formatBytes(item.file_size)}</p>
                    )}
                  </div>
                )}

                <Separator />

                {/* Actions */}
                <div className="flex flex-col gap-2">
                  <a
                    href={`https://drive.google.com/file/d/${item.drive_file_id}/view`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={cn(
                      buttonVariants({ variant: "outline", size: "sm" }),
                      "justify-start gap-1.5"
                    )}
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Open in Google Drive
                  </a>
                  <a
                    href={`https://drive.google.com/uc?export=download&id=${item.drive_file_id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={cn(
                      buttonVariants({ variant: "outline", size: "sm" }),
                      "justify-start gap-1.5"
                    )}
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download original
                  </a>
                  <Button
                    variant="outline"
                    size="sm"
                    className="gap-1.5 justify-start"
                    onClick={copyLink}
                  >
                    <Copy className="h-3.5 w-3.5" />
                    Copy link
                  </Button>
                </div>
              </div>
            </div>
          </ScrollArea>
        )}
      </SheetContent>
    </Sheet>
  );
}
