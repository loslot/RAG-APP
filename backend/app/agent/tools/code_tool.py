"""Static code analyzer tool (never executes arbitrary Python or shell code)."""

import ast
import re

from pydantic import BaseModel, Field

from ...rag.prompts import code_language
from .registry import ToolContext, ToolOutcome, ToolSpec


class CodeAnalyzerArgs(BaseModel):
    code: str = Field(
        min_length=1,
        max_length=12000,
        description="Source code snippet to statically inspect (syntax, symbols, imports).",
    )
    language: str = Field(
        default="auto",
        max_length=30,
        description="Programming language (e.g. python, javascript, typescript, sql, or auto).",
    )


def analyze_code(code: str, language: str = "auto") -> str:
    """Perform safe static analysis without executing the snippet."""
    detected = code_language(code) if language == "auto" else language.lower()
    lines = code.splitlines()
    non_empty = sum(1 for ln in lines if ln.strip())
    summary = [
        f"Language: {detected or 'unknown'}",
        f"Lines: {len(lines)} total ({non_empty} non-empty)",
    ]

    if detected == "python":
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            summary.append(f"Syntax error at line {exc.lineno}: {exc.msg}")
            return "\n".join(summary)

        imports: list[str] = []
        funcs: list[str] = []
        classes: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                imports.extend(f"{mod}.{alias.name}" for alias in node.names)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = [a.arg for a in node.args.args]
                funcs.append(f"{node.name}({', '.join(params)}) [line {node.lineno}]")
            elif isinstance(node, ast.ClassDef):
                methods = [
                    m.name
                    for m in node.body
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                classes.append(f"{node.name} (methods: {', '.join(methods) or 'none'}) [line {node.lineno}]")

        summary.append("Syntax: valid Python")
        if imports:
            summary.append("Imports: " + ", ".join(dict.fromkeys(imports)))
        if classes:
            summary.append("Classes: " + "; ".join(classes))
        if funcs:
            summary.append("Functions: " + "; ".join(funcs))
        return "\n".join(summary)

    # Generic structural scan for JS/TS/SQL/other code
    defs = re.findall(
        r"^\s*(?:export\s+)?(?:async\s+)?(?:function|class|const|let)\s+([A-Za-z_]\w*)",
        code,
        flags=re.M,
    )
    if defs:
        summary.append("Top-level symbols: " + ", ".join(dict.fromkeys(defs[:20])))
    return "\n".join(summary)


def _handle_code_analyzer(args: CodeAnalyzerArgs, _ctx: ToolContext) -> ToolOutcome:
    return ToolOutcome(output=analyze_code(args.code, args.language))


CODE_ANALYZER_SPEC = ToolSpec(
    name="code_analyzer",
    description=(
        "Safely inspect a source code snippet statically (syntax check, imports, functions, classes). "
        "Does not execute code."
    ),
    args_schema=CodeAnalyzerArgs,
    handler=_handle_code_analyzer,
)
