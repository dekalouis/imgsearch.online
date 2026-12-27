# Imgsearch.ai

Semantic image search for Google Drive: paste a folder link, index your images with CLIP, and search by natural language.

> **Project status:** Imgsearch.ai used to be live at imgsearch.online. It is currently paused because I need to spend my time on work and family. Rather than let the code sit idle, I decided to open this repo up for anyone to use, learn from, or run themselves.

## Features

- Paste a public Google Drive folder link and index its images with CLIP (ViT-H/14) on a serverless GPU (Modal)
- Natural-language search over indexed images (pgvector cosine similarity, local text encoder)
- Chat-style search UI with masonry results, image side panel, "Open in Drive" and "Download original"
- Clerk authentication, per-user folders, chat history, and account deletion
- Anonymous folders are cleaned up automatically after 30 days of inactivity

---

## Project Structure

```
/
├── frontend/                    # Next.js 16 app
│   ├── app/
│   │   ├── layout.tsx           # Root layout: ThemeProvider, font
│   │   ├── page.tsx             # Landing page
│   │   ├── dashboard/           # Dashboard page
│   │   ├── search/[folderId]/   # Search page
│   │   ├── settings/            # Settings page (account + delete account)
│   │   └── api/proxy/[...path]/ # Server-side proxy → FastAPI
│   ├── components/
│   │   ├── layout/              # Navbar, ThemeToggle
│   │   ├── folders/             # FolderCard, AddFolderModal, IndexingProgress
│   │   ├── search/              # ChatTurn, ChatInputBar, MasonryGrid, ImageCard, ImageSidePanel
│   │   └── landing/             # SearchDemo (CSS-animated chat mockup)
│   ├── hooks/                   # use-folder-poll, use-chat-search
│   ├── lib/api.ts               # Typed fetch wrappers
│   ├── types/api.ts             # TypeScript types (mirrors backend schemas)
│   └── .env.local.example
└── backend/                     # FastAPI app
    ├── app/
    │   ├── main.py              # App factory + lifespan
    │   ├── config.py            # Pydantic Settings
    │   ├── database.py          # Async engine + session
    │   ├── models/              # SQLAlchemy models
    │   ├── schemas/             # Pydantic schemas
    │   ├── api/                 # Route handlers (folders, search, chat, users)
    │   ├── services/            # Business logic (drive, clip, r2, search, text_encoder)
    │   └── worker/              # ARQ worker + tasks
    ├── alembic/                 # Migrations
    ├── docker-compose.yml
    ├── pyproject.toml
    └── .env.example
```

---

## Local Dev Setup

