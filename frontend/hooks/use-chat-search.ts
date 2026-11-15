"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import { api, ApiError } from "@/lib/api";
import type { SearchResultItem } from "@/types/api";

const PAGE_SIZE = 20;

export interface ChatTurn {
  id: string;
  query: string;
  results: SearchResultItem[];
  total: number;
  offset: number;
  loading: boolean;
  error: string | null;
}

export function useChatSearch(folderId: string, sessionId: string | null = null) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [folderGone, setFolderGone] = useState(false);
  const turnsRef = useRef<ChatTurn[]>([]);

  useEffect(() => {
    turnsRef.current = turns;
  }, [turns]);

  const submitQuery = useCallback(
    async (query: string) => {
      const q = query.trim();
      if (!q) return;

      const id = crypto.randomUUID();
      const newTurn: ChatTurn = {
        id,
        query: q,
        results: [],
        total: 0,
        offset: 0,
        loading: true,
        error: null,
      };

      setTurns((prev) => [...prev, newTurn]);

      try {
        const data = await api.searchImages(folderId, q, PAGE_SIZE, 0);
        setTurns((prev) =>
          prev.map((t) =>
            t.id === id
              ? {
                  ...t,
                  results: data.results,
                  total: data.total,
                  offset: data.results.length,
                  loading: false,
                }
              : t
          )
        );
        if (sessionId) {
          api.addSessionMessage(sessionId, "user", q).catch(() => {});
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setFolderGone(true);
          setTurns((prev) => prev.filter((t) => t.id !== id));
          return;
        }
        setTurns((prev) =>
          prev.map((t) =>
            t.id === id
              ? {
                  ...t,
                  error: err instanceof Error ? err.message : "Request failed",
                  loading: false,
                }
              : t
          )
        );
      }
    },
    [folderId, sessionId]
  );

  const loadMoreTurn = useCallback(
    async (turnId: string) => {
      const turn = turnsRef.current.find((t) => t.id === turnId);
      if (!turn || turn.loading || turn.results.length >= turn.total) return;

      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? { ...t, loading: true } : t))
      );

      try {
        const data = await api.searchImages(
          folderId,
          turn.query,
          PAGE_SIZE,
          turn.offset
        );
        setTurns((prev) =>
          prev.map((t) =>
            t.id === turnId
              ? {
                  ...t,
                  results: [...t.results, ...data.results],
                  total: data.total,
                  offset: t.offset + data.results.length,
                  loading: false,
                }
              : t
          )
        );
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setFolderGone(true);
          return;
        }
        setTurns((prev) =>
          prev.map((t) =>
            t.id === turnId ? { ...t, loading: false } : t
          )
        );
      }
    },
    [folderId]
  );

  const clearTurns = useCallback(() => {
    setTurns([]);
    turnsRef.current = [];
  }, []);

  const isAnyLoading = turns.some((t) => t.loading);

  return { turns, submitQuery, loadMoreTurn, isAnyLoading, clearTurns, folderGone };
}
