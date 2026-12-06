"use client";

/**
 * Search chats by title and message text (Ctrl/⌘+K).
 * Empty box = most recent chats. ↑/↓ to move, Enter to open.
 */

import { useEffect, useRef, useState } from "react";

import { Chat, Search } from "@/components/icons";
import { type Conversation, type SearchResult, searchConversations } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import { useLang } from "@/lib/i18n";

/** Wrap matches of `query` in <mark>. */
function Highlight({ text, query }: { text: string; query: string }) {
  const q = query.trim();
  if (!q) return <>{text}</>;
  const parts: React.ReactNode[] = [];
  const lower = text.toLowerCase();
  const needle = q.toLowerCase();
  let i = 0;
  for (let at = lower.indexOf(needle); at !== -1; at = lower.indexOf(needle, i)) {
    parts.push(text.slice(i, at));
    parts.push(
      <mark key={at} className="rounded-sm bg-accent-soft px-0.5 text-ink">
        {text.slice(at, at + q.length)}
      </mark>,
    );
    i = at + q.length;
  }
  parts.push(text.slice(i));
  return <>{parts}</>;
}

function SearchBody({ onOpen }: { onOpen: (id: string) => void }) {
  const { t, lang } = useLang();
  const { conversations, projects } = useChat();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null); // null = show recents
  const [active, setActive] = useState(0);
  const listRef = useRef<HTMLUListElement>(null);

  // Search 200 ms after typing stops; cancel the previous request.
  useEffect(() => {
    const q = query.trim();
    if (!q) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      searchConversations(q, controller.signal)
        .then((r) => {
          setResults(r);
          setActive(0);
        })
        .catch(() => {
          if (!controller.signal.aborted) setResults([]);
        });
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  const items: (Conversation & { snippet?: string })[] = query.trim()
    ? (results ?? [])
    : conversations.slice(0, 12);
  const projectName = (id: string | null) => projects.find((p) => p.id === id)?.name;

  useEffect(() => {
    listRef.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  return (
    <>
      <div className="flex items-center gap-3 border-b border-line px-4">
        <Search className="shrink-0 text-faint" />
        <input
          autoFocus
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            if (!e.target.value.trim()) setResults(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setActive((a) => Math.min(a + 1, items.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setActive((a) => Math.max(a - 1, 0));
            } else if (e.key === "Enter" && !e.nativeEvent.isComposing && items[active]) {
              e.preventDefault();
              onOpen(items[active].id);
            }
          }}
          placeholder={t.searchPlaceholder}
          aria-label={t.search}
          className="h-13 flex-1 bg-transparent text-[15px] placeholder:text-faint focus:outline-none"
        />
        <kbd className="hidden rounded border border-line px-1.5 text-xs text-faint sm:block">Esc</kbd>
      </div>

      <div className="max-h-[min(60vh,28rem)] overflow-y-auto p-2">
        {!query.trim() && items.length > 0 && (
          <p className="px-2.5 pt-1 pb-1.5 text-xs font-medium text-faint">{t.searchRecent}</p>
        )}
        {items.length === 0 && (query.trim() ? results !== null : true) && (
          <p className="px-3 py-8 text-center text-sm text-faint">{t.searchNoResults}</p>
        )}
        <ul ref={listRef} role="listbox" aria-label={t.search}>
          {items.map((c, i) => (
            <li key={c.id} data-index={i} role="option" aria-selected={i === active}>
              <button
                onMouseMove={() => setActive(i)}
                onClick={() => onOpen(c.id)}
                className={`flex w-full items-start gap-3 rounded-lg px-2.5 py-2 text-left ${
                  i === active ? "bg-hover" : ""
                }`}
              >
                <Chat width={16} height={16} className="mt-1 shrink-0 text-faint" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">
                    <Highlight text={c.title} query={query} />
                  </span>
                  {c.snippet && (
                    <span className="line-clamp-2 text-xs text-muted">
                      <Highlight text={c.snippet} query={query} />
                    </span>
                  )}
                </span>
                <span className="mt-0.5 shrink-0 text-right text-xs text-faint">
                  {projectName(c.project_id) && <span className="block max-w-28 truncate">{projectName(c.project_id)}</span>}
                  {new Date(c.updated_at).toLocaleDateString(lang === "km" ? "km-KH" : "en-US", {
                    month: "short",
                    day: "numeric",
                  })}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}

export default function SearchDialog({
  open,
  onClose,
  onOpenConversation,
}: {
  open: boolean;
  onClose: () => void;
  onOpenConversation: (id: string) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
      className="mx-auto mt-[12vh] w-[calc(100%-2rem)] max-w-xl overflow-hidden rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl backdrop:bg-black/40"
    >
      {/* Re-mounted on every open, so the box starts empty. */}
      {open && (
        <SearchBody
          onOpen={(id) => {
            onClose();
            onOpenConversation(id);
          }}
        />
      )}
    </dialog>
  );
}
