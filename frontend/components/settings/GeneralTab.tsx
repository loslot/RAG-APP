"use client";

import { useState } from "react";

import { Wordmark } from "@/components/Brand";
import { Monitor, Moon, Sun } from "@/components/icons";
import { Choice, Field } from "@/components/settings/SettingsFields";
import { type Lang, useLang } from "@/lib/i18n";
import { type AnswerLang, type Theme, useAnswerLang, useTheme } from "@/lib/prefs";

/**
 * Theme + language are only a DRAFT until OK is pressed.
 * Cancel (or Esc / clicking outside) keeps the old values.
 */
export default function GeneralTab({ onClose }: { onClose: () => void }) {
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
