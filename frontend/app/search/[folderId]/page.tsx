"use client";

import { useEffect, useRef, useState, use, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { useUser } from "@clerk/nextjs";
import { ImageIcon } from "lucide-react";
import { Navbar } from "@/components/layout/navbar";
import { ChatTurn } from "@/components/search/chat-turn";
import { ChatInputBar } from "@/components/search/chat-input-bar";
import { ImageSidePanel } from "@/components/search/image-side-panel";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { useChatSearch } from "@/hooks/use-chat-search";
import { api } from "@/lib/api";
import type { SearchResultItem, FolderRead } from "@/types/api";

interface SearchPageProps {
  params: Promise<{ folderId: string }>;
}

// Navbar is h-14 = 56px. Input bar inner height = py-3 (24px) + h-9 (36px) = 60px.
// To center the input in the content area below the navbar:
//   content center from bottom = (100dvh - 56px) / 2 = 50dvh - 28px
//   input center from bottom at rest = 8px + 30px = 38px
//   required bottom = (50dvh - 28px) - 30px = 50dvh - 58px
const CENTERED_BOTTOM = "calc(50dvh - 58px)";
const DOCKED_BOTTOM = "0px";

function SearchContent({ folderId }: { folderId: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get("q") ?? "";
  const { isSignedIn } = useUser();

  const [folder, setFolder] = useState<FolderRead | null>(null);
  const [inputValue, setInputValue] = useState("");
  const [selected, setSelected] = useState<SearchResultItem | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const didInitRef = useRef(false);

  const { turns, submitQuery, loadMoreTurn, isAnyLoading, clearTurns, folderGone } =
    useChatSearch(folderId, sessionId);

  const isEmpty = turns.length === 0;

  // Load folder metadata
  useEffect(() => {
    api.listFolders().then((folders) => {
      const match = folders.find((f) => f.id === folderId);
      if (match) setFolder(match);
    });
  }, [folderId]);

  // Load or create chat session and replay previous queries
  useEffect(() => {
    if (!isSignedIn) return;
    let cancelled = false;

    api.getOrCreateSession(folderId).then((session) => {
      if (cancelled) return undefined;
      setSessionId(session.id);
      return api.getSession(session.id);
    }).then((full) => {
      if (!full || cancelled) return;
      // If there's a fresh URL query, don't replay — user is starting a new search
      if (initialQuery) return;
      // Replay stored queries in chronological order (deduped, first occurrence)
      const seen = new Set<string>();
      const queries: string[] = [];
      for (const msg of [...full.messages].sort(
        (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
      )) {
        if (msg.role === "user" && !seen.has(msg.content)) {
          seen.add(msg.content);
          queries.push(msg.content);
        }
      }
      // submitQuery here uses the closure's version (sessionId still null at this
      // point in the promise chain), so replayed queries won't be double-saved to DB
      for (const q of queries) {
        submitQuery(q);
      }
    }).catch(() => {});

    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isSignedIn, folderId]);

  // Run initial query from URL (once, StrictMode-safe)
  useEffect(() => {
    if (didInitRef.current) return;
    didInitRef.current = true;
    if (initialQuery) submitQuery(initialQuery);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Auto-scroll to bottom when a new turn is added
  useEffect(() => {
    if (turns.length === 0) return;
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns.length]);

  const handleSubmit = (query?: string) => {
    const q = (query ?? inputValue).trim();
    if (!q) return;
    setInputValue("");
    router.replace(`/search/${folderId}?q=${encodeURIComponent(q)}`, {
      scroll: false,
    });
    submitQuery(q);
    setSelected(null);
  };

  const handleClearHistory = async () => {
    if (!sessionId) return;
    try {
      await api.clearSessionHistory(sessionId);
      clearTurns();
      router.replace(`/search/${folderId}`, { scroll: false });
    } catch (err) {
      console.error("Failed to clear session history:", err);
    }
  };

  return (
    <div className="flex h-dvh flex-col">
      <Navbar />

      {/* Scrollable chat area — only rendered when there are turns */}
      <main className="flex flex-1 flex-col overflow-y-auto pb-20">
        {!isEmpty && (
          <div className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 py-6">
            {turns.map((turn) => (
              <ChatTurn
                key={turn.id}
                turn={turn}
                folderId={folderId}
                folderImageCount={folder?.image_count ?? null}
                onLoadMore={() => loadMoreTurn(turn.id)}
                onSelectImage={setSelected}
              />
            ))}
            <div ref={chatEndRef} />
          </div>
        )}
      </main>

      {/*
        Fixed container holds the icon+hint (empty state) and input bar together
        so they move as one unit — no overlap possible.
      */}
      <div
        className="fixed left-0 right-0 z-40 transition-[bottom] duration-500 ease-in-out"
        style={{ bottom: isEmpty ? CENTERED_BOTTOM : DOCKED_BOTTOM }}
      >
        {isEmpty && (
          <div className="flex flex-col items-center gap-3 px-4 pb-4 text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-border/50 bg-muted/60 shadow-sm">
              <ImageIcon className="h-6 w-6 text-muted-foreground/60" />
            </div>
            <div className="flex flex-col gap-1">
              <p className="text-sm font-medium text-foreground/80">
                {folder ? (
                  <>
                    Searching{" "}
                    <span className="font-semibold text-foreground">
                      {folder.name}
                    </span>
                  </>
                ) : (
                  "Describe any photo in this Drive folder"
                )}
              </p>
              <p className="text-xs text-muted-foreground">
                {folder ? "Type a query below to find matching photos" : "Paste a Drive folder link to get started"}
              </p>
            </div>
            {!isSignedIn && (
              <p className="text-xs text-muted-foreground/70">
                <span className="font-medium text-foreground/80">Sign in</span>{" "}
                to save search history · Free accounts can add up to 5 folders
              </p>
            )}
          </div>
        )}
        <div
          className="transition-[border-color,background-color,backdrop-filter] duration-300"
          style={{
            borderTop: isEmpty ? "1px solid transparent" : "1px solid hsl(var(--border) / 0.4)",
            backgroundColor: isEmpty ? "transparent" : "hsl(var(--background) / 0.9)",
            backdropFilter: isEmpty ? "none" : "blur(8px)",
          }}
        >
          <ChatInputBar
            value={inputValue}
            onChange={setInputValue}
            onSubmit={() => handleSubmit()}
            onChangeFolderLink={() => router.push("/dashboard")}
            loading={isAnyLoading}
            hasHistory={turns.length > 0 && !!sessionId}
            onClearHistory={handleClearHistory}
          />
        </div>
      </div>

      {/* Image detail side panel */}
      <ImageSidePanel item={selected} onClose={() => setSelected(null)} />

      {/* Folder-gone modal — shown when a 404 is returned mid-search */}
      <Dialog open={folderGone}>
        <DialogContent showCloseButton={false}>
          <DialogHeader>
            <DialogTitle>Folder no longer available</DialogTitle>
            <DialogDescription>
              This folder was removed while you were searching. To continue,
              re-add the folder from the dashboard. Sign in to keep your
              folders synced to your account.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button onClick={() => router.push("/")}>Back to home</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function SearchPage({ params }: SearchPageProps) {
  const { folderId } = use(params);
  return (
    <Suspense>
      <SearchContent folderId={folderId} />
    </Suspense>
  );
}
