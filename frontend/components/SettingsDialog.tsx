"use client";

/**
 * Settings dialog with two tabs:
 *   General: theme (system / light / dark), interface language, about
 *   Model:   AI provider + model, and retrieval/answer options (saved in the backend)
 */

import { useEffect, useRef, useState } from "react";

import { Wordmark } from "@/components/Brand";
import { Close, Monitor, Moon, Sun } from "@/components/icons";
import {
  getModelSettings,
  type ModelSettings,
  type ModelSettingsInfo,
  resetModelSettings,
  updateModelSettings,
} from "@/lib/api";
import { type Lang, useLang } from "@/lib/i18n";
import { type AnswerLang, type Theme, useAnswerLang, useTheme } from "@/lib/prefs";

function Choice<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string; icon?: React.ReactNode; lang?: string }[];
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="grid auto-cols-fr grid-flow-col gap-2">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            lang={o.lang}
            onClick={() => onChange(o.value)}
            className={`flex flex-col items-center gap-1.5 rounded-xl border px-2 py-3 text-sm transition-colors ${
              active
                ? "border-brand bg-accent-soft font-medium text-ink"
                : "border-line text-muted hover:bg-hover hover:text-ink"
            }`}
          >
            {o.icon}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

function Field({ label, hint, value, children }: { label: string; hint?: string; value?: string; children: React.ReactNode }) {
  return (
    <section>
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="font-medium">{label}</h3>
        {value && <span className="shrink-0 text-sm font-medium text-accent tabular-nums">{value}</span>}
      </div>
      {hint && <p className="mb-2.5 text-sm text-muted">{hint}</p>}
      {children}
    </section>
  );
}

function Slider({
  value,
  min,
  max,
  step,
  onChange,
  label,
  ends,
}: {
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  label: string;
  ends?: [string, string];
}) {
  return (
    <div>
      <input
        type="range"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--brand)]"
      />
      {ends && (
        <div className="flex justify-between text-xs text-faint">
          <span>{ends[0]}</span>
          <span>{ends[1]}</span>
        </div>
      )}
    </div>
  );
}

/**
 * Theme + language are only a DRAFT until OK is pressed.
 * Cancel (or Esc / clicking outside) keeps the old values.
 */
function GeneralTab({ onClose }: { onClose: () => void }) {
  const { t, lang: savedLang, setLang: applyLang } = useLang();
  const [savedTheme, applyTheme] = useTheme();
  const [theme, setTheme] = useState<Theme>(savedTheme);
  const [lang, setLang] = useState<Lang>(savedLang);
  const [savedAnswerLang, applyAnswerLang] = useAnswerLang();
  const [answerLang, setAnswerLang] = useState<AnswerLang>(savedAnswerLang);
  return (
    <div className="space-y-6">
      <Field label={t.theme} hint={t.themeHint}>
        <Choice<Theme>
          label={t.theme}
          value={theme}
          onChange={setTheme}
          options={[
            { value: "system", label: t.themeName.system, icon: <Monitor /> },
            { value: "light", label: t.themeName.light, icon: <Sun /> },
            { value: "dark", label: t.themeName.dark, icon: <Moon /> },
          ]}
        />
      </Field>

      <Field label={t.language} hint={t.languageHint}>
        <Choice<Lang>
          label={t.language}
          value={lang}
          onChange={setLang}
          options={[
            { value: "en", label: "English", lang: "en" },
            { value: "km", label: "ភាសាខ្មែរ", lang: "km" },
          ]}
        />
      </Field>

      <Field label={t.answerLanguage} hint={t.answerLanguageHint}>
        <Choice<AnswerLang>
          label={t.answerLanguage}
          value={answerLang}
          onChange={setAnswerLang}
          options={[
            { value: "auto", label: t.answerLangAuto },
            { value: "en", label: "English", lang: "en" },
            { value: "km", label: "ភាសាខ្មែរ", lang: "km" },
          ]}
        />
      </Field>

      <section className="rounded-xl bg-sidebar p-3.5">
        <h3 className="mb-2 text-xs font-medium text-faint">{t.about}</h3>
        <Wordmark />
        <p className="mt-2 text-sm text-muted">{t.aboutText}</p>
      </section>

      <div className="flex items-center justify-end gap-2 border-t border-line pt-4">
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg px-4 py-2 text-sm text-muted hover:bg-hover hover:text-ink"
        >
          {t.cancel}
        </button>
        <button
          type="button"
          onClick={() => {
            if (theme !== savedTheme) applyTheme(theme);
            if (lang !== savedLang) applyLang(lang);
            if (answerLang !== savedAnswerLang) applyAnswerLang(answerLang);
            onClose();
          }}
          className="min-w-20 rounded-lg bg-brand px-5 py-2 text-sm font-semibold text-on-brand hover:bg-brand-hover"
        >
          {t.ok}
        </button>
      </div>
    </div>
  );
}

