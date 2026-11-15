import type { Metadata } from "next"
import { notFound } from "next/navigation"
import { MDXRemote } from "next-mdx-remote/rsc"
import Link from "next/link"
import { Navbar } from "@/components/layout/navbar"
import { getAllPosts, getPost } from "@/lib/blog"
import { ArrowLeft } from "lucide-react"

export async function generateStaticParams() {
  return getAllPosts().map((post) => ({ slug: post.slug }))
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>
}): Promise<Metadata> {
  const { slug } = await params
  const post = getPost(slug)
  if (!post) return {}
  const url = `https://imgsearch.online/blog/${slug}`
  return {
    title: `${post.title} — imgsearch.online`,
    description: post.description,
    alternates: { canonical: url },
    openGraph: {
      title: post.title,
      description: post.description,
      type: "article",
      publishedTime: post.publishedAt,
      url,
    },
  }
}

function readingTime(content: string): number {
  return Math.max(1, Math.ceil(content.split(/\s+/).length / 200))
}

export default async function BlogPostPage({
  params,
}: {
  params: Promise<{ slug: string }>
}) {
  const { slug } = await params
  const post = getPost(slug)
  if (!post) notFound()

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: post.title,
    description: post.description,
    datePublished: post.publishedAt,
    author: { "@type": "Organization", name: "imgsearch.online" },
    publisher: {
      "@type": "Organization",
      name: "imgsearch.online",
      url: "https://imgsearch.online",
    },
  }

  return (
    <>
      <Navbar />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />

      <main className="mx-auto max-w-2xl px-6 py-12">
        {/* Back link */}
        <Link
          href="/blog"
          className="mb-10 inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-3 w-3" />
          All posts
        </Link>

        {/* Post header */}
        <header className="mb-10 border-b border-border/40 pb-8">
          <div className="mb-4 flex items-center gap-3 text-xs text-muted-foreground">
            <time>
              {new Date(post.publishedAt).toLocaleDateString("en-US", {
                year: "numeric",
                month: "long",
                day: "numeric",
              })}
            </time>
            <span className="text-border">·</span>
            <span>{readingTime(post.content)} min read</span>
          </div>
          <h1 className="text-3xl font-bold tracking-tight leading-tight sm:text-4xl">
            {post.title}
          </h1>
          {post.description && (
            <p className="mt-4 text-base leading-relaxed text-muted-foreground">
              {post.description}
            </p>
          )}
        </header>

        {/* Article body */}
        <article className="prose-sm text-foreground/90 leading-relaxed
          [&_h2]:mt-10 [&_h2]:mb-4 [&_h2]:text-xl [&_h2]:font-bold [&_h2]:tracking-tight [&_h2]:text-foreground
          [&_h3]:mt-8 [&_h3]:mb-3 [&_h3]:text-base [&_h3]:font-semibold [&_h3]:text-foreground
          [&_p]:mb-5 [&_p]:text-[0.9375rem] [&_p]:leading-7
          [&_ul]:mb-5 [&_ul]:list-disc [&_ul]:pl-5 [&_li]:mb-1.5 [&_li]:text-[0.9375rem] [&_li]:leading-7
          [&_ol]:mb-5 [&_ol]:list-decimal [&_ol]:pl-5
          [&_a]:text-warm [&_a]:underline [&_a]:decoration-warm/40 [&_a]:underline-offset-2 [&_a:hover]:decoration-warm
          [&_strong]:font-semibold [&_strong]:text-foreground
          [&_blockquote]:border-l-2 [&_blockquote]:border-warm/40 [&_blockquote]:pl-4 [&_blockquote]:text-muted-foreground [&_blockquote]:italic
          [&_pre]:overflow-x-auto [&_pre]:rounded-lg [&_pre]:border [&_pre]:border-border [&_pre]:bg-muted [&_pre]:p-4 [&_pre]:text-sm
          [&_code]:rounded [&_code]:border [&_code]:border-border/60 [&_code]:bg-muted [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:text-[0.8125rem]
          [&_hr]:my-8 [&_hr]:border-border/40
        ">
          <MDXRemote source={post.content} />
        </article>

        {/* CTA */}
        <div className="mt-14 rounded-xl border border-warm/25 bg-warm/5 p-6">
          <p className="mb-1 text-sm font-semibold">Want to try it yourself?</p>
          <p className="mb-4 text-sm text-muted-foreground">
            Paste any public Google Drive folder and search your photos by describing them. No account needed.
          </p>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-85"
          >
            Try imgsearch free
            <span aria-hidden>→</span>
          </Link>
        </div>
      </main>

      <footer className="mt-12 border-t border-border/40">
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
