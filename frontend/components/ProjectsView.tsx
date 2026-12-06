"use client";

/**
 * Projects page: a list of projects, and one project's chats.
 * A project groups related conversations (like a folder).
 */

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ConversationMenu, RenameInput } from "@/components/ConversationMenu";
import { ArrowLeft, Chat, Pencil, Plus, ProjectIcon, Trash } from "@/components/icons";
import type { Project } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import { useLang } from "@/lib/i18n";

const input =
  "w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm placeholder:text-faint focus:border-brand focus:outline-none";

function ProjectForm({
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initial?: Pick<Project, "name" | "description">;
  submitLabel: string;
  onSubmit: (name: string, description: string) => Promise<void>;
  onCancel: () => void;
}) {
  const { t } = useLang();
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [busy, setBusy] = useState(false);
  return (
    <form
      className="space-y-3 rounded-2xl border border-line bg-surface p-4"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!name.trim()) return;
        setBusy(true);
        await onSubmit(name.trim(), description.trim());
        setBusy(false);
      }}
      onKeyDown={(e) => e.key === "Escape" && onCancel()}
    >
      <label className="block">
        <span className="mb-1 block text-sm font-medium">{t.projectName}</span>
        <input
          autoFocus
          value={name}
          maxLength={80}
          onChange={(e) => setName(e.target.value)}
          placeholder={t.projectNamePlaceholder}
          className={input}
        />
      </label>
      <textarea
        value={description}
        maxLength={1000}
        rows={2}
        onChange={(e) => setDescription(e.target.value)}
        placeholder={t.projectDescription}
        aria-label={t.projectDescription}
        className={`${input} resize-none`}
      />
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="rounded-lg px-3 py-2 text-sm text-muted hover:bg-hover hover:text-ink">
          {t.cancel}
        </button>
        <button
          type="submit"
          disabled={!name.trim() || busy}
          className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-on-brand hover:bg-brand-hover disabled:opacity-40"
        >
          {submitLabel}
        </button>
      </div>
    </form>
  );
}

function ProjectList() {
  const { t, lang } = useLang();
  const { projects, createProject, setViewProjectId } = useChat();
  const [creating, setCreating] = useState(false);

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-serif text-3xl">{t.projects}</h1>
          <p className="mt-1 text-muted">{t.projectsSubtitle}</p>
        </div>
        {!creating && (
          <button
            onClick={() => setCreating(true)}
            className="flex items-center gap-1.5 rounded-lg bg-brand px-3.5 py-2 text-sm font-semibold text-on-brand hover:bg-brand-hover"
          >
            <Plus width={16} height={16} /> {t.newProject}
          </button>
        )}
      </div>

      {creating && (
        <div className="mt-5">
          <ProjectForm
            submitLabel={t.createProject}
            onCancel={() => setCreating(false)}
            onSubmit={async (name, description) => {
              const p = await createProject(name, description);
              if (p) {
                setCreating(false);
                setViewProjectId(p.id);
              }
            }}
          />
        </div>
      )}

      {projects.length === 0 && !creating && (
        <div className="mt-8 rounded-2xl border border-dashed border-line px-6 py-12 text-center text-muted">
          <ProjectIcon width={28} height={28} className="mx-auto mb-2 text-faint" />
          {t.noProjects}
        </div>
      )}

      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        {projects.map((p) => (
          <button
            key={p.id}
            onClick={() => setViewProjectId(p.id)}
            className="flex flex-col rounded-2xl border border-line bg-surface p-4 text-left transition-colors hover:border-brand"
          >
            <span className="flex items-center gap-2 font-medium">
              <ProjectIcon width={17} height={17} className="shrink-0 text-accent" />
              <span className="truncate">{p.name}</span>
            </span>
            {p.description && <span className="mt-1 line-clamp-2 text-sm text-muted">{p.description}</span>}
            <span className="mt-auto pt-3 text-xs text-faint">
              {t.chatCount(p.conversation_count)} ·{" "}
              {new Date(p.updated_at).toLocaleDateString(lang === "km" ? "km-KH" : "en-US")}
            </span>
          </button>
        ))}
      </div>
    </>
  );
}

