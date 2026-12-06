"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { ArrowUp, Check, Copy, ProjectIcon, Romdoul, StopSquare } from "@/components/icons";
import SourceList from "@/components/SourceList";
import SourcePicker from "@/components/SourcePicker";
import { useChat } from "@/lib/chat-store";
import { highlightCode } from "@/lib/highlight";
import { useLang } from "@/lib/i18n";

/** Inline formatting: `code`, **bold** and [1] citation badges (never inside code). */
function Inline({ text }: { text: string }) {
  const parts = text.split(/(`[^`\n]+`|\*\*[^*]+\*\*|\[\d+\])/g);
  return (
    <>
      {parts.map((part, i) => {
        if (/^`[^`\n]+`$/.test(part))
          return (
            <code key={i} className="rounded-md border border-line bg-sidebar px-1.5 py-0.5 font-mono text-[0.86em]">
              {part.slice(1, -1)}
            </code>
          );
        if (/^\[\d+\]$/.test(part))
          return (
            <sup
              key={i}
              className="mx-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded bg-accent-soft px-1 text-[0.65rem] font-bold text-accent"
            >
              {part.slice(1, -1)}
            </sup>
          );
        if (part.startsWith("**") && part.endsWith("**"))
          return <strong key={i}>{part.slice(2, -2)}</strong>;
        return part;
      })}
    </>
  );
}

/**
 * A fenced ```code``` block, like in an editor: syntax colours, language
 * label, its own Copy button, monospace, scrolls sideways.
 */
function CodeBlock({ code, language }: { code: string; language: string }) {
  const { html, language: detected } = useMemo(() => highlightCode(code, language), [code, language]);
  return (
    <div className="my-3 overflow-hidden rounded-xl border border-line bg-sidebar">
      <div className="flex items-center justify-between border-b border-line px-3 py-1">
        <span className="font-mono text-xs text-muted">{language || detected || "code"}</span>
        <CopyButton text={code} raw compact />
      </div>
      <pre className="overflow-x-auto px-4 py-3 font-mono text-[13px] leading-6">
        {/* highlight.js escapes the code, so this HTML only contains its <span> colours */}
        <code className="hljs" dangerouslySetInnerHTML={{ __html: html }} />
      </pre>
    </div>
  );
}

const FENCE_RE = /^\s*```\s*([\w+#.-]*)\s*$/;

/** Minimal Markdown: paragraphs, headings, lists, inline code and fenced code blocks. */
function AnswerText({ text }: { text: string }) {
  const blocks: React.ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let code: { language: string; lines: string[] } | null = null;

  const flush = () => {
    if (!list) return;
    const Tag = list.ordered ? "ol" : "ul";
    blocks.push(
      <Tag
        key={blocks.length}
        className={`my-2 space-y-1 pl-6 ${list.ordered ? "list-decimal" : "list-disc"} marker:text-faint`}
      >
        {list.items.map((item, i) => (
          <li key={i}>
            <Inline text={item} />
          </li>
        ))}
      </Tag>,
    );
    list = null;
  };

  for (const line of text.split("\n")) {
    const fence = line.match(FENCE_RE);
    if (code) {
      // Inside a code block: keep every line exactly as written.
      if (fence && !fence[1]) {
        blocks.push(<CodeBlock key={blocks.length} code={code.lines.join("\n")} language={code.language} />);
        code = null;
      } else code.lines.push(line);
      continue;
    }
    if (fence) {
      flush();
      code = { language: fence[1], lines: [] };
      continue;
    }
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    const heading = line.match(/^#{1,4}\s+(.*)$/);
    if (bullet || numbered) {
      const ordered = Boolean(numbered);
      if (list && list.ordered !== ordered) flush();
      list ??= { ordered, items: [] };
      list.items.push((bullet ?? numbered)![1]);
    } else {
      flush();
      if (heading)
        blocks.push(
          <p key={blocks.length} className="mt-3 mb-1 font-semibold">
            <Inline text={heading[1]} />
          </p>,
        );
      else if (line.trim())
        blocks.push(
          <p key={blocks.length} className="my-2 whitespace-pre-wrap">
            <Inline text={line} />
          </p>,
        );
    }
  }
  flush();
  // A block still open = the answer is streaming in (or the model forgot the closing ```).
  if (code) blocks.push(<CodeBlock key={blocks.length} code={code.lines.join("\n")} language={code.language} />);
  return <div className="[&>*:first-child]:mt-0 [&>*:last-child]:mb-0">{blocks}</div>;
}

/** Copy text; falls back to execCommand where the Clipboard API is blocked (plain http on a LAN IP). */
async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  }
}

/**
 * Answer as clean text for copying: drop [1] markers and **bold** marks,
 * but never touch code (`arr[1]` must stay `arr[1]`). Code fences are kept.
 */
function plainAnswer(text: string): string {
  return text
    .split(/(```[\s\S]*?(?:```|$)|`[^`\n]*`)/g)
    .map((part, i) =>
      i % 2 === 1 ? part : part.replace(/\s*\[\d+\]/g, "").replace(/\*\*([^*]+)\*\*/g, "$1"),
    )
    .join("")
    .trim();
}

function CopyButton({ text, raw = false, compact = false }: { text: string; raw?: boolean; compact?: boolean }) {
  const { t } = useLang();
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={async () => {
        if (await copyText(raw ? text : plainAnswer(text))) {
          setCopied(true);
          setTimeout(() => setCopied(false), 1800);
        }
      }}
      className={
        compact
          ? `inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs transition-colors ${
              copied ? "text-accent" : "text-muted hover:bg-hover hover:text-ink"
            }`
          : `inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
              copied
                ? "border-brand bg-accent-soft text-accent"
                : "border-line text-muted hover:bg-hover hover:text-ink"
            }`
      }
      aria-live="polite"
    >
      {copied ? <Check width={14} height={14} /> : <Copy width={14} height={14} />}
      {copied ? t.copied : t.copy}
    </button>
  );
}

function Composer({ big }: { big: boolean }) {
  const { t } = useLang();
  const { send, stop, busy, messages } = useChat();
  const [input, setInput] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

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
      <div className="flex items-center justify-between gap-2 px-3 pb-2.5">
        <div className="flex min-w-0 items-center gap-3">
          <SourcePicker />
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
  const { messages, busy, projects, newChatProjectId } = useChat();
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
                    <AnswerText text={m.content} />
                  ) : (
                    <span className="animate-pulse text-muted">{t.thinking}</span>
                  )}
                  {/* Copy sits right under the answer text, before the sources. */}
                  {m.content && !(busy && i === messages.length - 1) && (
                    <div className="mt-2">
                      <CopyButton text={m.content} />
                    </div>
                  )}
                  <SourceList sources={m.sources} />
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
