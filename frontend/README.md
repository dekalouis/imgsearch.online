# imgsearch — Frontend

Next.js frontend for imgsearch.ai — semantic image search over Google Drive folders using CLIP embeddings.

## Stack

- **Next.js** (App Router, TypeScript)
- **Tailwind CSS v4** + **shadcn/ui** (Base UI variant — uses `@base-ui/react`, not Radix)
- **Clerk** — authentication (Google OAuth)
- **next-themes** — light/dark mode

## Getting Started

```bash
cp .env.local.example .env.local
# Fill in the required env vars (see below)

npm install
npm run dev
# → http://localhost:3000
```

Requires the FastAPI backend running at `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).

## Environment Variables

```bash
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
CLERK_SECRET_KEY=
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
NEXT_PUBLIC_CLERK_SIGN_UP_URL=/sign-up
NEXT_PUBLIC_CLERK_AFTER_SIGN_IN_URL=/dashboard
NEXT_PUBLIC_CLERK_AFTER_SIGN_UP_URL=/dashboard

NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_R2_PUBLIC_URL=https://<your-r2-bucket>.r2.dev
```

## Architecture Notes

### API Proxy

All backend calls are proxied through `app/api/proxy/[...path]/route.ts`. The browser never calls FastAPI directly — the Next.js route injects the Clerk JWT and forwards the request.

```
Browser → /api/proxy/folders → FastAPI /api/folders
```

### shadcn Base UI variant

This project uses shadcn/ui with **`@base-ui/react`** primitives (not Radix). Key difference:

- ❌ `<Button asChild><Link>text</Link></Button>` — causes TypeScript errors
- ✅ `<Trigger render={<Button />}>text</Trigger>` or `cn(buttonVariants())` on `<Link>`

### Key Files

| Path | Purpose |
|------|---------|
| `app/page.tsx` | Landing page |
| `app/dashboard/page.tsx` | Folder management dashboard |
| `app/search/[folderId]/page.tsx` | Chat-style search UI |
| `components/search/chat-turn.tsx` | One search turn (query + results + actions) |
| `components/search/chat-input-bar.tsx` | Fixed input bar with settings dropdown |
| `components/search/image-side-panel.tsx` | Image detail sheet |
| `hooks/use-chat-search.ts` | Turn-based search state machine |
| `hooks/use-folder-poll.ts` | Adaptive polling for indexing progress |
| `lib/api.ts` | Typed fetch wrappers for all backend endpoints |
| `types/api.ts` | TypeScript types mirroring backend Pydantic schemas |

## Pages

- **`/`** — Landing with CSS-animated search demo
- **`/dashboard`** — Folder list; Add Folder modal; indexing progress
- **`/search/[folderId]`** — Chat UI; signed-in users get persistent history
