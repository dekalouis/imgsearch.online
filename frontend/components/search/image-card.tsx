"use client";

import Image from "next/image";
import type { SearchResultItem } from "@/types/api";

const R2_URL = process.env.NEXT_PUBLIC_R2_PUBLIC_URL ?? "";

interface ImageCardProps {
  item: SearchResultItem;
  onClick: (item: SearchResultItem) => void;
}

export function ImageCard({ item, onClick }: ImageCardProps) {
  const src = `${R2_URL}/${item.thumbnail_r2_key}`;

  return (
    <button
      onClick={() => onClick(item)}
      className="group relative w-full cursor-pointer overflow-hidden rounded-xl bg-muted shadow-sm ring-1 ring-black/5 transition-all duration-200 hover:shadow-lg hover:ring-black/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring dark:ring-white/5 dark:hover:ring-white/10"
    >
      <Image
        src={src}
        alt={item.filename}
        width={400}
        height={300}
        className="h-auto w-full object-cover transition-transform duration-300 ease-out group-hover:scale-[1.04]"
        unoptimized
      />
      <div className="absolute inset-0 flex items-end bg-gradient-to-t from-black/60 via-black/10 to-transparent opacity-0 transition-opacity duration-200 group-hover:opacity-100">
        <p className="truncate px-2.5 pb-2.5 text-xs font-medium text-white/90">{item.filename}</p>
      </div>
      {process.env.NODE_ENV === "development" && (
        <span className="absolute right-1 top-1 rounded bg-black/60 px-1 py-0.5 text-[10px] text-white font-mono">
          {item.score.toFixed(3)}
        </span>
      )}
    </button>
  );
}