function ProjectDetail({ project }: { project: Project }) {
  const { t, lang } = useLang();
  const router = useRouter();
  const { conversations, newChat, openConversation, updateConversation, updateProject, deleteProject, setViewProjectId } =
    useChat();
  const [editing, setEditing] = useState(false);
  const [renaming, setRenaming] = useState<string | null>(null);
  const chats = conversations.filter((c) => c.project_id === project.id);

  return (
    <>
      <button
        onClick={() => setViewProjectId(null)}
        className="mb-4 flex items-center gap-1.5 text-sm text-muted hover:text-ink"
      >
        <ArrowLeft width={16} height={16} /> {t.backToProjects}
      </button>

      {editing ? (
        <ProjectForm
          initial={project}
          submitLabel={t.save2}
          onCancel={() => setEditing(false)}
          onSubmit={async (name, description) => {
            await updateProject(project.id, { name, description });
            setEditing(false);
          }}
        />
      ) : (
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="flex items-center gap-2.5 font-serif text-3xl">
              <ProjectIcon width={26} height={26} className="shrink-0 text-accent" />
              <span className="truncate">{project.name}</span>
            </h1>
            {project.description && <p className="mt-1 whitespace-pre-wrap text-muted">{project.description}</p>}
          </div>
          <div className="flex shrink-0 gap-1">
            <button
              onClick={() => setEditing(true)}
              className="rounded-md p-2 text-muted hover:bg-hover hover:text-ink"
              aria-label={t.editProject}
              title={t.editProject}
            >
              <Pencil width={17} height={17} />
            </button>
            <button
              onClick={() => {
                if (confirm(t.confirmDeleteProject(project.name))) deleteProject(project.id);
              }}
              className="rounded-md p-2 text-muted hover:bg-hover hover:text-danger"
              aria-label={t.deleteProject}
              title={t.deleteProject}
            >
              <Trash width={17} height={17} />
            </button>
          </div>
        </div>
      )}

      <button
        onClick={() => {
          newChat(project.id);
          router.push("/");
        }}
        className="mt-6 flex w-full items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3.5 text-left text-muted transition-colors hover:border-brand hover:text-ink"
      >
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand text-on-brand">
          <Plus width={15} height={15} />
        </span>
        {t.newChatInProject}
      </button>

      <div className="mt-6 overflow-hidden rounded-2xl border border-line bg-surface">
        {chats.length === 0 && <p className="px-4 py-8 text-center text-faint">{t.projectEmpty}</p>}
        {chats.map((c) => (
          <div key={c.id} className="group flex items-center gap-3 border-b border-line px-4 py-2.5 last:border-b-0">
            <Chat width={16} height={16} className="shrink-0 text-faint" />
            {renaming === c.id ? (
              <RenameInput
                initial={c.title}
                className="flex-1"
                onDone={(title) => {
                  setRenaming(null);
                  if (title) updateConversation(c.id, { title });
                }}
              />
            ) : (
              <button
                onClick={() => {
                  openConversation(c.id);
                  router.push("/");
                }}
                className="min-w-0 flex-1 text-left"
              >
                <span className="block truncate font-medium">{c.title}</span>
                <span className="text-xs text-faint">
                  {new Date(c.updated_at).toLocaleString(lang === "km" ? "km-KH" : "en-US")}
                </span>
              </button>
            )}
            <ConversationMenu conv={c} onRename={() => setRenaming(c.id)} />
          </div>
        ))}
      </div>
    </>
  );
}

export default function ProjectsView() {
  const { projects, viewProjectId } = useChat();
  const project = projects.find((p) => p.id === viewProjectId);
  return (
    <div className="flex-1 overflow-y-auto px-4">
      <div className="mx-auto w-full max-w-3xl pt-4 pb-10">
        {project ? <ProjectDetail project={project} /> : <ProjectList />}
      </div>
    </div>
  );
}
