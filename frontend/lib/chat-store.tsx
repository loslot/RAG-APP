"use client";

/**
 * Chat state shared by the sidebar (pinned/recent chats), the chat page,
 * the projects page and the search dialog.
 * It lives in the root layout, so an answer keeps streaming even if you
 * switch to the Documents page and back.
 */

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

import {
  type AgentMode,
  type AppConfig,
  askStream,
  type ChatMessage,
  type Conversation,
  createProject as apiCreateProject,
  deleteConversation,
  deleteProject as apiDeleteProject,
  getConfig,
  getConversation,
  listConversations,
  listProjects,
  type Project,
  updateConversation as apiUpdateConversation,
  updateProject as apiUpdateProject,
} from "@/lib/api";
import { useAgentMode, useAnswerLang, useWebSearchPref } from "@/lib/prefs";

interface ChatContextValue {
  conversations: Conversation[];
  projects: Project[];
  conversationId: string | null;
  /** The open conversation (null for a new, unsent chat). */
  current: Conversation | null;
  /** Project the next NEW chat will be created in. */
  newChatProjectId: string | null;
  /** Documents to search when asking (null = all sources). */
  sourceIds: string[] | null;
  setSourceIds: React.Dispatch<React.SetStateAction<string[] | null>>;
  agentMode: AgentMode;
  setAgentMode: (mode: AgentMode) => void;
  webSearch: boolean;
  setWebSearch: (enabled: boolean) => void;
  serverConfig: AppConfig | null;
  /** Project shown on the Projects page (null = list of all projects). */
  viewProjectId: string | null;
  setViewProjectId: (id: string | null) => void;
  messages: ChatMessage[];
  busy: boolean;
  error: string | null;
  send: (question: string) => Promise<void>;
  stop: () => void;
  openConversation: (id: string) => Promise<void>;
  newChat: (projectId?: string | null) => void;
  removeConversation: (id: string) => Promise<void>;
  updateConversation: (
    id: string,
    changes: Partial<Pick<Conversation, "title" | "pinned" | "project_id">>,
  ) => Promise<void>;
  createProject: (name: string, description?: string) => Promise<Project | null>;
  updateProject: (id: string, changes: Partial<Pick<Project, "name" | "description">>) => Promise<void>;
  deleteProject: (id: string) => Promise<void>;
  dismissError: () => void;
}

const ChatContext = createContext<ChatContextValue | null>(null);

