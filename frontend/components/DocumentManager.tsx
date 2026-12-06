"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { FileIcon, Trash, Upload } from "@/components/icons";
import {
  deleteDocument,
  type DocumentInfo,
  getConfig,
  listDocuments,
  uploadFiles,
} from "@/lib/api";
import { useLang } from "@/lib/i18n";

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

const STATUS_STYLE: Record<DocumentInfo["status"], string> = {
  processing: "bg-warn-soft text-warn",
  ready: "bg-ok-soft text-ok",
  error: "bg-danger-soft text-danger",
};

export default function DocumentManager() {
  const { t, lang } = useLang();
  const [docs, setDocs] = useState<DocumentInfo[]>([]);
  const [extensions, setExtensions] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [messages, setMessages] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const refresh = useCallback(() => {
    listDocuments()
      .then((d) => {
        setDocs(d);
        setError(null);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    refresh();
    getConfig()
      .then((c) => setExtensions(c.supported_extensions))
      .catch(() => {});
  }, [refresh]);

  // While any document is still processing, re-check every 2 seconds.
  const anyProcessing = docs.some((d) => d.status === "processing");
  useEffect(() => {
    if (!anyProcessing) return;
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [anyProcessing, refresh]);

  async function handleFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setMessages([]);
    try {
      const results = await uploadFiles(Array.from(fileList));
      setMessages(
        results
          .filter((r) => r.error || r.duplicate)
          .map((r) =>
            r.error
              ? `❌ ${r.file_name}: ${r.error}`
              : `⏭ ${r.file_name}: ${t.alreadyUploaded(r.document?.file_name ?? "")}`,
          ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
      refresh();
    }
  }

  async function remove(doc: DocumentInfo) {
    if (!confirm(t.confirmDeleteDoc(doc.file_name))) return;
    try {
      await deleteDocument(doc.id);
    } catch (e) {
      setError((e as Error).message);
    }
    refresh();
  }

  return (
    <div className="flex-1 overflow-y-auto px-4">
      <div className="mx-auto w-full max-w-3xl pt-4 pb-10">
        <h1 className="font-serif text-3xl">{t.docsTitle}</h1>
        <p className="mt-1 mb-6 text-muted">{t.docsSubtitle}</p>

        {/* Drag & drop upload area */}
        <div
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            handleFiles(e.dataTransfer.files);
          }}
          onClick={() => inputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
            dragging ? "border-brand bg-accent-soft" : "border-line bg-surface hover:border-brand"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={extensions.join(",")}
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />
          <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-accent-soft text-accent">
            <Upload className={uploading ? "animate-bounce" : ""} />
          </span>
          <p className="font-medium">{uploading ? t.uploading : t.dropHere}</p>
          {extensions.length > 0 && (
            <p className="mt-2 max-w-md text-xs leading-5 text-faint">{extensions.join("  ")}</p>
          )}
        </div>

        {messages.map((m) => (
          <p key={m} className="mt-2 text-sm text-muted">
            {m}
          </p>
        ))}
        {error && (
          <p className="mt-3 rounded-xl bg-danger-soft px-4 py-2.5 text-sm text-danger">⚠ {error}</p>
        )}

        {/* Document list */}
        <div className="mt-6 overflow-hidden rounded-2xl border border-line bg-surface">
          <div className="hidden grid-cols-[1fr_7.5rem_4.5rem_5rem_2.5rem] gap-3 border-b border-line px-4 py-2 text-xs font-medium text-faint sm:grid">
            <span>{t.file}</span>
            <span>{t.status}</span>
            <span className="text-right">{t.chunks}</span>
            <span className="text-right">{t.size}</span>
            <span />
          </div>
          {docs.length === 0 && <p className="px-4 py-8 text-center text-faint">{t.noDocs}</p>}
          {docs.map((d) => (
            <div
              key={d.id}
              className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 border-b border-line px-4 py-3 last:border-b-0 sm:grid-cols-[1fr_7.5rem_4.5rem_5rem_2.5rem]"
            >
              <div className="flex min-w-0 items-start gap-2.5">
                <FileIcon className="mt-0.5 shrink-0 text-faint" />
                <div className="min-w-0">
                  <p className="truncate font-medium" title={d.file_name}>
                    {d.file_name}
                  </p>
                  <p className="text-xs text-faint">
                    {d.file_type.toUpperCase()} · {new Date(d.upload_date).toLocaleString(lang === "km" ? "km-KH" : "en-US")}
                  </p>
                  {d.error && <p className="mt-1 text-xs text-danger">{d.error}</p>}
                </div>
              </div>
              <span>
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLE[d.status]}`}>
                  {t.statusLabel[d.status]}
                </span>
              </span>
              <span className="hidden text-right text-sm tabular-nums text-muted sm:block">{d.num_chunks}</span>
              <span className="hidden text-right text-sm tabular-nums text-muted sm:block">
                {formatSize(d.size_bytes)}
              </span>
              <button
                onClick={() => remove(d)}
                className="col-start-2 row-start-1 justify-self-end rounded-md p-1.5 text-faint hover:bg-hover hover:text-danger sm:col-start-auto sm:row-start-auto"
                aria-label={t.delete}
                title={t.delete}
              >
                <Trash width={16} height={16} />
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
