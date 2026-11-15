const KEY = "anon_folders";

export interface LocalFolder {
  id: string;
  claimToken: string;
}

export const localFolders = {
  add(id: string, claimToken: string): void {
    if (typeof window === "undefined") return;
    const folders = this.getAll();
    if (!folders.some((f) => f.id === id)) {
      folders.push({ id, claimToken });
      localStorage.setItem(KEY, JSON.stringify(folders));
    }
  },

  getAll(): LocalFolder[] {
    if (typeof window === "undefined") return [];
    try {
      return JSON.parse(localStorage.getItem(KEY) ?? "[]");
    } catch {
      return [];
    }
  },

  getIds(): string[] {
    return this.getAll().map((f) => f.id);
  },

  getToken(id: string): string | undefined {
    return this.getAll().find((f) => f.id === id)?.claimToken;
  },

  remove(id: string): void {
    if (typeof window === "undefined") return;
    const folders = this.getAll().filter((f) => f.id !== id);
    localStorage.setItem(KEY, JSON.stringify(folders));
  },

  clear(): void {
    if (typeof window === "undefined") return;
    localStorage.removeItem(KEY);
  },
};
