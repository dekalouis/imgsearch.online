"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";

const DEMOS = [
  {
    query: "sunset over mountains",
    count: 24,
    tiles: [
      { h: "h-28", gradient: "from-orange-400/40 via-red-500/20 to-amber-600/40" },
      { h: "h-20", gradient: "from-amber-500/35 via-orange-400/25 to-yellow-500/35" },
      { h: "h-32", gradient: "from-red-500/30 via-orange-600/20 to-pink-600/25" },
      { h: "h-24", gradient: "from-orange-600/35 via-amber-500/25 to-yellow-600/35" },
      { h: "h-20", gradient: "from-yellow-500/30 via-amber-400/20 to-orange-500/30" },
      { h: "h-28", gradient: "from-red-400/35 via-orange-500/25 to-amber-600/35" },
    ],
  },
  {
    query: "people laughing at a party",
    count: 18,
    tiles: [
      { h: "h-24", gradient: "from-violet-400/30 via-purple-500/20 to-indigo-500/30" },
      { h: "h-32", gradient: "from-pink-400/35 via-rose-500/25 to-fuchsia-500/30" },
      { h: "h-20", gradient: "from-indigo-400/30 via-violet-400/20 to-purple-500/30" },
      { h: "h-28", gradient: "from-rose-400/35 via-pink-500/25 to-red-400/30" },
      { h: "h-24", gradient: "from-purple-500/30 via-violet-400/20 to-indigo-400/30" },
      { h: "h-20", gradient: "from-fuchsia-400/30 via-pink-500/20 to-rose-500/30" },
    ],
  },
  {
    query: "white sandy beach turquoise water",
    count: 31,
    tiles: [
      { h: "h-28", gradient: "from-cyan-400/35 via-sky-400/25 to-teal-400/35" },
      { h: "h-20", gradient: "from-sky-400/30 via-blue-300/20 to-cyan-500/30" },
      { h: "h-32", gradient: "from-teal-400/35 via-emerald-400/20 to-cyan-500/35" },
      { h: "h-24", gradient: "from-blue-400/30 via-sky-300/25 to-cyan-400/30" },
      { h: "h-20", gradient: "from-cyan-500/35 via-teal-400/20 to-sky-400/35" },
      { h: "h-28", gradient: "from-sky-500/30 via-blue-400/20 to-indigo-400/25" },
    ],
  },
];

export function SearchDemo() {
  const [demoIndex, setDemoIndex] = useState(0);
  const [phase, setPhase] = useState<"typing" | "results" | "fading">("typing");
  const [typedText, setTypedText] = useState("");

  const demo = DEMOS[demoIndex];

  useEffect(() => {
    setPhase("typing");
    setTypedText("");

    const query = demo.query;
    let i = 0;
    const typeInterval = setInterval(() => {
      i++;
      setTypedText(query.slice(0, i));
      if (i >= query.length) {
        clearInterval(typeInterval);
        setTimeout(() => setPhase("results"), 400);
        setTimeout(() => setPhase("fading"), 4200);
        setTimeout(() => {
          setDemoIndex((prev) => (prev + 1) % DEMOS.length);
        }, 5000);
      }
    }, 38);

    return () => clearInterval(typeInterval);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [demoIndex]);

  return (
    <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-border/60 bg-background shadow-xl shadow-black/5">
      {/* Window chrome */}
      <div className="flex items-center gap-1.5 border-b border-border/40 bg-muted/30 px-4 py-2.5">
        <span className="h-2.5 w-2.5 rounded-full bg-red-400/60" />
        <span className="h-2.5 w-2.5 rounded-full bg-amber-400/60" />
        <span className="h-2.5 w-2.5 rounded-full bg-green-400/60" />
        <span className="ml-3 text-[11px] text-muted-foreground/50 font-medium">
          imgsearch.online — Search
        </span>
      </div>

      {/* Chat body — fixed height prevents layout shift when results appear */}
      <div className="flex flex-col gap-4 p-5 h-[420px] overflow-hidden">
        {/* User query bubble */}
        <div className="flex justify-end">
          <div className="max-w-[80%] rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground shadow-sm">
            {typedText}
            {phase === "typing" && (
              <span className="ml-0.5 inline-block h-3.5 w-0.5 animate-pulse bg-primary-foreground/70" />
            )}
          </div>
        </div>

        {/* AI response */}
        {(phase === "results" || phase === "fading") && (
          <>
            <p className="animate-in fade-in slide-in-from-bottom-2 fill-mode-both text-sm text-muted-foreground duration-400 delay-100">
              Found <span className="font-semibold text-foreground">{demo.count} photos</span> matching that description.
            </p>

            {/* Image grid */}
            <div className="grid grid-cols-3 gap-2">
              {demo.tiles.map((tile, i) => (
                <div
                  key={`${demoIndex}-${i}`}
                  style={{ animationDelay: `${200 + i * 80}ms` }}
                  className={`animate-in fade-in slide-in-from-bottom-2 fill-mode-both rounded-xl bg-gradient-to-br ${tile.gradient} bg-muted duration-300 ${tile.h} relative overflow-hidden`}
                >
                  <div className="absolute inset-0 bg-gradient-to-t from-black/10 to-transparent" />
                </div>
              ))}
            </div>

            <div
              style={{ animationDelay: "780ms" }}
              className="animate-in fade-in fill-mode-both flex items-center justify-between duration-300"
            >
              <span className="text-xs text-muted-foreground">
                Showing 6 of {demo.count} &middot; <span className="underline decoration-dotted cursor-pointer hover:text-foreground transition-colors">View all</span>
              </span>
              <span className="text-xs text-muted-foreground opacity-40">Download all</span>
            </div>
          </>
        )}

        {phase === "typing" && typedText.length === 0 && (
          <div className="flex items-center gap-2 text-sm text-muted-foreground/50">
            <div className="h-1.5 w-1.5 rounded-full bg-muted-foreground/30 animate-bounce" style={{ animationDelay: "0ms" }} />
            <div className="h-1.5 w-1.5 rounded-full bg-muted-foreground/30 animate-bounce" style={{ animationDelay: "150ms" }} />
            <div className="h-1.5 w-1.5 rounded-full bg-muted-foreground/30 animate-bounce" style={{ animationDelay: "300ms" }} />
          </div>
        )}
      </div>

      {/* Input bar */}
      <div className="flex items-center gap-2 border-t border-border/40 bg-muted/10 px-4 py-3">
        <div className="flex h-9 flex-1 items-center gap-2 rounded-lg border border-border/60 bg-background px-3">
          <Search className="h-3.5 w-3.5 text-muted-foreground/40 shrink-0" />
          <div className="h-3 w-20 rounded bg-muted-foreground/10" />
        </div>
        <div className="h-9 w-16 rounded-lg bg-primary/80 shrink-0" />
      </div>
    </div>
  );
}
