import type {
  ChatSession,
  ChatSessionWithMessages,
  ChatMessage,
  FolderCreated,
  FolderRead,
  FolderStatusResponse,
  SearchResponse,
} from "@/types/api";

const BASE = "/api/proxy";

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const res = await fetch(`${BASE}/${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, err.detail || "Request failed");
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  createFolder: (drive_folder_url: string) =>
    request<FolderCreated>("folders", {
      method: "POST",
      body: JSON.stringify({ drive_folder_url }),
    }),

  listFolders: (ids?: string[]) => {
    const qs = ids?.length ? `?ids=${ids.join(",")}` : "";
    return request<FolderRead[]>(`folders${qs}`);
  },

  getFolderStatus: (id: string) =>
    request<FolderStatusResponse>(`folders/${id}/status`),

  deleteFolder: (id: string, claimToken?: string) =>
    request<void>(`folders/${id}`, {
      method: "DELETE",
      body: claimToken ? JSON.stringify({ claim_token: claimToken }) : undefined,
    }),

  reindexFolder: (id: string, claimToken?: string) =>
    request<void>(`folders/${id}/reindex`, {
      method: "POST",
      body: claimToken ? JSON.stringify({ claim_token: claimToken }) : undefined,
    }),

  resumeFolder: (id: string, claimToken?: string) =>
    request<void>(`folders/${id}/resume`, {
      method: "POST",
      body: claimToken ? JSON.stringify({ claim_token: claimToken }) : undefined,
    }),

  claimFolders: (folders: { folder_id: string; claim_token: string }[]) =>
    request<{ claimed: number }>("folders/claim", {
      method: "POST",
      body: JSON.stringify({ folders }),
    }),

  searchImages: (
    folder_id: string,
    query: string,
    limit = 20,
    offset = 0
  ) =>
    request<SearchResponse>("search", {
      method: "POST",
      body: JSON.stringify({ folder_id, query, limit, offset }),
    }),

  getOrCreateSession: (folder_id: string) =>
    request<ChatSession>("chat/sessions", {
      method: "POST",
      body: JSON.stringify({ folder_id }),
    }),

  getSession: (session_id: string) =>
    request<ChatSessionWithMessages>(`chat/sessions/${session_id}`),

  addSessionMessage: (session_id: string, role: string, content: string) =>
    request<ChatMessage>(`chat/sessions/${session_id}/messages`, {
      method: "POST",
      body: JSON.stringify({ role, content }),
    }),

  clearSessionHistory: (session_id: string) =>
    request<void>(`chat/sessions/${session_id}/messages`, {
      method: "DELETE",
    }),

  getMe: () => request<{
    id: string;
    email: string;
    name: string;
    plan: string;
    pro_renews_at: string | null;
    pro_expires_at: string | null;
  }>("users/me"),

  deleteAccount: () => request<void>("users/me", { method: "DELETE" }),

  createCheckoutSession: () =>
    request<{ checkout_url: string }>("lemonsqueezy/create-checkout-session", { method: "POST" }),

  cancelSubscription: () =>
    request<void>("lemonsqueezy/cancel-subscription", { method: "POST" }),
};
