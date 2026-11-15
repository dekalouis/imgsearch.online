import type { Metadata } from "next"
import Link from "next/link"
import { Navbar } from "@/components/layout/navbar"
import { getAllPosts } from "@/lib/blog"
import { ArrowRight } from "lucide-react"

export const metadata: Metadata = {
  title: "Blog — imgsearch.online",
  description: "Tips and guides for searching and organizing Google Drive photos using AI.",
}

function readingTime(content?: string): number {
  if (!content) return 3
  return Math.max(1, Math.ceil(content.split(/\s+/).length / 200))
}

export default function BlogPage() {
  const posts = getAllPosts()

  return (
    <>
      <Navbar />
      <main className="mx-auto max-w-3xl px-6 py-16">
        {/* Header */}
        <div className="mb-14">
          <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-warm">
            Blog
          </p>
          <h1 className="mb-3 text-3xl font-bold tracking-tight sm:text-4xl">
            Tips, guides, and updates
          </h1>
          <p className="text-base text-muted-foreground">
            Practical guides for finding and organizing photos in Google Drive.
          </p>
        </div>

        {/* Post list */}
        {posts.length === 0 ? (
          <p className="text-sm text-muted-foreground">No posts yet — check back soon.</p>
        ) : (
          <div className="flex flex-col gap-4">
            {posts.map((post) => (
              <Link
                key={post.slug}
                href={`/blog/${post.slug}`}
                className="group flex flex-col gap-2 rounded-xl border border-border/60 bg-card p-6 transition-colors hover:border-warm/40 hover:bg-warm/[0.02]"
              >
                <div className="flex items-center gap-3">
                  <time className="text-xs text-muted-foreground">
                    {new Date(post.publishedAt).toLocaleDateString("en-US", {
                      year: "numeric",
                      month: "long",
                      day: "numeric",
                    })}
                  </time>
                  <span className="text-xs text-muted-foreground/40">·</span>
                  <span className="text-xs text-muted-foreground">
                    {readingTime()} min read
                  </span>
                </div>
                <h2 className="text-lg font-semibold tracking-tight transition-colors group-hover:text-warm">
                  {post.title}
                </h2>
                <p className="text-sm leading-relaxed text-muted-foreground">
                  {post.description}
                </p>
                <span className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-warm opacity-0 transition-opacity group-hover:opacity-100">
                  Read more <ArrowRight className="h-3 w-3" />
                </span>
              </Link>
            ))}
          </div>
        )}
      </main>

      <footer className="border-t border-border/40">
        <div className="mx-auto flex h-12 max-w-6xl items-center justify-between px-4">
          <span className="text-xs text-muted-foreground">&copy; 2026 imgsearch.online</span>
          <nav className="flex items-center gap-5">
            <Link href="/privacy" className="text-xs text-muted-foreground transition-colors hover:text-foreground">Privacy</Link>
            <Link href="/terms" className="text-xs text-muted-foreground transition-colors hover:text-foreground">Terms</Link>
          </nav>
        </div>
      </footer>
    </>
  )
}
