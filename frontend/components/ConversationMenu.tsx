"use client";

/**
 * "⋯" menu for a conversation: Rename, Pin/Unpin, Add to project, Delete.
 * Used in the sidebar and next to the chat title at the top of the page.
 */

import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { Check, ChevronRight, Dots, Pencil, Pin, Plus, ProjectIcon, Trash } from "@/components/icons";
import type { Conversation } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import { useLang } from "@/lib/i18n";

const MENU_WIDTH = 232;

export function ConversationMenu({
  conv,
  onRename,
  buttonClassName = "",
}: {
  conv: Conversation;
  onRename: () => void;
  buttonClassName?: string;
}) {
  const { t } = useLang();
  const { projects, updateConversation, removeConversation, createProject } = useChat();
  const [open, setOpen] = useState(false);
  const [showProjects, setShowProjects] = useState(false);
  const [newName, setNewName] = useState<string | null>(null); // null = not typing a new project
  const [pos, setPos] = useState({ top: 0, left: 0 });
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  function close() {
    setOpen(false);
    setShowProjects(false);
    setNewName(null);
  }

  // Place the menu under the button (fixed, so scroll containers can't clip it),
  // flipping up / left when it would leave the window.
  useLayoutEffect(() => {
    if (!open || !buttonRef.current) return;
    const b = buttonRef.current.getBoundingClientRect();
    const h = menuRef.current?.offsetHeight ?? 200;
    const left = Math.max(8, Math.min(b.left, window.innerWidth - MENU_WIDTH - 8));
    const below = b.bottom + 4;
    const top = below + h > window.innerHeight - 8 ? Math.max(8, b.top - h - 4) : below;
    setPos({ top, left });
  }, [open, showProjects, newName]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (!menuRef.current?.contains(target) && !buttonRef.current?.contains(target)) close();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        close();
        buttonRef.current?.focus();
      }
    };
    const onScroll = (e: Event) => {
      if (!menuRef.current?.contains(e.target as Node)) close();
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    window.addEventListener("resize", close);
    window.addEventListener("scroll", onScroll, true);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", close);
      window.removeEventListener("scroll", onScroll, true);
    };
  }, [open]);

  const item =
    "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-sm text-ink hover:bg-hover focus:bg-hover focus:outline-none";

  async function addToNewProject() {
    const name = newName?.trim();
    if (!name) return;
    const project = await createProject(name);
    if (project) await updateConversation(conv.id, { project_id: project.id });
    close();
  }

  return (
    <>
      <button
        ref={buttonRef}
        onClick={(e) => {
          e.stopPropagation();
          if (open) close();
          else setOpen(true);
        }}
        aria-label={t.moreOptions}
        title={t.moreOptions}
        aria-haspopup="menu"
        aria-expanded={open}
        className={`rounded-md p-1 text-muted hover:bg-hover hover:text-ink ${open ? "bg-hover text-ink" : ""} ${buttonClassName}`}
      >
        <Dots width={16} height={16} />
      </button>

      {open && (
        <div
          ref={menuRef}
          role="menu"
          style={{ top: pos.top, left: pos.left, width: MENU_WIDTH }}
          className="fixed z-50 rounded-xl border border-line bg-surface p-1 shadow-xl"
          onClick={(e) => e.stopPropagation()}
        >
          <button
            role="menuitem"
            className={item}
            onClick={() => {
              close();
              onRename();
            }}
          >
            <Pencil width={16} height={16} /> {t.rename}
          </button>
          <button
            role="menuitem"
            className={item}
            onClick={() => {
              close();
              updateConversation(conv.id, { pinned: !conv.pinned });
            }}
          >
            <Pin width={16} height={16} /> {conv.pinned ? t.unpin : t.pin}
          </button>
          <button
            role="menuitem"
            aria-expanded={showProjects}
            className={item}
            onClick={() => setShowProjects((v) => !v)}
          >
            <ProjectIcon width={16} height={16} />
            <span className="flex-1">{conv.project_id ? t.moveToProject : t.addToProject}</span>
            <ChevronRight width={14} height={14} className={`transition-transform ${showProjects ? "rotate-90" : ""}`} />
          </button>

          {showProjects && (
            <div className="my-1 ml-3 max-h-56 overflow-y-auto border-l border-line pl-1.5">
              {projects.length === 0 && newName === null && (
                <p className="px-2.5 py-1 text-xs text-faint">{t.noProjectsYet}</p>
              )}
              {projects.map((p) => (
                <button
                  key={p.id}
                  role="menuitemradio"
                  aria-checked={conv.project_id === p.id}
                  className={item}
                  onClick={() => {
                    close();
                    if (conv.project_id !== p.id) updateConversation(conv.id, { project_id: p.id });
                  }}
                >
                  <span className="flex-1 truncate">{p.name}</span>
                  {conv.project_id === p.id && <Check width={15} height={15} className="text-accent" />}
                </button>
              ))}
              {newName === null ? (
                <button role="menuitem" className={`${item} text-muted`} onClick={() => setNewName("")}>
                  <Plus width={15} height={15} /> {t.newProjectInMenu}
                </button>
              ) : (
                <form
                  className="px-1 py-1"
                  onSubmit={(e) => {
                    e.preventDefault();
                    addToNewProject();
                  }}
                >
                  <input
                    autoFocus
                    value={newName}
                    maxLength={80}
                    onChange={(e) => setNewName(e.target.value)}
                    placeholder={t.projectName}
                    className="w-full rounded-md border border-line bg-bg px-2 py-1 text-sm focus:border-brand focus:outline-none"
                  />
                </form>
              )}
              {conv.project_id && (
                <button
                  role="menuitem"
                  className={`${item} text-muted`}
                  onClick={() => {
                    close();
                    updateConversation(conv.id, { project_id: null });
                  }}
                >
                  {t.removeFromProject}
                </button>
              )}
            </div>
          )}

          <div className="my-1 border-t border-line" />
          <button
            role="menuitem"
            className={`${item} text-danger hover:text-danger`}
            onClick={() => {
              close();
              if (confirm(t.confirmDeleteChat)) removeConversation(conv.id);
            }}
          >
            <Trash width={16} height={16} /> {t.delete}
          </button>
        </div>
      )}
    </>
  );
}

/** Text box for renaming in place: Enter / click away saves, Esc cancels. */
export function RenameInput({
  initial,
  onDone,
  className = "",
}: {
  initial: string;
  onDone: (title: string | null) => void;
  className?: string;
}) {
  const [value, setValue] = useState(initial);
  const doneRef = useRef(false);
  const finish = (title: string | null) => {
    if (doneRef.current) return; // Enter followed by blur: only once
    doneRef.current = true;
    const clean = title?.trim();
    onDone(clean && clean !== initial ? clean : null);
  };
  return (
    <input
      autoFocus
      value={value}
      maxLength={120}
      onFocus={(e) => e.target.select()}
      onChange={(e) => setValue(e.target.value)}
      onBlur={() => finish(value)}
      onKeyDown={(e) => {
        if (e.key === "Enter" && !e.nativeEvent.isComposing) finish(value);
        if (e.key === "Escape") finish(null);
      }}
      className={`rounded-md border border-brand bg-surface px-2 py-1 text-sm focus:outline-none ${className}`}
    />
  );
}
