# Folder lifecycle

Back to the [README](../README.md).

`DELETE /api/folders/{id}` behaviour depends on who is deleting and how the folder was originally created. The key fields are `folder.user_id` (the original creator; `NULL` for anonymous) and the `user_folders` join table (links authenticated users to a folder).

### Authenticated user deletes

| Scenario | What happens |
|---|---|
| Caller has a `user_folders` link, is the last one linked, `folder.user_id` is set | Link removed + folder and R2 images fully deleted. **Any anonymous users who had the ID in localStorage lose access**: auth user is the owner/creator and controls the lifecycle. |
| Caller has a `user_folders` link, other authenticated users are still linked | Only the caller's `user_folders` link is removed; folder persists for all remaining linked users |
| Caller has a `user_folders` link, they are the last linked, `folder.user_id = NULL` (anonymous user created it) | Link removed; **folder is NOT deleted**: it reverts to a pure anonymous folder (user_id=NULL, no user_folders entries). The anonymous creator still sees it via localStorage; TTL cleanup will eventually remove it after 3 days of inactivity. |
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

Anonymous folders (`user_id = NULL`) with **zero `user_folders` entries** are automatically deleted after **3 days of inactivity** by default (`ANON_FOLDER_TTL_DAYS`). Inactivity means no search has been performed against the folder. Every search resets the TTL via `last_searched_at`.

- Folders with at least one `user_folders` entry are **never** TTL-deleted (they belong to a signed-in user).
- The cleanup job runs daily at **03:00 UTC** via ARQ cron (`cleanup_stale_anonymous_folders` in `backend/app/worker/tasks.py`).
- Deletion removes the database row, all `ImageEmbedding` records (via `ON DELETE CASCADE`), and all R2 objects (thumbnails + previews).
