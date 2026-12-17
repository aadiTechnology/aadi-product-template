export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}
export interface Me { person: string; email: string; name: string; company: string; company_slug: string; role: string; caps: string[] }
export interface Note { id: string; author: string; body: string; created_at: string }
export interface UiConfigResponse { config: import("@aadi/theme-engine").UiConfig; schema_version: number; can_edit: boolean }

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, { method, credentials: "same-origin", headers: body === undefined ? undefined : { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try { const d = await res.json(); msg = d.message ?? (typeof d.detail === "string" ? d.detail : msg); } catch { /* keep the generic message */ }
    throw new ApiError(msg, res.status);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

/** Add your product's calls here. Everything goes through call(): one place for errors and the session cookie. */
export const api = {
  me: () => call<Me>("GET", "/me"),
  notes: () => call<{ notes: Note[] }>("GET", "/notes").then((r) => r.notes),
  addNote: (body: string) => call<{ id: string }>("POST", "/notes", { body }),
  deleteNote: (id: string) => call<void>("DELETE", `/notes/${id}`),
  uiConfig: () => call<UiConfigResponse>("GET", "/ui-config"),
  saveUiConfig: (config: unknown) => call<UiConfigResponse>("PUT", "/ui-config", { config }),
  resetUiConfig: () => call<void>("DELETE", "/ui-config"),
};
