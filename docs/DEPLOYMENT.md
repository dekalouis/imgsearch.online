# Deployment

Back to the [README](../README.md).

This is a monorepo. The frontend deploys to **Vercel** and the backend deploys to **Railway**.

### Frontend → Vercel

[`vercel.json`](../vercel.json) at the repo root tells Vercel to build from `frontend/`. Connect the repo in the Vercel dashboard and set these environment variables:

| Variable | Value |
|----------|-------|
| `NEXT_PUBLIC_API_URL` | Your Railway backend URL (e.g. `https://your-app.railway.app`) |
| `NEXT_PUBLIC_R2_PUBLIC_URL` | Your Cloudflare R2 CDN URL: use a **custom domain** (e.g. `https://images.imgsearch.ai`), not the `pub-*.r2.dev` URL which is rate-limited and unreliable in production |

Vercel auto-detects Next.js, runs `npm install` + `npm run build`, and deploys.

### Backend → Railway

[`backend/railway.toml`](../backend/railway.toml) configures the API service. Set up three Railway services in one project:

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
