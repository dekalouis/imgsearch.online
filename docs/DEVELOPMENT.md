# Development

Back to the [README](../README.md).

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

## Environment Variables

### Backend (`backend/.env`)

See [backend/.env.example](../backend/.env.example) for the full list. Required for local dev:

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

See [frontend/.env.local.example](../frontend/.env.local.example). Required for local dev:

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