### Prerequisites
- [uv](https://docs.astral.sh/uv/) (`brew install uv`)
- [Node.js 20+](https://nodejs.org) (`brew install node`)
- Docker Desktop

### 1. Start infrastructure

```bash
cd backend
docker compose up -d
```

This starts:
- **Postgres** (pgvector/pg16) on `localhost:5433`
- **Redis** on `localhost:6379`

> Port 5433 is used (not 5432) to avoid conflict with any local Postgres installation.

### 2. Install dependencies

```bash
cd backend
uv sync --extra api
```

> `--extra api` is required; it installs `open-clip-torch` and `torch` (listed under `[project.optional-dependencies]` in `pyproject.toml`). Plain `uv sync` omits them and the server will fail to start with `ModuleNotFoundError: No module named 'open_clip'`.

### 3. Configure environment

```bash
cp .env.example .env
# .env already has working local defaults; no edits needed for basic testing
```

### 4. Run migrations

```bash
uv run alembic upgrade head
```

This creates the `vector` extension and all tables in the database.

### 5. Deploy the CLIP embedding function (Modal)

First-time setup: authenticate with Modal (opens browser):
```bash
uv run modal setup
```

Then deploy the CLIP function:
```bash
uv run modal deploy modal_clip.py
```

This deploys a serverless GPU function running open_clip ViT-H/14 (laion2b_s32b_b79k) on a T4 GPU in float16, outputting 1024-dim embeddings. Copy the printed web endpoint URL into your `.env`:

```
MODAL_CLIP_URL=https://your-username--imgsearch-clip-clipencoder-embed.modal.run
```

> Requires a [Modal](https://modal.com) account. Free tier includes $30/month of compute.

### 6. Start the API server

```bash
uv run uvicorn app.main:app --reload
```

Server runs at [http://localhost:8000](http://localhost:8000).

### 7. Start the ARQ worker (separate terminal)

```bash
uv run arq app.worker.main.WorkerSettings
```

### Troubleshooting: Clear stuck jobs

If the worker shows `job ... already running elsewhere`, flush stale arq keys:

```bash
uv run python scripts/flush_jobs.py
```

---

## Frontend Setup

Run this **after** the backend is up (steps 1–7 above).

### 8. Install frontend dependencies

```bash
cd frontend
npm install
```

### 9. Configure frontend environment

```bash
cp .env.local.example .env.local
```

Edit `.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_R2_PUBLIC_URL=https://your-bucket.r2.dev   # your R2 public bucket URL
```

> `NEXT_PUBLIC_R2_PUBLIC_URL` is the public CDN URL for your Cloudflare R2 bucket; find it in the R2 dashboard under "Public access". Thumbnails and previews won't load without it.

### 10. Start the frontend dev server

```bash
cd frontend
npm run dev
```

Frontend runs at [http://localhost:3000](http://localhost:3000).

The frontend proxies all API calls to FastAPI via `/api/proxy/...`; no CORS configuration needed.

---

## Verification

**Backend:**

| Check | Command | Expected |
|-------|---------|----------|
| Health endpoint | `curl localhost:8000/health` | `{"status":"ok"}` |
| Swagger UI | Open [http://localhost:8000/docs](http://localhost:8000/docs) | All endpoints listed (folders, search, chat, users) |
| Create folder | `curl -X POST localhost:8000/api/folders -H "Content-Type: application/json" -d '{"drive_folder_url":"https://drive.google.com/drive/folders/<ID>"}'` | FolderRead JSON with `status: pending` |
| Search | `curl -X POST localhost:8000/api/search -H "Content-Type: application/json" -d '{"folder_id":"<ready-folder-id>","query":"sunset"}'` | `{"results":[...],"total":N}` with scores |
| Worker | `uv run arq app.worker.main.WorkerSettings` | Connects to Redis, no errors |

**Frontend:**

| Check | How | Expected |
|-------|-----|----------|
| Landing page | Open [http://localhost:3000](http://localhost:3000) | Two-column hero with animated demo + "How it works" visible |
| Dark mode | Click sun/moon icon | Theme toggles |
| Dashboard | Navigate to [/dashboard](http://localhost:3000/dashboard) | Empty state or folder list |
| Add folder | Click "Add folder" → paste public Drive URL → confirm | Folder card appears, polling starts |
| Search: empty state | After folder is ready, click "Search →" | Prompt centered in viewport, input bar fixed at bottom |
| Search: query | Type a query → press Enter | Right-aligned bubble appears, then response + masonry grid |
| Search: load more | Click "View N more >" | Next 20 results appended to the same turn |
| Search: follow-up | Type a second query | New turn appended below; page auto-scrolls to it |
| Side panel | Click any thumbnail | 1024px preview slides in; dimensions + file size shown |
| Open in Drive | Click "Open in Google Drive" in side panel | Drive file opens in new tab |
| Download original | Click "Download original" in side panel | Full-resolution original downloads from Drive |
| Settings page | Navigate to [/settings](http://localhost:3000/settings) (signed in) | Shows name and email; Danger Zone visible |
| Account deletion | Settings → Delete account → confirm | 204 returned, signed out, redirected to `/`; user row + folders + R2 deleted |
| Folder-gone modal | Delete a folder in one tab while searching in another | Non-dismissible "Folder no longer available" modal; "Back to home" navigates to `/` |

**Rate limits:**

To test limits quickly, add these to `backend/.env` and restart the API:

```env
FOLDER_RATE_WINDOW_HOURS=1
ANON_MAX_FOLDERS_PER_WINDOW=2
```

| Check | How | Expected |
|-------|-----|----------|
| Anonymous image cap | Add a public folder with > 100 images (no auth) | HTTP 403: "Sign in to index folders with up to 100 images." |
| Folder cap | Add 2 folders anonymously → try a 3rd | HTTP 429: "Folder limit reached (2 folders per 1h). Sign in to add more." |

Inspect or reset a rate limit counter in Redis:

```bash
# Connect to the Redis container
docker exec -it <redis-container-name> redis-cli

# Inspect; scores are Unix timestamps
ZRANGE "folder_rl:anon:127.0.0.1" 0 -1 WITHSCORES
ZRANGE "folder_rl:user:<your-uuid>" 0 -1 WITHSCORES

# Reset to test again
DEL "folder_rl:anon:127.0.0.1"
DEL "folder_rl:user:<your-uuid>"
```

**Security & stability checks:**

| Check | How | Expected |
|-------|-----|----------|
| Redis fail-open | Stop Redis (`docker stop <redis-container>`), then `POST /api/search` | Returns search result or 4xx, **not 500** |
| Redis fail-open (folders) | With Redis stopped, `POST /api/folders` with a Drive URL | Proceeds or fails with a meaningful error, **not 500** from rate_limit |
| R2 key validation | `curl "http://localhost:3000/api/r2?key=../../etc/passwd"` | `400 Invalid key` |
| R2 key validation: valid | `curl "http://localhost:3000/api/r2?key=folders/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/ffffffff-1111-2222-3333-444444444444_preview.webp"` | Proxies the asset (200) or 404 if key doesn't exist |
| Security headers | `curl -I https://<your-domain>/` | Response includes `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Strict-Transport-Security` |
| Async R2 cleanup | Submit a Drive URL whose folder has already expired (or manually set `expires_at` to past in DB) | Lazy cleanup runs without blocking; check logs for "Lazy cleanup" message; no event loop warning |

---

## Deployment

This is a monorepo. The frontend deploys to **Vercel** and the backend deploys to **Railway**.

### Frontend → Vercel

[`vercel.json`](vercel.json) at the repo root tells Vercel to build from `frontend/`. Connect the repo in the Vercel dashboard and set these environment variables:

| Variable | Value |
|----------|-------|
| `NEXT_PUBLIC_API_URL` | Your Railway backend URL (e.g. `https://your-app.railway.app`) |
| `NEXT_PUBLIC_R2_PUBLIC_URL` | Your Cloudflare R2 CDN URL: use a **custom domain** (e.g. `https://images.imgsearch.ai`), not the `pub-*.r2.dev` URL which is rate-limited and unreliable in production |

Vercel auto-detects Next.js, runs `npm install` + `npm run build`, and deploys.

### Backend → Railway

[`backend/railway.toml`](backend/railway.toml) configures the API service. Set up three Railway services in one project:

#### 1. API service
- **Root directory**: `backend`
- **Start command** (set in Railway dashboard): `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health check path** (set in Railway dashboard): `/health`, timeout 300s
- `railway.toml` only sets the nixpacks builder and restart policy; start command and health check must be set per-service in the dashboard

#### 2. Worker service
- **Root directory**: `backend`
- **Start command** (set in Railway dashboard): `uv run arq app.worker.main.WorkerSettings`
- No health check (ARQ worker has no HTTP server; do not set a health check path)

#### 3. Managed services
- Add a **PostgreSQL** plugin (Railway-managed); Railway injects `DATABASE_URL` automatically
- Add a **Redis** plugin (Railway-managed); Railway injects `REDIS_URL` automatically

#### Railway environment variables (API + Worker services)

| Variable | Notes |
|----------|-------|
| `MODAL_CLIP_URL` | From `modal deploy modal_clip.py` |
| `TEXT_TOWER_R2_KEY` | `models/vit_h14_text_tower.pt`: R2 path for the fp16 text-tower checkpoint. Run `uv run python scripts/export_text_tower.py --upload` once to populate, then set this var. Cuts startup peak RAM from ~7.8 GB → ~4.4 GB. |
| `GOOGLE_API_KEY` | Google Cloud API key with Drive API enabled |
| `CLERK_SECRET_KEY` | Clerk backend key: JWT verification + OAuth token retrieval |
| `R2_ACCOUNT_ID` | Cloudflare R2 account ID |
| `R2_ACCESS_KEY_ID` | R2 access key |
| `R2_SECRET_ACCESS_KEY` | R2 secret key |
| `R2_BUCKET_NAME` | R2 bucket name |
| `FRONTEND_URL` | Your Vercel frontend URL: used for CORS |
| `SENTRY_DSN` | Sentry DSN for backend error tracking |

> `DATABASE_URL` and `REDIS_URL` are injected automatically by Railway's managed plugins; do not set them manually.

#### Run migrations on first deploy

After the API service is deployed, open a Railway shell and run:

```bash
uv run alembic upgrade head
```

### Launch blockers before going to production

- **`drive.readonly` not requested**: All Drive access uses a server-side `GOOGLE_API_KEY` (public folders only). Private folder support would require `drive.readonly`, which is not implemented.
- **`CLERK_PUBLISHABLE_KEY`**: Set this on the backend (Railway) to enable `azp` JWT claim validation. Without it the check is skipped (backwards-compatible but less strict).

---

## Environment Variables

### Backend (`backend/.env`)

See [backend/.env.example](backend/.env.example) for the full list. Required for local dev:

| Variable | Local default | Notes |
|----------|--------------|-------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5433/imgsearch` | |
| `REDIS_URL` | `redis://localhost:6379` | |
| `MODAL_CLIP_URL` | *(from `modal deploy modal_clip.py`)* | |
| `TEXT_TOWER_R2_KEY` | `models/vit_h14_text_tower.pt` | Optional locally: enables fp16 text-tower path (lower RAM). Requires R2 credentials and running `scripts/export_text_tower.py --upload` once. |
| `GOOGLE_API_KEY` | | Required: folder listing and metadata (anonymous users) |
| `GOOGLE_OAUTH_TOKEN` | | Dev-only fallback: fast downloads for local testing (omit in production) |
| `CLERK_SECRET_KEY` | | Required for auth: Clerk backend secret key |
| `CLERK_PUBLISHABLE_KEY` | | Optional: enables `azp` JWT claim validation (use your `pk_test_...` / `pk_live_...` key) |
| `CLERK_API_URL` | `https://api.clerk.com/v1` | Clerk API base URL (default is fine) |

All other variables (R2, Sentry) can be left empty until the relevant features are needed.

**Quota tuning** (all optional; defaults shown):

| Variable | Default | Notes |
|----------|---------|-------|
| `ANON_MAX_IMAGES_PER_FOLDER` | `100` | Per-folder image cap for anonymous users |
| `ANON_MAX_FOLDERS_PER_WINDOW` | `3` | Max folders anonymous users can add per window |
| `FOLDER_RATE_WINDOW_HOURS` | `24` | Rolling window length: set to `1` to test limits within an hour |
| `REINDEX_RATE_PER_HOUR` | `10` | Max reindex/resume requests per user or IP per hour |
| `IS_DEV` | `false` | Set to `true` in local dev to enable the `GOOGLE_OAUTH_TOKEN` fallback for fast Drive downloads without signing in. **Never set in production.** |

### Frontend (`frontend/.env.local`)

See [frontend/.env.local.example](frontend/.env.local.example). Required for local dev:

| Variable | Example | Notes |
|----------|---------|-------|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | FastAPI backend URL |
| `NEXT_PUBLIC_R2_PUBLIC_URL` | `https://images.yourdomain.com` | R2 CDN URL: use a custom domain connected to your R2 bucket; the `pub-*.r2.dev` URL is rate-limited and not reliable in production |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | `pk_test_...` | Clerk frontend key |
| `CLERK_SECRET_KEY` | `sk_test_...` | Clerk backend key (used in Next.js proxy to forward to FastAPI) |
| `NEXT_PUBLIC_CLERK_SIGN_IN_URL` | `/sign-in` | |
| `NEXT_PUBLIC_CLERK_SIGN_UP_URL` | `/sign-up` | |
| `NEXT_PUBLIC_CLERK_AFTER_SIGN_IN_URL` | `/dashboard` | |
| `NEXT_PUBLIC_CLERK_AFTER_SIGN_UP_URL` | `/dashboard` | |
| `NEXT_PUBLIC_SENTRY_DSN` | | Optional: enables Sentry error tracking on the frontend; omit to skip init |

### Drive download auth

| User state | Token source | Speed | Private folders |
|---|---|---|---|
| **Logged in** | Server-side `GOOGLE_API_KEY` (public folders only) | Normal | No |
| **Anonymous** | Public URL (`drive.google.com/uc`) | Slow (~50s/20 images) | No |
| **Local dev** | `GOOGLE_OAUTH_TOKEN` in `.env` (fallback) | Fast | No |

`drive.readonly` is not currently requested from users. All Drive access (logged-in and anonymous) uses the server-side `GOOGLE_API_KEY` for public folder access. Private folders are not supported. For local dev, `GOOGLE_OAUTH_TOKEN` can be set for fast downloads without requiring the API key.

---

## Folder Deletion Behaviour

`DELETE /api/folders/{id}` behaviour depends on who is deleting and how the folder was originally created. The key fields are `folder.user_id` (the original creator; `NULL` for anonymous) and the `user_folders` join table (links authenticated users to a folder).

### Authenticated user deletes

| Scenario | What happens |
|---|---|
| Caller has a `user_folders` link, is the last one linked, `folder.user_id` is set | Link removed + folder and R2 images fully deleted. **Any anonymous users who had the ID in localStorage lose access**: auth user is the owner/creator and controls the lifecycle. |
| Caller has a `user_folders` link, other authenticated users are still linked | Only the caller's `user_folders` link is removed; folder persists for all remaining linked users |
| Caller has a `user_folders` link, they are the last linked, `folder.user_id = NULL` (anonymous user created it) | Link removed; **folder is NOT deleted**: it reverts to a pure anonymous folder (user_id=NULL, no user_folders entries). The anonymous creator still sees it via localStorage; TTL cleanup will eventually remove it after 30 days of inactivity. |
| Caller has no `user_folders` link to this folder | 403 (public folder) or 404 (private folder, to avoid revealing existence) |

### Anonymous user deletes

| Scenario | What happens |
|---|---|
| `folder.user_id = NULL` (anon created it) and no authenticated users are linked | Folder + R2 images fully deleted |
| `folder.user_id = NULL` and authenticated users are still linked via `user_folders` | 204 returned silently (anon "forgets" it from their localStorage); **folder is NOT deleted**: authenticated users keep it |
| `folder.user_id` is set (folder was created by an authenticated user) | 403 (public folder) or 404 (private folder): anon cannot delete auth-owned folders |

### Why the asymmetry?

An auth-created folder (`folder.user_id = <owner>`) is owned and sponsored by that user; their Google OAuth token was used to index the content, and they bear responsibility for it. Deleting removes it for everyone, including any anonymous browsers that cached the ID in localStorage. The server has no record of anonymous access, so there is no way to protect them.

An anon-created folder (`folder.user_id = NULL`) has no single owner. Authenticated users who link to it gain a persistent reference but do not acquire ownership. Removing their link simply reduces the reference count without triggering deletion; only the TTL job (or the anonymous user explicitly deleting) can remove the folder.

### TTL cleanup (automatic; no user action needed)

Anonymous folders (`user_id = NULL`) with **zero `user_folders` entries** are automatically deleted after **30 days of inactivity**. Inactivity means no search has been performed against the folder. Every search resets the TTL via `last_searched_at`.

- Folders with at least one `user_folders` entry are **never** TTL-deleted (they belong to a signed-in user).
- The cleanup job runs daily at **03:00 UTC** via ARQ cron (`cleanup_stale_anonymous_folders` in `backend/app/worker/tasks.py`).
- Deletion removes the database row, all `ImageEmbedding` records (via `ON DELETE CASCADE`), and all R2 objects (thumbnails + previews).

## License

[MIT](LICENSE)
