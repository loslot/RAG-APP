
"use client";

/**
 * Settings dialog with two tabs:
 *   General: theme (system / light / dark), interface language, answer language, about
 *   Model:   AI provider + model, and retrieval/answer options (saved in the backend)
 */

import { useState } from "react";

import ModalDialog from "@/components/ModalDialog";
import { Close } from "@/components/icons";
import GeneralTab from "@/components/settings/GeneralTab";
import ModelTab from "@/components/settings/ModelTab";
import { useLang } from "@/lib/i18n";

export default function SettingsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useLang();
  const [tab, setTab] = useState<"general" | "model">("general");

  const tabClass = (active: boolean) =>
    `rounded-lg px-3 py-1.5 text-sm transition-colors ${
      active ? "bg-hover font-medium text-ink" : "text-muted hover:text-ink"
    }`;

  return (
    <ModalDialog
      open={open}
      onClose={onClose}
      className="m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-lg overflow-hidden rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl backdrop:bg-black/40 open:flex open:flex-col"
    >
      <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
        <h2 className="font-serif text-xl">{t.settings}</h2>
        <button
          onClick={onClose}
          className="rounded-md p-1.5 text-muted hover:bg-hover hover:text-ink"
          aria-label={t.close}
          title={t.close}
        >
          <Close />
        </button>
      </div>

      <div role="tablist" className="flex gap-1 border-b border-line px-4 py-2">
        <button role="tab" aria-selected={tab === "general"} onClick={() => setTab("general")} className={tabClass(tab === "general")}>
          {t.tabGeneral}
        </button>
        <button role="tab" aria-selected={tab === "model"} onClick={() => setTab("model")} className={tabClass(tab === "model")}>
          {t.tabModel}
        </button>
      </div>

      <div className="overflow-y-auto px-5 py-5">
        {/* Both tabs stay mounted while open (switching tabs keeps unsaved
            choices) and are re-created on every open (stale drafts are dropped). */}
        {open && (
          <>
            <div hidden={tab !== "general"}>
              <GeneralTab onClose={onClose} />
            </div>
            <div hidden={tab !== "model"}>
              <ModelTab />
            </div>
          </>
        )}
      </div>
    </ModalDialog>
  );
}
