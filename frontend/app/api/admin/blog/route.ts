import { auth } from "@clerk/nextjs/server"
import { NextRequest, NextResponse } from "next/server"
import fs from "fs"
import path from "path"

export async function POST(req: NextRequest) {
  const { userId } = await auth()
  if (!userId || userId !== process.env.ADMIN_USER_ID) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 })
  }

  const body = await req.json()
  const { title, slug, description, targetKeyword, publishedAt, content } = body

  if (!title || !slug || !description || !content) {
    return NextResponse.json({ error: "Missing required fields" }, { status: 400 })
  }

  const safeSlug = String(slug).replace(/[^a-z0-9-]/g, "")
  if (!safeSlug) {
    return NextResponse.json({ error: "Invalid slug" }, { status: 400 })
  }

  const blogDir = path.join(process.cwd(), "content/blog")
  const filePath = path.join(blogDir, `${safeSlug}.mdx`)

  if (fs.existsSync(filePath)) {
    return NextResponse.json({ error: "A post with this slug already exists" }, { status: 400 })
  }

  fs.mkdirSync(blogDir, { recursive: true })

  const mdx = `---
title: "${String(title).replace(/"/g, '\\"')}"
description: "${String(description).replace(/"/g, '\\"')}"
publishedAt: "${String(publishedAt ?? new Date().toISOString().split("T")[0])}"
slug: "${safeSlug}"
targetKeyword: "${String(targetKeyword ?? "").replace(/"/g, '\\"')}"
---

${content}`

  fs.writeFileSync(filePath, mdx, "utf-8")
  return NextResponse.json({ success: true, slug: safeSlug })
}
