"use client";

import { ChevronRight, Globe, Sparkles, Wrench } from "@/components/icons";
import type { AgentStep, ResponseAgentMode } from "@/lib/api";
import { useLang } from "@/lib/i18n";

const MODE_STYLE: Record<ResponseAgentMode, string> = {
  rag: "border-line bg-sidebar text-muted",
  agent: "border-brand/40 bg-accent-soft text-accent",
  web: "border-brand/50 bg-accent-soft text-accent",
};

/** Displays the execution mode badge (RAG / Agent / Web) and collapsible ReAct trace steps. */
export default function AgentSteps({
  mode,
  steps,
  streaming = false,
}: {
  mode?: ResponseAgentMode;
  steps?: AgentStep[];
  streaming?: boolean;
}) {
  const { t } = useLang();
  const list = steps ?? [];
  if (list.length === 0 && !mode) return null;

  const badgeMode = mode ?? list[list.length - 1]?.mode ?? "rag";
  const usedTools = list.some((s) => s.node === "tool_call" || s.stage === "tool_call");

  return (
    <div className="mt-2.5">
      <details open={streaming && usedTools} className="group/steps rounded-xl border border-line bg-surface text-xs">
        <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-1.5 text-muted hover:text-ink">
          <ChevronRight
            width={13}
            height={13}
            className="shrink-0 text-faint transition-transform group-open/steps:rotate-90"
          />
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${MODE_STYLE[badgeMode]}`}
          >
            {badgeMode === "web" ? (
              <Globe width={11} height={11} />
            ) : badgeMode === "agent" ? (
              <Sparkles width={11} height={11} />
            ) : null}
            {t.modeBadge[badgeMode]}
          </span>
          {list.length > 0 && <span>{t.agentStepsCount(list.length)}</span>}
          {streaming && list.length > 0 && (
            <span className="ml-auto truncate text-faint">{list[list.length - 1].detail}</span>
          )}
        </summary>
        {list.length > 0 && (
          <ol className="space-y-1.5 border-t border-line px-3 py-2.5">
            {list.map((s, idx) => (
              <li key={idx} className="flex items-start gap-2 text-muted">
                <span className="mt-0.5 shrink-0 rounded bg-sidebar px-1.5 py-0.5 font-mono text-[10px] text-faint">
                  {t.agentStage[s.stage] ?? s.stage}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {s.tool && (
                      <span className="inline-flex items-center gap-1 rounded bg-accent-soft px-1.5 py-0.5 font-mono text-[11px] text-accent">
                        <Wrench width={10} height={10} />
                        {s.tool}
                      </span>
                    )}
                    <span className="text-ink">{s.detail}</span>
                  </div>
                  {s.query && (
                    <p className="mt-0.5 truncate font-mono text-[11px] text-faint">
                      query: {s.query}
                    </p>
                  )}
                  {s.urls && s.urls.length > 0 && (
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {s.urls
                        .filter((u) => /^https?:\/\//i.test(u.url))
                        .map((u, ui) => (
                          <a
                            key={ui}
                            href={u.url}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex max-w-52 items-center gap-1 truncate rounded border border-line bg-sidebar px-1.5 py-0.5 text-[11px] text-muted hover:text-accent"
                            title={u.title || u.url}
                          >
                            <Globe width={10} height={10} className="shrink-0" />
                            <span className="truncate">{u.domain || u.title || u.url}</span>
                          </a>
                        ))}
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ol>
        )}
      </details>
    </div>
  );
}
