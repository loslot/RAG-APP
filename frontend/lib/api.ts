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

export type SourceType = "document" | "web" | "tool";
export type AgentMode = "auto" | "rag" | "agent";
export type ResponseAgentMode = "rag" | "agent" | "web";

export interface Source {
  n: number;
  doc_id: string;
  file_name: string;
  page: number;
  location: string;
  start_sec: number;
  score: number;
  snippet: string;
  source_type?: SourceType;
  url?: string | null;
  title?: string | null;
}

export interface AgentStep {
  node: string;
  stage: string;
  mode: ResponseAgentMode;
  detail: string;
  tool?: string | null;
  query?: string | null;
  urls?: { title?: string; url: string; domain?: string }[];
}

export interface AppConfig {
  supported_extensions: string[];
  max_upload_mb: number;
  llm_provider: string;
  agent_enabled?: boolean;
  agent_web_search?: boolean;
  agent_tools?: string[];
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
  agent_mode?: ResponseAgentMode;
  agent_steps?: AgentStep[];
}

export type StreamEvent =
  | { type: "meta"; conversation_id: string }
  | { type: "step"; step: AgentStep }
  | { type: "token"; text: string }
  | {
      type: "done";
      answer: string;
      sources: Source[];
      conversation_id: string;
      agent_mode?: ResponseAgentMode;
      agent_steps?: AgentStep[];
    }
  | { type: "error"; message: string };

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(`${API_URL}${path}`, init);
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new Error(`Cannot reach the backend at ${API_URL}. Is uvicorn running?`);
  }
}

/** Turn FastAPI string or Pydantic validation-list `detail` into one readable message. */
async function readErrorMessage(res: Response): Promise<string> {
  const body = await res.json().catch(() => null);
  const d = body && typeof body === "object" ? (body as { detail?: unknown }).detail : undefined;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) {
    return d
      .map((e: { loc?: unknown[]; msg?: string }) => `${e.loc?.slice(-1)[0]}: ${e.msg}`)
      .join("; ");
  }
  return `${res.status} ${res.statusText}`.trim();
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await apiFetch(path, init);
  if (!res.ok) throw new Error(await readErrorMessage(res));
  return res.json() as Promise<T>;
}

const jsonInit = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json; charset=utf-8" },
  body: JSON.stringify(body),
});

export const listDocuments = () => request<DocumentInfo[]>("/documents");

export const deleteDocument = (id: string) =>
  request<{ deleted: string }>(`/documents/${id}`, { method: "DELETE" });

export function uploadFiles(files: File[]) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return request<UploadResult[]>("/upload", { method: "POST", body: form });
}

export const getConfig = () => request<AppConfig>("/config");

export const listConversations = () => request<Conversation[]>("/conversations");

export const getConversation = (id: string) =>
  request<Conversation & { messages: ChatMessage[] }>(`/conversations/${id}`);

export const deleteConversation = (id: string) =>
  request<{ deleted: string }>(`/conversations/${id}`, { method: "DELETE" });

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

/** Link that opens the original file (PDF page / media time) or external web source. */
export function sourceUrl(s: Source): string {
  if (s.source_type === "web" && s.url && /^https?:\/\//i.test(s.url)) return s.url;
  if (s.source_type === "tool" || s.source_type === "web" || !s.doc_id) return "";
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
  agentMode: AgentMode = "auto",
  webSearch?: boolean | null,
): Promise<void> {
  let res: Response;
  try {
    res = await apiFetch("/ask/stream", {
      ...jsonInit("POST", {
        question,
        conversation_id: conversationId,
        // only used when this starts a new conversation
        project_id: conversationId ? null : (projectId ?? null),
        doc_ids: docIds ?? null,
        answer_lang: answerLang,
        agent_mode: agentMode,
        web_search: webSearch ?? null,
      }),
      signal,
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") return;
    throw err;
  }
  if (!res.ok || !res.body) {
    throw new Error(await readErrorMessage(res));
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

export const getModelSettings = () => request<ModelSettingsInfo>("/settings/model");

export const updateModelSettings = (changes: Partial<ModelSettings>) =>
  request<ModelSettingsInfo>("/settings/model", jsonInit("PUT", changes));

export const resetModelSettings = () =>
  request<ModelSettingsInfo>("/settings/model", { method: "DELETE" });
