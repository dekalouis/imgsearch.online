"use client";

import { useState } from "react";
import { toast } from "sonner";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { FolderCreated } from "@/types/api";

interface AddFolderModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onAdded: (folder: FolderCreated) => void;
  defaultUrl?: string;
}

function isDriveUrl(url: string) {
  return /drive\.google\.com\/drive(\/u\/\d+)?\/folders\//.test(url);
}

export function AddFolderModal({
  open,
  onOpenChange,
  onAdded,
  defaultUrl = "",
}: AddFolderModalProps) {
  const [url, setUrl] = useState(defaultUrl);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    const trimmed = url.trim();
    if (!trimmed) return;
    if (!isDriveUrl(trimmed)) {
      toast.error("Please paste a valid Google Drive folder URL.");
      return;
    }
    setLoading(true);
    try {
      const folder = await api.createFolder(trimmed);
      onAdded(folder);
      onOpenChange(false);
      setUrl("");
      toast.success(`"${folder.name}" added — scanning your photos.`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to add folder");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Add a photo folder</DialogTitle>
          <DialogDescription>
            Paste a Google Drive folder URL. We&apos;ll scan your photos so you can search them.
          </DialogDescription>
        </DialogHeader>

        <div className="py-2">
          <Input
            placeholder="https://drive.google.com/drive/folders/..."
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !loading && handleSubmit()}
            autoFocus
          />
        </div>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={loading}
          >
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={loading || !url.trim()}>
            {loading ? "Adding…" : "Add folder"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
