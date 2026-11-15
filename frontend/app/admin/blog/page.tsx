import { auth } from "@clerk/nextjs/server"
import { redirect } from "next/navigation"
import BlogPostForm from "./BlogPostForm"

export default async function AdminBlogPage() {
  const { userId } = await auth()
  if (!userId || userId !== process.env.ADMIN_USER_ID) redirect("/")
  return (
    <main className="mx-auto max-w-2xl px-6 py-16">
      <h1 className="mb-8 text-2xl font-bold tracking-tight">New Blog Post</h1>
      <BlogPostForm />
    </main>
  )
}
