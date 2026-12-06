"use client";

/**
 * App frame:
 *  - sidebar: new chat, search, projects, documents, pinned + recent chats
 *    (each with a "⋯" menu: rename, pin, add to project, delete), settings
 *  - top bar: current chat title (with the same "⋯" menu), EN / ខ្មែរ switch, settings
 */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ConversationMenu, RenameInput } from "@/components/ConversationMenu";
import { Wordmark } from "@/components/Brand";
import { ChevronRight, Folder, Gear, PanelLeft, Plus, ProjectIcon, Search } from "@/components/icons";
import SearchDialog from "@/components/SearchDialog";
import SettingsDialog from "@/components/SettingsDialog";
import type { Conversation } from "@/lib/api";
import { useChat } from "@/lib/chat-store";
import { type Lang, useLang } from "@/lib/i18n";

export function LanguageSwitch() {
  const { lang, setLang, t } = useLang();
  const options: { value: Lang; label: string }[] = [
    { value: "en", label: "EN" },
    { value: "km", label: "ខ្មែរ" },
  ];
  return (
    <div
      role="radiogroup"
      aria-label={t.language}
      className="flex items-center rounded-full border border-line bg-surface p-0.5 text-xs font-semibold"
    >
      {options.map((o) => (
        <button
          key={o.value}
          role="radio"
          aria-checked={lang === o.value}
          lang={o.value}
          onClick={() => setLang(o.value)}
          className={`rounded-full px-3 py-1 leading-5 transition-colors ${
            lang === o.value ? "bg-ink text-bg" : "text-muted hover:text-ink"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** One chat in the sidebar: click to open, "⋯" for more, inline rename. */
function ConversationItem({ conv, onOpen }: { conv: Conversation; onOpen: (id: string) => void }) {
  const { conversationId, updateConversation } = useChat();
  const pathname = usePathname();
  const [renaming, setRenaming] = useState(false);
  const active = conv.id === conversationId && pathname === "/";

  if (renaming) {
    return (
      <li className="px-1 py-0.5">
        <RenameInput
          initial={conv.title}
          className="w-full"
          onDone={(title) => {
            setRenaming(false);
            if (title) updateConversation(conv.id, { title });
          }}
        />
      </li>
    );
  }

  return (
    <li
      className={`group relative flex items-center rounded-lg ${
        active ? "bg-hover text-ink" : "text-muted hover:bg-hover hover:text-ink"
      }`}
    >
      <button onClick={() => onOpen(conv.id)} className="min-w-0 flex-1 truncate py-1.5 pl-3 text-left" title={conv.title}>
        {conv.title}
      </button>
      {/* Visible on hover / when active; always visible on touch screens. */}
      <ConversationMenu
        conv={conv}
        onRename={() => setRenaming(true)}
        buttonClassName={`mr-1 shrink-0 focus:opacity-100 aria-expanded:opacity-100 ${
          active ? "opacity-100" : "opacity-100 md:opacity-0 md:group-hover:opacity-100"
        }`}
      />
    </li>
  );
}

function Sidebar({
  onNavigate,
  onCollapse,
  onOpenSettings,
  onOpenSearch,
}: {
  onNavigate: () => void;
  onCollapse: () => void;
  onOpenSettings: () => void;
  onOpenSearch: () => void;
}) {
  const { t } = useLang();
  const { conversations, openConversation, newChat, setViewProjectId } = useChat();
  const pathname = usePathname();
  const router = useRouter();

  function goChat() {
    if (pathname !== "/") router.push("/");
    onNavigate();
  }
  function open(id: string) {
    openConversation(id);
    goChat();
  }

  const pinned = conversations.filter((c) => c.pinned);
  const recents = conversations.filter((c) => !c.pinned);

  const navItem = (active: boolean) =>
    `flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm transition-colors ${
      active ? "bg-hover font-medium text-ink" : "text-muted hover:bg-hover hover:text-ink"
    }`;

  return (
    <div className="flex h-full w-64 flex-col bg-sidebar">
      <div className="flex items-center justify-between px-3 pt-3 pb-2">
        <Link href="/" onClick={onNavigate} className="px-1" aria-label="LosRAG">
          <Wordmark />
        </Link>
        <button
          onClick={onCollapse}
          className="rounded-md p-1.5 text-muted hover:bg-hover hover:text-ink"
          aria-label={t.closeSidebar}
          title={t.closeSidebar}
        >
          <PanelLeft />
        </button>
      </div>

      <nav className="space-y-0.5 px-2">
        <button
          onClick={() => {
            newChat();
            goChat();
          }}
          className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-hover"
        >
          <span className="-ml-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-brand text-on-brand">
            <Plus width={14} height={14} />
          </span>
          {t.newChat}
        </button>
        <button
          onClick={() => {
            onOpenSearch();
            onNavigate();
          }}
          className={navItem(false)}
        >
          <Search /> <span className="flex-1 text-left">{t.search}</span>
          <kbd className="hidden text-[0.65rem] text-faint md:inline">Ctrl K</kbd>
        </button>
        <Link
          href="/projects"
          onClick={() => {
            setViewProjectId(null);
            onNavigate();
          }}
          className={navItem(pathname === "/projects")}
        >
          <ProjectIcon /> {t.projects}
        </Link>
        <Link href="/documents" onClick={onNavigate} className={navItem(pathname === "/documents")}>
          <Folder /> {t.documents}
        </Link>
      </nav>

      <div className="mt-3 flex-1 overflow-y-auto px-2 pb-3 text-sm">
        {pinned.length > 0 && (
          <>
            <p className="px-3 pt-2 pb-1 text-xs font-medium text-faint">{t.pinned}</p>
            <ul className="space-y-px">
              {pinned.map((c) => (
                <ConversationItem key={c.id} conv={c} onOpen={open} />
              ))}
            </ul>
          </>
        )}
        <p className="px-3 pt-3 pb-1 text-xs font-medium text-faint">{t.recents}</p>
        <ul className="space-y-px">
          {recents.length === 0 && <li className="px-3 py-1 text-faint">{t.noChats}</li>}
          {recents.map((c) => (
            <ConversationItem key={c.id} conv={c} onOpen={open} />
          ))}
        </ul>
      </div>

      <div className="border-t border-line p-2">
        <button
          onClick={() => {
            onOpenSettings();
            onNavigate();
          }}
          className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm text-muted hover:bg-hover hover:text-ink"
        >
          <Gear /> {t.settings}
        </button>
      </div>
    </div>
  );
}

/** Top-bar title of the open chat: "Project › Title ⋯", click the title to rename. */
function ChatTitle() {
  const { t } = useLang();
  const { current, projects, newChatProjectId, conversationId, updateConversation, setViewProjectId } = useChat();
  const pathname = usePathname();
  const router = useRouter();
  const [renaming, setRenaming] = useState(false);

  if (pathname !== "/") return null;
  const projectId = current ? current.project_id : conversationId ? null : newChatProjectId;
  const project = projects.find((p) => p.id === projectId);
  if (!current && !project) return null;

  return (
    <div className="flex min-w-0 items-center gap-1 text-sm">
      {project && (
        <>
          <button
            onClick={() => {
              setViewProjectId(project.id);
              router.push("/projects");
            }}
            className="flex min-w-0 shrink items-center gap-1.5 rounded-md px-1.5 py-1 text-muted hover:bg-hover hover:text-ink"
            title={t.inProject(project.name)}
          >
            <ProjectIcon width={15} height={15} className="shrink-0" />
            <span className="max-w-32 truncate sm:max-w-48">{project.name}</span>
          </button>
          {current && <ChevronRight width={14} height={14} className="shrink-0 text-faint" />}
        </>
      )}
      {current &&
        (renaming ? (
          <RenameInput
            initial={current.title}
            className="w-56 sm:w-80"
            onDone={(title) => {
              setRenaming(false);
              if (title) updateConversation(current.id, { title });
            }}
          />
        ) : (
          <>
            <button
              onClick={() => setRenaming(true)}
              className="min-w-0 truncate rounded-md px-1.5 py-1 font-medium hover:bg-hover"
              title={`${t.rename}: ${current.title}`}
            >
              {current.title}
            </button>
            <ConversationMenu conv={current} onRename={() => setRenaming(true)} buttonClassName="shrink-0" />
          </>
        ))}
    </div>
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const { t } = useLang();
  const { openConversation } = useChat();
  const router = useRouter();
  const pathname = usePathname();
  const [desktopOpen, setDesktopOpen] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const openSettings = () => setSettingsOpen(true);
  const openSearch = () => setSearchOpen(true);

  // Ctrl+K / ⌘K opens search from anywhere.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const sidebarProps = { onOpenSettings: openSettings, onOpenSearch: openSearch };

  return (
    <div className="flex h-full">
      {/* Desktop sidebar */}
      {desktopOpen && (
        <aside className="hidden shrink-0 border-r border-line md:block">
          <Sidebar onNavigate={() => {}} onCollapse={() => setDesktopOpen(false)} {...sidebarProps} />
        </aside>
      )}

      {/* Mobile sidebar (overlay) */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative h-full w-64 shadow-xl">
            <Sidebar onNavigate={() => setMobileOpen(false)} onCollapse={() => setMobileOpen(false)} {...sidebarProps} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 shrink-0 items-center justify-between gap-2 px-3">
          <div className="flex min-w-0 items-center gap-1">
            <button
              onClick={() => setMobileOpen(true)}
              className="shrink-0 rounded-md p-1.5 text-muted hover:bg-hover hover:text-ink md:hidden"
              aria-label={t.openSidebar}
            >
              <PanelLeft />
            </button>
            {!desktopOpen && (
              <button
                onClick={() => setDesktopOpen(true)}
                className="hidden shrink-0 rounded-md p-1.5 text-muted hover:bg-hover hover:text-ink md:block"
                aria-label={t.openSidebar}
                title={t.openSidebar}
              >
                <PanelLeft />
              </button>
            )}
            <ChatTitle />
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <LanguageSwitch />
            <button
              onClick={openSettings}
              className="rounded-md p-1.5 text-muted hover:bg-hover hover:text-ink"
              aria-label={t.settings}
              title={t.settings}
            >
              <Gear />
            </button>
          </div>
        </header>
        <main className="flex min-h-0 flex-1 flex-col">{children}</main>
      </div>

      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <SearchDialog
        open={searchOpen}
        onClose={() => setSearchOpen(false)}
        onOpenConversation={(id) => {
          openConversation(id);
          if (pathname !== "/") router.push("/");
        }}
      />
    </div>
  );
}