function ModelTab() {
  const { t, lang } = useLang();
  const [info, setInfo] = useState<ModelSettingsInfo | null>(null);
  const [form, setForm] = useState<ModelSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    getModelSettings()
      .then((i) => {
        setInfo(i);
        setForm(i.values);
      })
      .catch((e: Error) => setStatus({ ok: false, text: e.message }));
  }, []);

  if (!info || !form) {
    return <p className={status ? "text-sm text-danger" : "text-sm text-muted"}>{status?.text ?? t.loading}</p>;
  }

  const set = <K extends keyof ModelSettings>(key: K, value: ModelSettings[K]) => {
    setForm({ ...form, [key]: value });
    setStatus(null);
  };
  const changes = Object.fromEntries(
    Object.entries(form).filter(([k, v]) => info.values[k as keyof ModelSettings] !== v),
  ) as Partial<ModelSettings>;
  const dirty = Object.keys(changes).length > 0;
  const num = (n: number) => n.toLocaleString(lang === "km" ? "km-KH" : "en-US");

  async function run(action: () => Promise<ModelSettingsInfo>) {
    setSaving(true);
    setStatus(null);
    try {
      const next = await action();
      setInfo(next);
      setForm(next.values);
      setStatus({ ok: true, text: t.saved });
    } catch (e) {
      setStatus({ ok: false, text: (e as Error).message });
    } finally {
      setSaving(false);
    }
  }

  const isOllama = form.llm_provider === "ollama";
  const models = isOllama ? info.ollama_models : info.claude_models;
  const modelKey = isOllama ? "ollama_model" : "claude_model";
  const defaultModel = info.defaults[modelKey];
  // "Auto" = no changes from the UI: everything comes from backend/.env or the built-in defaults.
  const isAuto = (Object.keys(info.defaults) as (keyof ModelSettings)[]).every((k) => form[k] === info.defaults[k]);

  return (
    <form
      className="space-y-6"
      onSubmit={(e) => {
        e.preventDefault();
        if (dirty) run(() => updateModelSettings(changes));
      }}
    >
      <Field label={t.provider} hint={t.providerHint}>
        <Choice<ModelSettings["llm_provider"]>
          label={t.provider}
          value={form.llm_provider}
          onChange={(v) => set("llm_provider", v)}
          options={[
            { value: "ollama", label: t.providerLocal },
            { value: "claude", label: t.providerClaude },
          ]}
        />
        {!isOllama && !info.has_claude_key && (
          <p className="mt-2 rounded-lg bg-warn-soft px-3 py-2 text-sm text-warn">{t.noClaudeKey}</p>
        )}
      </Field>

      <Field label={t.model}>
        <select
          value={form[modelKey]}
          onChange={(e) => set(modelKey, e.target.value)}
          className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm focus:border-brand focus:outline-none"
        >
          {models.map((m) => (
            <option key={m} value={m}>
              {m}
              {m === defaultModel ? ` (${t.modelDefault})` : ""}
            </option>
          ))}
        </select>
        {isOllama && info.ollama_error && <p className="mt-1.5 text-xs text-danger">{info.ollama_error}</p>}
      </Field>

      <Field label={t.contextBudget} hint={t.contextBudgetHint} value={`${num(form.context_token_budget)} ${t.tokens}`}>
        <Slider
          label={t.contextBudget}
          value={form.context_token_budget}
          min={500}
          max={4000}
          step={100}
          onChange={(v) => set("context_token_budget", v)}
          ends={[t.faster, t.moreDetail]}
        />
      </Field>

      <Field label={t.topK} hint={t.topKHint} value={num(form.top_k)}>
        <Slider label={t.topK} value={form.top_k} min={1} max={10} step={1} onChange={(v) => set("top_k", v)} />
      </Field>

      <Field label={t.maxTokens} hint={t.maxTokensHint} value={`${num(form.llm_max_tokens)} ${t.tokens}`}>
        <Slider
          label={t.maxTokens}
          value={form.llm_max_tokens}
          min={128}
          max={4096}
          step={64}
          onChange={(v) => set("llm_max_tokens", v)}
          ends={[t.faster, t.moreDetail]}
        />
      </Field>

      <Field label={t.temperature} hint={t.temperatureHint} value={form.llm_temperature.toFixed(1)}>
        <Slider
          label={t.temperature}
          value={form.llm_temperature}
          min={0}
          max={1}
          step={0.1}
          onChange={(v) => set("llm_temperature", Math.round(v * 10) / 10)}
        />
      </Field>

      {status && (
        <p className={`rounded-lg px-3 py-2 text-sm ${status.ok ? "bg-ok-soft text-ok" : "bg-danger-soft text-danger"}`}>
          {status.text}
        </p>
      )}

      <div className="flex items-center justify-end gap-2 border-t border-line pt-4">
        <button
          type="button"
          aria-pressed={isAuto}
          title={isAuto ? t.autoOn : t.autoHint}
          disabled={saving || (isAuto && !dirty)}
          onClick={() => run(resetModelSettings)}
          className={`rounded-lg border px-4 py-2 text-sm font-medium transition-colors disabled:cursor-default ${
            isAuto ? "border-brand bg-accent-soft text-ink" : "border-line text-muted hover:bg-hover hover:text-ink"
          }`}
        >
          {t.auto}
        </button>
        <button
          type="submit"
          disabled={!dirty || saving}
          className="rounded-lg bg-brand px-5 py-2 text-sm font-semibold text-on-brand hover:bg-brand-hover disabled:opacity-40"
        >
          {saving ? t.saving : t.save}
        </button>
      </div>
    </form>
  );
}

export default function SettingsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useLang();
  const [tab, setTab] = useState<"general" | "model">("general");
  const ref = useRef<HTMLDialogElement>(null);

  // Native <dialog>: focus trap, Esc to close and backdrop for free.
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  const tabClass = (active: boolean) =>
    `rounded-lg px-3 py-1.5 text-sm transition-colors ${
      active ? "bg-hover font-medium text-ink" : "text-muted hover:text-ink"
    }`;

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose(); // click on the backdrop
      }}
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
    </dialog>
  );
}
