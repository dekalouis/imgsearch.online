"use client"

import { useState } from "react"

function toSlug(title: string): string {
  return title
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, "")
    .trim()
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-")
}

export default function BlogPostForm() {
  const [title, setTitle] = useState("")
  const [slug, setSlug] = useState("")
  const [slugTouched, setSlugTouched] = useState(false)
  const [description, setDescription] = useState("")
  const [targetKeyword, setTargetKeyword] = useState("")
  const [publishedAt, setPublishedAt] = useState(
    new Date().toISOString().split("T")[0]
  )
  const [content, setContent] = useState("")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [result, setResult] = useState<{ slug: string; mdx: string } | null>(null)
  const [copied, setCopied] = useState(false)

  function handleTitleChange(val: string) {
    setTitle(val)
    if (!slugTouched) setSlug(toSlug(val))
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError("")
    if (!title || !slug || !description || !content) {
      setError("Title, slug, description, and content are required.")
      return
    }
    setLoading(true)
    try {
      const res = await fetch("/api/admin/blog", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, slug, description, targetKeyword, publishedAt, content }),
      })
      const data = await res.json()
      if (!res.ok) {
        setError(data.error ?? "Something went wrong.")
      } else {
        const mdx = `---\ntitle: "${title}"\ndescription: "${description}"\npublishedAt: "${publishedAt}"\nslug: "${data.slug}"\ntargetKeyword: "${targetKeyword}"\n---\n\n${content}`
        setResult({ slug: data.slug, mdx })
      }
    } catch {
      setError("Network error — please try again.")
    } finally {
      setLoading(false)
    }
  }

  function handleCopy() {
    if (!result) return
    navigator.clipboard.writeText(result.mdx)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  function handleReset() {
    setResult(null)
    setTitle("")
    setSlug("")
    setSlugTouched(false)
    setDescription("")
    setTargetKeyword("")
    setContent("")
  }

  if (result) {
    return (
      <div className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Post saved as{" "}
          <code className="rounded bg-muted px-1 py-0.5 text-xs">{result.slug}.mdx</code>
        </p>
        <div className="relative">
          <pre className="overflow-x-auto rounded-lg bg-muted p-4 text-xs leading-relaxed whitespace-pre-wrap">
            {result.mdx}
          </pre>
          <button
            onClick={handleCopy}
            className="absolute right-2 top-2 rounded bg-background px-2 py-1 text-xs font-medium border border-border/60 hover:bg-muted transition-colors"
          >
            {copied ? "Copied!" : "Copy"}
          </button>
        </div>
        <button
          onClick={handleReset}
          className="text-sm text-primary underline underline-offset-2"
        >
          Write another post
        </button>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="space-y-1">
        <label className="text-sm font-medium">Title</label>
        <input
          value={title}
          onChange={(e) => handleTitleChange(e.target.value)}
          className="w-full rounded-lg border border-border/60 bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
          placeholder="How to Search Images in Google Drive by Content"
        />
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium">Slug</label>
        <input
          value={slug}
          onChange={(e) => { setSlug(e.target.value); setSlugTouched(true) }}
          className="w-full rounded-lg border border-border/60 bg-background px-3 py-2 font-mono text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
          placeholder="how-to-search-images-in-google-drive"
        />
      </div>
      <div className="space-y-1">
        <label className="flex items-center justify-between text-sm font-medium">
          Description
          <span className={`text-xs ${description.length > 160 ? "text-red-500" : "text-muted-foreground"}`}>
            {description.length}/160
          </span>
        </label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          rows={3}
          className="w-full rounded-lg border border-border/60 bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
          placeholder="One or two sentences for search engines and social sharing."
        />
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium">Target Keyword</label>
        <input
          value={targetKeyword}
          onChange={(e) => setTargetKeyword(e.target.value)}
          className="w-full rounded-lg border border-border/60 bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
          placeholder="google drive image search content"
        />
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium">Published Date</label>
        <input
          type="date"
          value={publishedAt}
          onChange={(e) => setPublishedAt(e.target.value)}
          className="w-full rounded-lg border border-border/60 bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
        />
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium">Content (MDX / Markdown)</label>
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          rows={20}
          className="w-full rounded-lg border border-border/60 bg-background px-3 py-2 font-mono text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
          placeholder="Write your post content in Markdown..."
        />
      </div>
      {error && <p className="text-sm text-red-500">{error}</p>}
      <button
        type="submit"
        disabled={loading}
        className="rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50 transition-opacity"
      >
        {loading ? "Saving..." : "Publish Post"}
      </button>
    </form>
  )
}
