"use client";

import Masonry from "react-masonry-css";
import { ImageCard } from "./image-card";
import type { SearchResultItem } from "@/types/api";

const BREAKPOINTS = {
  default: 5,
  1280: 4,
  1024: 3,
  768: 2,
  480: 1,
};

interface MasonryGridProps {
  items: SearchResultItem[];
  onSelect: (item: SearchResultItem) => void;
}

export function MasonryGrid({ items, onSelect }: MasonryGridProps) {
  return (
    <Masonry
      breakpointCols={BREAKPOINTS}
      className="flex -ml-3 w-auto"
      columnClassName="pl-3 bg-clip-padding"
    >
      {items.map((item) => (
        <div key={item.id} className="mb-3">
          <ImageCard item={item} onClick={onSelect} />
        </div>
      ))}
    </Masonry>
  );
}
