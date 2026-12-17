"use client";

/**
 * English / Khmer UI text provider saved in localStorage (see prefs.ts).
 * (Answers from the AI still follow the language of the QUESTION.)
 */

import { createContext, useContext, useEffect } from "react";

import { type Dict, en } from "@/lib/locales/en";
import { km } from "@/lib/locales/km";
import { usePref } from "@/lib/prefs";

export type Lang = "en" | "km";

const DICTS: Record<Lang, Dict> = { en, km };

interface LangContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Dict;
}

const LangContext = createContext<LangContextValue | null>(null);

export function LangProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLang] = usePref<Lang>("losrag.lang", ["en", "km"], "en");

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  return <LangContext value={{ lang, setLang, t: DICTS[lang] }}>{children}</LangContext>;
}

export function useLang(): LangContextValue {
  const ctx = useContext(LangContext);
  if (!ctx) throw new Error("useLang must be used inside <LangProvider>");
  return ctx;
}
