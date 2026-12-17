"use client";

import { useEffect, useState } from "react";

import { Choice, Field, Slider } from "@/components/settings/SettingsFields";
import {
  getModelSettings,
  type ModelSettings,
  type ModelSettingsInfo,
  resetModelSettings,
  updateModelSettings,
} from "@/lib/api";
import { useLang } from "@/lib/i18n";

export default function ModelTab() {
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
