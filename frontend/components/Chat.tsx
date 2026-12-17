"use client";

import { useEffect, useRef, useState } from "react";

import AgentSteps from "@/components/AgentSteps";
import AnswerText, { CopyButton } from "@/components/AnswerText";
import { ArrowUp, Globe, ProjectIcon, Romdoul, Sparkles, StopSquare } from "@/components/icons";
import SourceList from "@/components/SourceList";
import SourcePicker from "@/components/SourcePicker";
import type { AgentMode } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import { useLang } from "@/lib/i18n";

function Composer({ big }: { big: boolean }) {
  const { t } = useLang();
  const {
    send,
    stop,
    busy,
    messages,
    agentMode,
    setAgentMode,
    webSearch,
    setWebSearch,
    serverConfig,
  } = useChat();
  const [input, setInput] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  const agentEnabled = serverConfig?.agent_enabled ?? true;
  const serverWebEnabled = serverConfig?.agent_web_search ?? true;
  const webAvailable = agentEnabled && serverWebEnabled && agentMode !== "rag";

  // Grow the textarea with its content (up to ~8 lines).
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 220)}px`;
  }, [input]);

  function submit() {
    if (!input.trim() || busy) return;
    send(input);
    setInput("");
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
      className="rounded-2xl border border-line bg-surface shadow-[0_2px_12px_rgba(0,0,0,0.05)] transition-shadow focus-within:shadow-[0_2px_18px_rgba(0,0,0,0.09)]"
    >
      <textarea
        ref={ref}
        autoFocus
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => {
          // Enter = send, Shift+Enter = new line.
          // isComposing: don't send while a Khmer/IME keyboard is composing.
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            submit();
          }
        }}
        rows={big ? 2 : 1}
        placeholder={messages.length ? t.placeholderReply : t.placeholder}
        className="block w-full resize-none bg-transparent px-4 pt-3.5 pb-1 text-[15px] placeholder:text-faint focus:outline-none"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 pb-2.5">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <SourcePicker />
          {agentEnabled && (
            <div
              role="radiogroup"
              aria-label={t.agentMode}
              title={t.agentModeHint}
              className="flex items-center rounded-lg border border-line bg-bg p-0.5 text-xs"
            >
              {(["auto", "rag", "agent"] as AgentMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  role="radio"
                  aria-checked={agentMode === mode}
                  onClick={() => setAgentMode(mode)}
                  className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 font-medium transition-colors ${
                    agentMode === mode
                      ? "bg-accent-soft text-accent"
                      : "text-muted hover:text-ink"
                  }`}
                >
                  {mode === "agent" && <Sparkles width={11} height={11} />}
                  {t.agentModeLabel[mode]}
                </button>
              ))}
            </div>
          )}
          {agentEnabled && serverWebEnabled && (
            <button
              type="button"
              aria-pressed={webSearch}
              disabled={!webAvailable}
              onClick={() => setWebSearch(!webSearch)}
              title={t.webSearchHint}
              className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-xs font-medium transition-colors disabled:opacity-40 ${
                webSearch && webAvailable
                  ? "border-brand bg-accent-soft text-accent"
                  : "border-line text-muted hover:bg-hover hover:text-ink"
              }`}
            >
              <Globe width={13} height={13} />
              <span>{t.webSearch}</span>
            </button>
          )}
          <span className="hidden truncate text-xs text-faint lg:inline">{t.hint}</span>
        </div>
        {busy ? (
          <button
            type="button"
            onClick={stop}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-ink text-bg hover:opacity-85"
            aria-label={t.stop}
            title={t.stop}
          >
            <StopSquare width={16} height={16} />
          </button>
        ) : (
          <button
            type="submit"
            disabled={!input.trim()}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand text-on-brand hover:bg-brand-hover disabled:opacity-40"
            aria-label={t.send}
            title={t.send}
          >
            <ArrowUp width={16} height={16} />
          </button>
        )}
      </div>
    </form>
  );
}

function ErrorBanner() {
  const { error, dismissError } = useChat();
  if (!error) return null;
  return (
    <div className="mb-3 flex items-start gap-3 rounded-xl bg-danger-soft px-4 py-2.5 text-sm text-danger">
      <span className="flex-1">⚠ {error}</span>
      <button onClick={dismissError} className="opacity-70 hover:opacity-100" aria-label="Dismiss">
        ✕
      </button>
    </div>
  );
}

export default function ChatView() {
  const { t } = useLang();
  const { messages, busy, projects, newChatProjectId, agentMode } = useChat();
  const project = projects.find((p) => p.id === newChatProjectId);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Keep the newest message in view while the answer streams in.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  // Empty chat: greeting + composer in the middle of the page.
  if (messages.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center px-4 pb-[12vh]">
        <div className="w-full max-w-2xl">
          <h1 className="mb-2 flex items-center justify-center gap-3 text-center font-serif text-3xl text-ink sm:text-4xl">
            <Romdoul className="shrink-0" width={44} height={44} />
            {t.greeting}
          </h1>
          <p className="mb-7 text-center text-muted">{t.greetingSub}</p>
          {project && (
            <p className="mb-3 flex items-center justify-center gap-1.5 text-sm text-accent">
              <ProjectIcon width={15} height={15} /> {t.inProject(project.name)}
            </p>
          )}
          <ErrorBanner />
          <Composer big />
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="flex-1 overflow-y-auto px-4">
        <div className="mx-auto max-w-3xl space-y-6 pt-4 pb-8">
          {messages.map((m, i) =>
            m.role === "user" ? (
              <div key={i} className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl bg-user px-4 py-2.5 whitespace-pre-wrap">{m.content}</div>
              </div>
            ) : (
              <div key={i} className="group flex gap-3">
                <Romdoul
                  className={`mt-0.5 shrink-0 ${busy && i === messages.length - 1 ? "bloom-spin" : ""}`}
                  width={24}
                  height={24}
                />
                <div className="min-w-0 flex-1 text-[15.5px]">
                  {m.content ? (
                    <AnswerText text={m.content} idPrefix={`msg-${i}`} />
                  ) : (
                    <span className="animate-pulse text-muted">
                      {m.agent_steps?.length
                        ? m.agent_steps[m.agent_steps.length - 1].detail
                        : agentMode === "agent"
                          ? t.agentThinkingLive
                          : t.thinking}
                    </span>
                  )}
                  {/* Copy sits right under the answer text, before steps and sources. */}
                  {m.content && !(busy && i === messages.length - 1) && (
                    <div className="mt-2">
                      <CopyButton text={m.content} />
                    </div>
                  )}
                  <AgentSteps
                    mode={m.agent_mode}
                    steps={m.agent_steps}
                    streaming={busy && i === messages.length - 1}
                  />
                  <SourceList sources={m.sources} idPrefix={`msg-${i}`} />
                </div>
              </div>
            ),
          )}
          <div ref={bottomRef} />
        </div>
      </div>
      <div className="px-4 pb-3">
        <div className="mx-auto max-w-3xl">
          <ErrorBanner />
          <Composer big={false} />
          <p className="mt-2 text-center text-xs text-faint">{t.disclaimer}</p>
        </div>
      </div>
    </>
  );
}
