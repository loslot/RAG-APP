"use client";

/**
 * User preferences saved in localStorage (language, theme), exposed as
 * React hooks via useSyncExternalStore so they work with server rendering
 * and stay in sync across tabs.
 */

import { useCallback, useSyncExternalStore } from "react";

import { THEME_KEY } from "@/lib/theme-script";

const listeners = new Set<() => void>();

function subscribe(cb: () => void) {
  listeners.add(cb);
  window.addEventListener("storage", cb); // changes from other tabs
  return () => {
    listeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
}

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null; // private mode / blocked storage
  }
}

function write(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* ignore: the choice just won't be remembered */
  }
  listeners.forEach((cb) => cb());
}

/** A string preference limited to `allowed` values, with a default. */
export function usePref<T extends string>(
  key: string,
  allowed: readonly T[],
  fallback: T,
): [T, (value: T) => void] {
  const value = useSyncExternalStore(
    subscribe,
    () => {
      const v = read(key);
      return v !== null && (allowed as readonly string[]).includes(v) ? (v as T) : fallback;
    },
    () => fallback,
  );
  const set = useCallback((v: T) => write(key, v), [key]);
  return [value, set];
}

// ---------------- Answer language ----------------

/** auto = answer in the language of the question. */
export const ANSWER_LANGS = ["auto", "en", "km"] as const;
export type AnswerLang = (typeof ANSWER_LANGS)[number];

export function useAnswerLang(): [AnswerLang, (v: AnswerLang) => void] {
  return usePref<AnswerLang>("losrag.answerLang", ANSWER_LANGS, "auto");
}

// ---------------- Agent mode & Web fallback ----------------

export const AGENT_MODES = ["auto", "rag", "agent"] as const;
export type AgentModePref = (typeof AGENT_MODES)[number];

export function useAgentMode(): [AgentModePref, (v: AgentModePref) => void] {
  return usePref<AgentModePref>("losrag.agentMode", AGENT_MODES, "auto");
}

export const WEB_SEARCH_PREFS = ["on", "off"] as const;
export type WebSearchPref = (typeof WEB_SEARCH_PREFS)[number];

export function useWebSearchPref(): [WebSearchPref, (v: WebSearchPref) => void] {
  return usePref<WebSearchPref>("losrag.webSearch", WEB_SEARCH_PREFS, "on");
}

// ---------------- Theme ----------------

export const THEMES = ["system", "light", "dark"] as const;
export type Theme = (typeof THEMES)[number];
export function applyTheme(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
}

/** Current theme + setter that saves it and applies it right away. */
export function useTheme(): [Theme, (theme: Theme) => void] {
  const [theme, save] = usePref<Theme>(THEME_KEY, THEMES, "system");
  const set = useCallback(
    (t: Theme) => {
      save(t);
      applyTheme(t);
    },
    [save],
  );
  return [theme, set];
}
