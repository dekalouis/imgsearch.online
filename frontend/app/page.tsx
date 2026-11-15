import type { Metadata } from "next";
import { HomeClient } from "@/components/landing/home-client";

export const metadata: Metadata = {
  title: "imgsearch — Search Google Drive photos by describing them",
  description:
    "Can't find that photo in Google Drive? Paste a folder link and search in plain language — no tags, no scrolling. AI finds it for you.",
  alternates: {
    canonical: "https://imgsearch.online",
  },
  openGraph: {
    title: "Find any photo in Google Drive — just describe it",
    description:
      "Paste a folder link, AI indexes your images, search in plain language. No tags, no filename needed.",
    url: "https://imgsearch.online",
  },
};

export default function Page() {
  return <HomeClient />;
}
