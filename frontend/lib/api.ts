/**
 * Typed client for the FastAPI backend.
 * All requests/responses are JSON in UTF-8, so Khmer text "just works".
 */

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type DocStatus = "processing" | "ready" | "error";

export interface DocumentInfo {
  id: string;
  file_name: string;
  file_type: string;
  size_bytes: number;
  status: DocStatus;
  error: string | null;
  num_pages: number;
  num_chunks: number;
  upload_date: string;
}

export interface UploadResult {
  file_name: string;
  document: DocumentInfo | null;
  duplicate: boolean;
  error: string | null;
}

export interface Source {
  n: number;
  doc_id: string;
  file_name: string;
  page: number;
  location: string;
  start_sec: number;
  score: number;
  snippet: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  pinned: boolean;
  project_id: string | null;
}

export interface SearchResult extends Conversation {
  snippet: string;
}

export interface Project {
  id: string;
  name: string;
  description: string;
  created_at: string;
  updated_at: string;
  conversation_count: number;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources: Source[];
}

export type StreamEvent =
  | { type: "meta"; conversation_id: string }
  | { type: "token"; text: string }
  | { type: "done"; answer: string; sources: Source[]; conversation_id: string }
  | { type: "error"; message: string };

/** fetch + turn FastAPI's {"detail": "..."} errors into readable Error messages. */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is uvicorn running?`);
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* body was not JSON */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const listDocuments = () => request<DocumentInfo[]>("/documents");

export const deleteDocument = (id: string) =>
  request<{ deleted: string }>(`/documents/${id}`, { method: "DELETE" });

export function uploadFiles(files: File[]) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return request<UploadResult[]>("/upload", { method: "POST", body: form });
}

export const getConfig = () =>
  request<{ supported_extensions: string[]; max_upload_mb: number; llm_provider: string }>(
    "/config",
  );

export const listConversations = () => request<Conversation[]>("/conversations");

export const getConversation = (id: string) =>
  request<Conversation & { messages: ChatMessage[] }>(`/conversations/${id}`);

export const deleteConversation = (id: string) =>
  request<{ deleted: string }>(`/conversations/${id}`, { method: "DELETE" });

const jsonInit = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json; charset=utf-8" },
  body: JSON.stringify(body),
});

/** Rename, pin/unpin, or move to a project (project_id: null = remove from project). */
export const updateConversation = (
  id: string,
  changes: Partial<Pick<Conversation, "title" | "pinned" | "project_id">>,
) => request<Conversation>(`/conversations/${id}`, jsonInit("PATCH", changes));

export const searchConversations = (q: string, signal?: AbortSignal) =>
  request<SearchResult[]>(`/search?q=${encodeURIComponent(q)}`, { signal });

export const listProjects = () => request<Project[]>("/projects");

export const createProject = (name: string, description = "") =>
  request<Project>("/projects", jsonInit("POST", { name, description }));

export const updateProject = (id: string, changes: Partial<Pick<Project, "name" | "description">>) =>
  request<Project>(`/projects/${id}`, jsonInit("PATCH", changes));

export const deleteProject = (id: string) =>
  request<{ deleted: string }>(`/projects/${id}`, { method: "DELETE" });

/** Link that opens the original file at the cited place (PDF page / media time). */
export function sourceUrl(s: Source): string {
  const base = `${API_URL}/documents/${s.doc_id}/file`;
  if (s.start_sec >= 0) return `${base}#t=${Math.floor(s.start_sec)}`;
  if (s.file_name.toLowerCase().endsWith(".pdf")) return `${base}#page=${s.page}`;
  return base;
}

/**
 * POST /ask/stream and call onEvent for every line of NDJSON
 * (newline-delimited JSON) as soon as it arrives.
 */
export async function askStream(
  question: string,
  conversationId: string | null,
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal,
  projectId?: string | null,
  /** Only search these documents; null/undefined = all documents. */
  docIds?: string[] | null,
  /** "auto" = same language as the question. */
  answerLang: "auto" | "en" | "km" = "auto",
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/ask/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json; charset=utf-8" },
      body: JSON.stringify({
        question,
        conversation_id: conversationId,
        // only used when this starts a new conversation
        project_id: conversationId ? null : (projectId ?? null),
        doc_ids: docIds ?? null,
        answer_lang: answerLang,
      }),
      signal,
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") return;
    throw new Error(`Cannot reach the backend at ${API_URL}. Is uvicorn running?`);
  }
  if (!res.ok || !res.body) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Error ${res.status}`);
  }

  const reader = res.body.getReader();
  // TextDecoder with stream:true correctly joins Khmer characters whose
  // UTF-8 bytes were split across two network packets.
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? ""; // last line may be incomplete
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line));
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer));
}

// ---------------- Model settings (Settings dialog) ----------------

export interface ModelSettings {
  llm_provider: "ollama" | "claude";
  ollama_model: string;
  claude_model: string;
  llm_temperature: number;
  llm_max_tokens: number;
  top_k: number;
  context_token_budget: number;
}

export interface ModelSettingsInfo {
  values: ModelSettings;
  defaults: ModelSettings;
  ollama_models: string[];
  claude_models: string[];
  has_claude_key: boolean;
  ollama_error: string | null;
}

/** FastAPI 422 errors have a list in `detail`: turn it into one readable line. */
async function requestSettings(init?: RequestInit): Promise<ModelSettingsInfo> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/settings/model`, init);
  } catch {
    throw new Error(`Cannot reach the backend at ${API_URL}. Is uvicorn running?`);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body.detail;
    throw new Error(
      typeof d === "string"
        ? d
        : Array.isArray(d)
          ? d.map((e: { loc?: unknown[]; msg?: string }) => `${e.loc?.slice(-1)[0]}: ${e.msg}`).join("; ")
          : `Error ${res.status}`,
    );
  }
  return body as ModelSettingsInfo;
}

export const getModelSettings = () => requestSettings();

export const updateModelSettings = (changes: Partial<ModelSettings>) =>
  requestSettings({
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });

export const resetModelSettings = () => requestSettings({ method: "DELETE" });
