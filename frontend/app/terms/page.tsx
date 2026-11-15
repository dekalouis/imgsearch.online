import fs from "fs"
import path from "path"
import Link from "next/link"
import { MDXRemote } from "next-mdx-remote/rsc"
import remarkGfm from "remark-gfm"

export const metadata = {
  title: "Terms of Service — imgsearch.online",
}

export default async function TermsPage() {
  const raw = fs.readFileSync(
    path.join(process.cwd(), "content/legal/terms-of-service.mdx"),
    "utf-8"
  )
  const content = raw.replace(/^---[\s\S]*?---\n/, "").trim()

  return (
    <div className="min-h-screen bg-background">
      <div className="max-w-3xl mx-auto px-6 py-12">
        <div className="mb-8">
          <Link
            href="/"
            className="text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            ← Back to Imgsearch
          </Link>
        </div>
        <article className="legal-content">
          <MDXRemote source={content} options={{ mdxOptions: { remarkPlugins: [remarkGfm] } }} />
        </article>
      </div>
    </div>
  )
}
