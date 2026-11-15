export type FolderStatus = "pending" | "processing" | "ready" | "error";

export interface FolderRead {
  id: string;
  drive_folder_id: string;
  name: string;
  is_public: boolean;
  status: FolderStatus;
  error_message: string | null;
  image_count: number;
  images_processed: number;
  last_indexed_at: string | null;
  last_searched_at: string | null;
  created_at: string;
  expires_at: string | null;
}

export interface FolderCreated extends FolderRead {
  claim_token: string;
}

export interface FolderStatusResponse {
  status: FolderStatus;
  error_message: string | null;
  image_count: number;
  images_processed: number;
}

export interface SearchResultItem {
  id: string;
  filename: string;
  drive_file_id: string;
  thumbnail_r2_key: string;
  preview_r2_key: string;
  file_size: number;
  width: number;
  height: number;
  score: number;
}

export interface SearchResponse {
  results: SearchResultItem[];
  total: number;
}

export interface ChatSession {
  id: string;
  folder_id: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "system";
  content: string;
  created_at: string;
}

export interface ChatSessionWithMessages extends ChatSession {
  messages: ChatMessage[];
}
