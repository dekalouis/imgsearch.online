"use client";

import { useEffect, useRef, useCallback } from "react";
import { api } from "@/lib/api";
import type { FolderStatusResponse } from "@/types/api";

function getInterval(elapsedMs: number): number {
  if (elapsedMs < 30_000) return 1_000;
  if (elapsedMs < 120_000) return 3_000;
  return 10_000;
}

export function useFolderPoll(
  folderId: string,
  active: boolean,
  onUpdate: (status: FolderStatusResponse) => void
) {
  const startRef = useRef<number | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeRef = useRef(active);
  const onUpdateRef = useRef(onUpdate);

  useEffect(() => { activeRef.current = active; }, [active]);
  useEffect(() => { onUpdateRef.current = onUpdate; }, [onUpdate]);

  const poll = useCallback(async () => {
    if (!activeRef.current) return;

    try {
      const status = await api.getFolderStatus(folderId);
      onUpdateRef.current(status);

      if (status.status === "ready" || status.status === "error") return;
    } catch {
      // transient error — keep polling
    }

    if (!startRef.current) startRef.current = Date.now();
    const elapsed = Date.now() - startRef.current;
    const interval = getInterval(elapsed);

    timerRef.current = setTimeout(poll, interval);
  }, [folderId]);

  useEffect(() => {
    if (!active) {
      if (timerRef.current) clearTimeout(timerRef.current);
      return;
    }
    startRef.current = Date.now();
    poll();

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [active, poll]);
}
