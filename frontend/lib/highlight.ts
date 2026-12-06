/**
 * Syntax highlighting for code blocks in answers (highlight.js).
 * Only common languages are bundled, to keep the page light.
 * highlight.js HTML-escapes the code, so its output is safe to insert.
 */

import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import c from "highlight.js/lib/languages/c";
import cpp from "highlight.js/lib/languages/cpp";
import csharp from "highlight.js/lib/languages/csharp";
import css from "highlight.js/lib/languages/css";
import dart from "highlight.js/lib/languages/dart";
import go from "highlight.js/lib/languages/go";
import java from "highlight.js/lib/languages/java";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import kotlin from "highlight.js/lib/languages/kotlin";
import php from "highlight.js/lib/languages/php";
import python from "highlight.js/lib/languages/python";
import r from "highlight.js/lib/languages/r";
import ruby from "highlight.js/lib/languages/ruby";
import rust from "highlight.js/lib/languages/rust";
import sql from "highlight.js/lib/languages/sql";
import swift from "highlight.js/lib/languages/swift";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
import yaml from "highlight.js/lib/languages/yaml";

const LANGUAGES = {
  bash, c, cpp, csharp, css, dart, go, java, javascript, json, kotlin,
  php, python, r, ruby, rust, sql, swift, typescript, xml, yaml,
};
for (const [name, lang] of Object.entries(LANGUAGES)) hljs.registerLanguage(name, lang);
// "html" -> xml; py/js/ts/sh/yml/... aliases come with the language definitions.
hljs.registerAliases(["html", "svg"], { languageName: "xml" });

/** Language names to try when the answer did not say which language it is. */
const AUTO_SUBSET = ["python", "javascript", "typescript", "java", "cpp", "c", "sql", "bash", "json", "xml", "css"];

/** Returns highlighted HTML and the language that was used ("" if unknown). */
export function highlightCode(code: string, language: string): { html: string; language: string } {
  const lang = language.toLowerCase();
  try {
    if (lang && hljs.getLanguage(lang)) {
      return { html: hljs.highlight(code, { language: lang, ignoreIllegals: true }).value, language: lang };
    }
    const auto = hljs.highlightAuto(code, AUTO_SUBSET);
    return { html: auto.value, language: auto.language ?? "" };
  } catch {
    // Never break the answer because of highlighting: show plain (escaped) text.
    const escaped = code.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    return { html: escaped, language: lang };
  }
}
