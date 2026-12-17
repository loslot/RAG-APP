"use client";

import { useMemo, useState } from "react";

import { Check, Copy } from "@/components/icons";
import { highlightCode } from "@/lib/highlight";
import { useLang } from "@/lib/i18n";

/** Scroll smoothly to a cited source card and expand it. */
function jumpToSource(idPrefix: string | undefined, num: string) {
  if (!idPrefix) return;
  const el = document.getElementById(`${idPrefix}-src-${num}`) as HTMLDetailsElement | null;
  if (!el) return;
  el.open = true;
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/** Inline formatting: `code`, **bold** and [1] citation badges (never inside code). */
function Inline({ text, idPrefix }: { text: string; idPrefix?: string }) {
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
        if (/^\[\d+\]$/.test(part)) {
          const num = part.slice(1, -1);
          return (
            <sup key={i}>
              <button
                type="button"
                onClick={() => jumpToSource(idPrefix, num)}
                className="mx-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded bg-accent-soft px-1 text-[0.65rem] font-bold text-accent hover:bg-brand hover:text-on-brand"
              >
                {num}
              </button>
            </sup>
          );
        }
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

export function CopyButton({ text, raw = false, compact = false }: { text: string; raw?: boolean; compact?: boolean }) {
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

const FENCE_RE = /^\s*```\s*([\w+#.-]*)\s*$/;

/** Minimal Markdown: paragraphs, headings, lists, inline code and fenced code blocks. */
export default function AnswerText({ text, idPrefix }: { text: string; idPrefix?: string }) {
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
            <Inline text={item} idPrefix={idPrefix} />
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
            <Inline text={heading[1]} idPrefix={idPrefix} />
          </p>,
        );
      else if (line.trim())
        blocks.push(
          <p key={blocks.length} className="my-2 whitespace-pre-wrap">
            <Inline text={line} idPrefix={idPrefix} />
          </p>,
        );
    }
  }
  flush();
  // A block still open = the answer is streaming in (or the model forgot the closing ```).
  if (code) blocks.push(<CodeBlock key={blocks.length} code={code.lines.join("\n")} language={code.language} />);
  return <div className="[&>*:first-child]:mt-0 [&>*:last-child]:mb-0">{blocks}</div>;
}
