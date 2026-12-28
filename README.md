# Imgsearch.ai

Search the photos in a Google Drive folder by describing them. Paste a folder link, let CLIP index the images, then type "rain on a window" and get the matching photos. No tags or filenames needed.

![Searching a photo folder for "sunset", "vintage car" and "rain on a window"](docs/demo.gif)

<sub>The real app running locally with 72 stock photos from Unsplash.</sub>

> **Project status:** Imgsearch.ai used to be live at imgsearch.online. I closed it to spend my time on work and family, and it isn't running anywhere now. The code is open for anyone to use, learn from, or run themselves.

## Features

- Index the images in any public Google Drive folder. The originals stay in Drive
- Search in plain language, with follow-up searches in a chat-style view
- Preview a photo, open it in Drive or download the original
- Use it as a guest, or sign in to keep your folders and search history
- Guest folders are deleted after 3 days without activity (configurable)

## How it works

```
Drive folder ──> worker ──> resized previews ──────> Cloudflare R2
                    └─────> CLIP image embedding ──> Postgres (pgvector)
                            (GPU on Modal)                  ↑
"rain on a window" ───────> CLIP text embedding ── closest images
                            (CPU, inside the API)
```

CLIP turns images and text into lists of 1024 numbers in the same space, so a photo and its description end up close together. A search is a "which images are closest to this text" query in Postgres.

| Part | Built with |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS |
| API and worker | FastAPI, SQLAlchemy, ARQ |
| Search | OpenCLIP ViT-H/14, pgvector |
| Storage | Postgres, Redis, Cloudflare R2 |
| Services | Clerk (sign-in), Modal (GPU), Google Drive API |

## Run it yourself

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.js 20 or newer, plus accounts for these services:

| Service | Used for |
|---|---|
| [Modal](https://modal.com) | Turning images into embeddings on a GPU |
| Google Cloud | An API key with the Drive API enabled |
| [Clerk](https://clerk.com) | Sign-in |
| Cloudflare R2 | Storing thumbnails and previews |

The text model needs about 8 GB of free memory while it loads, or about 4.4 GB with the [smaller checkpoint](docs/DEPLOYMENT.md#railway-environment-variables-api--worker-services).

The short version:

```bash
# 1. Database, API and worker
cd backend
docker compose up -d
uv sync --extra api
cp .env.example .env                       # fill in your keys
uv run alembic upgrade head
uv run modal setup                         # first time only
uv run modal deploy modal_clip.py          # put the printed URL in .env
uv run uvicorn app.main:app --reload
uv run arq app.worker.main.WorkerSettings  # in a second terminal

# 2. Frontend, in a third terminal
cd frontend
npm install
cp .env.local.example .env.local           # fill in your keys
npm run dev
```

Then open [http://localhost:3000](http://localhost:3000). The [development guide](docs/DEVELOPMENT.md) explains each step and every setting.

### Before you put your own copy online

Some values from the original site are still in the code:

- **Image domain:** if you serve images from your own domain instead of `*.r2.dev`, add it to `img-src` in `frontend/next.config.ts`, or the browser will block every photo.
- **Sign-in domain:** for a live Clerk setup, replace `clerk.imgsearch.online` in the same file.
- **Staging password:** the example `.env.local` sets `STAGING_PASSWORD`, which puts a password page in front of the site. The password is `staging`. Remove the line to turn it off.

## Documentation

- [Development](docs/DEVELOPMENT.md): project structure, local setup, checks and environment variables
- [Deployment](docs/DEPLOYMENT.md): Vercel and Railway
- [Folder lifecycle](docs/FOLDER-LIFECYCLE.md): who can delete a folder, and when guest folders expire

## Known limits

- Only **public** Drive folders work. Private folders are not supported.
- Guests and free accounts can index up to 100 images per folder and 3 folders a day by default. You can change this in `backend/.env`.

## License

[MIT](LICENSE)
