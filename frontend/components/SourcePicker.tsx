"use client";

/**
 * "Search in" picker next to the send button: ask about ALL documents
 * (default) or only the ones you tick. The choice stays for later questions
 * until you change it.
 */

import { useCallback, useEffect, useRef, useState } from "react";

import { Check, ChevronDown, FileIcon, Folder } from "@/components/icons";
import { type DocumentInfo, listDocuments } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import { useLang } from "@/lib/i18n";

export default function SourcePicker() {
  const { t } = useLang();
  const { sourceIds, setSourceIds } = useChat();
  const [open, setOpen] = useState(false);
  const [docs, setDocs] = useState<DocumentInfo[] | null>(null);
  const [filter, setFilter] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  // Load ready documents; forget selected ones that were deleted meanwhile.
  const load = useCallback(() => {
    listDocuments()
      .then((all) => {
        const ready = all.filter((d) => d.status === "ready");
        setDocs(ready);
        setSourceIds((ids) => {
          const kept = ids?.filter((id) => ready.some((d) => d.id === id));
          return kept?.length ? kept : null;
        });
      })
      .catch(() => setDocs([]));
  }, [setSourceIds]);

  useEffect(() => {
    if (open) load();
  }, [open, load]);

  // Close on click outside / Esc.
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function toggle(id: string) {
    const current = sourceIds ?? [];
    const next = current.includes(id) ? current.filter((x) => x !== id) : [...current, id];
    setSourceIds(next.length ? next : null);
  }

  const selectedNames = (sourceIds ?? []).map((id) => docs?.find((d) => d.id === id)?.file_name).filter(Boolean);
  const label = !sourceIds
    ? t.allSources
    : sourceIds.length === 1 && selectedNames[0]
      ? selectedNames[0]!
      : t.nSources(sourceIds.length);
  const shown = (docs ?? []).filter((d) => d.file_name.toLowerCase().includes(filter.trim().toLowerCase()));

  const row = "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-sm hover:bg-hover";

  return (
    <div ref={rootRef} className="relative min-w-0">
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          setFilter("");
        }}
        aria-haspopup="dialog"
        aria-expanded={open}
        title={t.chooseSources}
        className={`flex max-w-56 min-w-0 items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
          sourceIds
            ? "border-brand bg-accent-soft text-accent"
            : "border-line text-muted hover:bg-hover hover:text-ink"
        }`}
      >
        {sourceIds ? <FileIcon width={14} height={14} className="shrink-0" /> : <Folder width={14} height={14} className="shrink-0" />}
        <span className="truncate">{label}</span>
        <ChevronDown width={13} height={13} className={`shrink-0 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={t.sourcesTitle}
          className="absolute bottom-full left-0 z-40 mb-2 w-[min(20rem,calc(100vw-3rem))] rounded-xl border border-line bg-surface p-1.5 shadow-xl"
        >
          <div className="px-2.5 pt-1.5 pb-2">
            <p className="text-sm font-medium">{t.sourcesTitle}</p>
            <p className="text-xs text-muted">{t.sourcesHint}</p>
          </div>

          <button type="button" role="menuitemradio" aria-checked={!sourceIds} onClick={() => setSourceIds(null)} className={row}>
            <Folder width={16} height={16} className="shrink-0 text-faint" />
            <span className="min-w-0 flex-1">
              <span className="block font-medium">{t.allSources}</span>
              <span className="block text-xs text-faint">
                {t.allSourcesHint}
                {docs ? ` · ${docs.length}` : ""}
              </span>
            </span>
            {!sourceIds && <Check width={16} height={16} className="shrink-0 text-accent" />}
          </button>

          <div className="my-1 border-t border-line" />

          {docs && docs.length > 6 && (
            <input
              autoFocus
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder={t.filterDocs}
              className="mx-1 mb-1 w-[calc(100%-0.5rem)] rounded-md border border-line bg-bg px-2 py-1 text-sm focus:border-brand focus:outline-none"
            />
          )}

          <div className="max-h-64 overflow-y-auto">
            {docs === null && <p className="px-2.5 py-2 text-sm text-faint">{t.loading}</p>}
            {docs?.length === 0 && <p className="px-2.5 py-2 text-sm text-faint">{t.noReadyDocs}</p>}
            {shown.map((d) => {
              const checked = sourceIds?.includes(d.id) ?? false;
              return (
                <button
                  key={d.id}
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={checked}
                  onClick={() => toggle(d.id)}
                  className={row}
                >
                  <span
                    className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                      checked ? "border-brand bg-brand text-on-brand" : "border-line"
                    }`}
                  >
                    {checked && <Check width={12} height={12} strokeWidth={3} />}
                  </span>
                  <span className="min-w-0 flex-1 truncate" title={d.file_name}>
                    {d.file_name}
                  </span>
                  <span className="shrink-0 text-xs text-faint uppercase">{d.file_type}</span>
                </button>
              );
            })}
          </div>

          {sourceIds && (
            <>
              <div className="my-1 border-t border-line" />
              <button type="button" onClick={() => setSourceIds(null)} className={`${row} text-muted`}>
                {t.clearSelection}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
