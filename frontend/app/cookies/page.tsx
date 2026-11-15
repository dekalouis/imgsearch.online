import fs from "fs"
import path from "path"
import Link from "next/link"
import { MDXRemote } from "next-mdx-remote/rsc"
import remarkGfm from "remark-gfm"
import { Children, isValidElement, type ReactNode, type ReactElement } from "react"

function kids(node: ReactNode): ReactElement[] {
  return Children.toArray(node).filter(isValidElement) as ReactElement[]
}

function LegalTable({ children }: { children?: ReactNode }) {
  const sections = kids(children)
  const thead = sections.find((c) => c.type === "thead")
  const tbody = sections.find((c) => c.type === "tbody")

  if (!thead || !tbody) return <table>{children}</table>

  const headerRow = kids((thead.props as { children: ReactNode }).children)[0]
  const headers = headerRow
    ? kids((headerRow.props as { children: ReactNode }).children).map((th) => {
        const txt = (th.props as { children: ReactNode }).children
        return typeof txt === "string" ? txt : ""
      })
    : []

  const rows = kids((tbody.props as { children: ReactNode }).children)

  return (
    <div className="my-4 space-y-6">
      {rows.map((tr, rowIdx) => {
        const cells = kids((tr.props as { children: ReactNode }).children)
        return (
          <dl key={rowIdx} className="grid gap-y-2">
            {cells.map((td, cellIdx) => (
              <div key={cellIdx} className="grid grid-cols-[120px_1fr] gap-x-4 text-sm">
                <dt className="font-semibold text-right text-muted-foreground">
                  {headers[cellIdx]}:
                </dt>
                <dd className="m-0">
                  {(td.props as { children: ReactNode }).children}
                </dd>
              </div>
            ))}
          </dl>
        )
      })}
    </div>
  )
}

export const metadata = {
  title: "Cookie Policy — imgsearch.online",
}

export default async function CookiesPage() {
  const raw = fs.readFileSync(
    path.join(process.cwd(), "content/legal/cookie-policy.mdx"),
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
          <MDXRemote
            source={content}
            options={{ mdxOptions: { remarkPlugins: [remarkGfm] } }}
            components={{ table: LegalTable }}
          />
        </article>
      </div>
    </div>
  )
}