export function ChatProvider({ children }: { children: React.ReactNode }) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [newChatProjectId, setNewChatProjectId] = useState<string | null>(null);
  const [viewProjectId, setViewProjectId] = useState<string | null>(null);
  const [sourceIds, setSourceIds] = useState<string[] | null>(null);
  const [answerLang] = useAnswerLang();
  const [agentMode, setAgentMode] = useAgentMode();
  const [webSearchPref, setWebSearchPref] = useWebSearchPref();
  const [serverConfig, setServerConfig] = useState<AppConfig | null>(null);
  const webSearch = webSearchPref === "on";
  const setWebSearch = useCallback(
    (enabled: boolean) => setWebSearchPref(enabled ? "on" : "off"),
    [setWebSearchPref],
  );
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const refresh = useCallback(() => {
    Promise.all([listConversations(), listProjects()])
      .then(([convs, projs]) => {
        setConversations(convs);
        setProjects(projs);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(refresh, [refresh]);
  useEffect(() => {
    getConfig()
      .then(setServerConfig)
      .catch(() => {});
  }, []);

  const stop = useCallback(() => abortRef.current?.abort(), []);

  const newChat = useCallback((projectId: string | null = null) => {
    abortRef.current?.abort();
    setNewChatProjectId(projectId);
    setConversationId(null);
    setMessages([]);
    setError(null);
  }, []);

  const openConversation = useCallback(async (id: string) => {
    abortRef.current?.abort();
    setError(null);
    try {
      const conv = await getConversation(id);
      setConversationId(id);
      setMessages(conv.messages);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  const removeConversation = useCallback(
    async (id: string) => {
      try {
        await deleteConversation(id);
      } catch (e) {
        setError((e as Error).message);
      }
      if (id === conversationId) newChat();
      refresh();
    },
    [conversationId, newChat, refresh],
  );

  const updateConversation = useCallback(
    async (id: string, changes: Partial<Pick<Conversation, "title" | "pinned" | "project_id">>) => {
      // Show the change at once; the refresh afterwards confirms (or undoes) it.
      setConversations((prev) => prev.map((c) => (c.id === id ? { ...c, ...changes } : c)));
      try {
        await apiUpdateConversation(id, changes);
      } catch (e) {
        setError((e as Error).message);
      }
      refresh();
    },
    [refresh],
  );

  const createProject = useCallback(
    async (name: string, description = "") => {
      try {
        const p = await apiCreateProject(name, description);
        refresh();
        return p;
      } catch (e) {
        setError((e as Error).message);
        return null;
      }
    },
    [refresh],
  );

  const updateProject = useCallback(
    async (id: string, changes: Partial<Pick<Project, "name" | "description">>) => {
      try {
        await apiUpdateProject(id, changes);
      } catch (e) {
        setError((e as Error).message);
      }
      refresh();
    },
    [refresh],
  );

  const deleteProject = useCallback(
    async (id: string) => {
      try {
        await apiDeleteProject(id);
      } catch (e) {
        setError((e as Error).message);
      }
      if (newChatProjectId === id) setNewChatProjectId(null);
      if (viewProjectId === id) setViewProjectId(null);
      refresh();
    },
    [newChatProjectId, viewProjectId, refresh],
  );

  /** Update the last (assistant) message while tokens arrive. */
  function updateLast(fn: (m: ChatMessage) => ChatMessage) {
    setMessages((prev) => [...prev.slice(0, -1), fn(prev[prev.length - 1])]);
  }

  async function send(raw: string) {
    const question = raw.trim();
    if (!question || busy) return;
    setError(null);
    setBusy(true);
    setMessages((prev) => [
      ...prev,
      { role: "user", content: question, sources: [] },
      { role: "assistant", content: "", sources: [], agent_steps: [] },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;
    const allowWeb = serverConfig?.agent_web_search === false ? false : webSearch;
    const effectiveMode: AgentMode =
      serverConfig?.agent_enabled === false ? "rag" : agentMode;

    try {
      await askStream(
        question,
        conversationId,
        (event) => {
          switch (event.type) {
            case "meta":
              setConversationId(event.conversation_id);
              refresh(); // show the new chat in the sidebar right away
              break;
            case "step":
              updateLast((m) => ({
                ...m,
                agent_mode: event.step.mode,
                agent_steps: [...(m.agent_steps ?? []), event.step],
              }));
              break;
            case "token":
              updateLast((m) => ({ ...m, content: m.content + event.text }));
              break;
            case "done":
              updateLast((m) => ({
                ...m,
                content: event.answer,
                sources: event.sources,
                agent_mode: event.agent_mode ?? m.agent_mode,
                agent_steps: event.agent_steps ?? m.agent_steps,
              }));
              break;
            case "error":
              setError(event.message);
              break;
          }
        },
        controller.signal,
        newChatProjectId,
        sourceIds,
        answerLang,
        effectiveMode,
        allowWeb,
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      // Remove an empty assistant bubble (stopped or failed before any text).
      setMessages((prev) =>
        prev.filter((m, i) => !(i === prev.length - 1 && m.role === "assistant" && !m.content)),
      );
      setBusy(false);
      refresh();
    }
  }

  return (
    <ChatContext
      value={{
        conversations,
        projects,
        conversationId,
        current: conversations.find((c) => c.id === conversationId) ?? null,
        newChatProjectId,
        viewProjectId,
        setViewProjectId,
        sourceIds,
        setSourceIds,
        agentMode,
        setAgentMode,
        webSearch,
        setWebSearch,
        serverConfig,
        messages,
        busy,
        error,
        send,
        stop,
        openConversation,
        newChat,
        removeConversation,
        updateConversation,
        createProject,
        updateProject,
        deleteProject,
        dismissError: () => setError(null),
      }}
    >
      {children}
    </ChatContext>
  );
}

export function useChat(): ChatContextValue {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error("useChat must be used inside <ChatProvider>");
  return ctx;
}
