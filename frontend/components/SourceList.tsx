"use client";

import { FileIcon } from "@/components/icons";
import { type Source, sourceUrl } from "@/lib/api";
import { useLang } from "@/lib/i18n";

/** Shows where an answer came from: file + page/slide/timestamp + snippet. */
export default function SourceList({ sources }: { sources: Source[] }) {
  const { t } = useLang();
  if (sources.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="mb-1.5 text-xs font-medium text-faint">{t.sources}</p>
      <div className="space-y-1.5">
        {sources.map((s) => (
          <details
            key={`${s.doc_id}-${s.n}`}
            className="group/src rounded-xl border border-line bg-surface text-sm open:shadow-sm"
          >
            <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2">
              <span className="flex h-5 min-w-5 items-center justify-center rounded bg-accent-soft px-1 text-xs font-bold text-accent">
                {s.n}
              </span>
              <FileIcon className="shrink-0 text-faint" width={15} height={15} />
              <a
                href={sourceUrl(s)}
                target="_blank"
                rel="noreferrer"
                className="truncate font-medium hover:text-accent hover:underline"
                onClick={(e) => e.stopPropagation()}
              >
                {s.file_name}
              </a>
              <span className="shrink-0 text-muted">· {s.location}</span>
              <span className="ml-auto shrink-0 text-xs text-faint tabular-nums">
                {Math.round(s.score * 100)}%
              </span>
            </summary>
            <p className="border-t border-line px-3 py-2 whitespace-pre-wrap text-muted">{s.snippet}…</p>
          </details>
        ))}
      </div>
    </div>
  );
}
