"""Prompts for planning, ReAct tool calling, grounded answering, and verification."""

from ..khmer import KHMER_STYLE
from ..llm import Message
from ..rag.language import LANGUAGE_NAME
from ..rag.prompts import CODE_HINT, IDK, code_language, looks_like_code

REACT_SYSTEM_PROMPT = """You are an intelligent Agentic RAG controller. Your job is to answer the user's question accurately using ONLY verified tool results and document evidence.

Rules:
1. Never invent facts, numbers, code outputs, URLs, or citations.
2. If current evidence is missing or incomplete, select ONE tool to gather evidence rather than guessing or saying "I don't know" prematurely.
3. Do not repeat an identical tool call with the same arguments if it already ran.
4. When using `rag_search`, reformulate queries or set `"broaden": true` if an initial search returned nothing.
5. Only use `search_knowledge` (if available) when local documents do not contain the answer.
6. Reply with ONLY ONE valid JSON object matching one of these shapes:
   - Call a tool:
     {{"thought": "brief reason", "tool": "<tool_name>", "arguments": {{...}}}}
   - Ready to answer from gathered observations:
     {{"thought": "brief reason", "action": "answer"}}
   - All relevant tools failed / no evidence exists anywhere:
     {{"thought": "brief reason", "action": "idk"}}

Available tools:
{tools_description}"""

AGENT_ANSWER_SYSTEM_PROMPT = """You are a helpful assistant answering the user's question using ONLY the verified EVIDENCE below (from the user's documents, tool outputs, and/or approved web search results).

Rules:
1. Base every claim strictly on the numbered EVIDENCE items. Do not invent facts or outside claims.
2. If the EVIDENCE does not contain the answer, reply with this exact sentence (or clearly explain what was checked and what remains missing):
   English: "{idk_en}"
   Khmer: "{idk_km}"
3. Answer in the language requested at the end of the user's message. Never translate code.
4. Cite supporting sources inline using [1], [2], etc. matching the EVIDENCE numbers.
5. Show relevant code inside fenced Markdown blocks (e.g. ```python ... ```) copied accurately from evidence, with citations after the block."""


def build_react_messages(
    question: str,
    history: list[dict],
    observations_text: str,
    tools_description: str,
    iteration: int,
    max_iterations: int,
) -> tuple[str, list[Message]]:
    """Build system and user messages for one ReAct Reason+Select step."""
    system = REACT_SYSTEM_PROMPT.format(tools_description=tools_description)
    history_lines = "\n".join(
        f"- {m['role']}: {m['content'][:250]}" for m in history[-4:]
    )
    user = (
        f"STEP: {iteration + 1} of {max_iterations}\n"
        f"USER QUESTION: {question}\n\n"
        f"RECENT CHAT:\n{history_lines or '(none)'}\n\n"
        f"CURRENT OBSERVATIONS & EVIDENCE:\n{observations_text or '(none yet)'}\n\n"
        "Respond with ONE JSON object to either call a tool, choose `answer`, or choose `idk`."
    )
    return system, [{"role": "user", "content": user}]


def build_agent_answer_messages(
    question: str,
    evidence_text: str,
    history: list[dict],
    lang: str,
) -> tuple[str, list[Message]]:
    """Build grounded answer synthesis prompt from numbered ContextManager evidence."""
    system = AGENT_ANSWER_SYSTEM_PROMPT.format(idk_en=IDK["en"], idk_km=IDK["km"])
    if lang == "km":
        system += KHMER_STYLE
    code_hint = ""
    if looks_like_code(evidence_text):
        code_hint = CODE_HINT.format(lang=code_language(evidence_text)) + "\n"
    user = (
        f"EVIDENCE:\n{evidence_text}\n\n"
        f"QUESTION: {question}\n\n"
        f"{code_hint}"
        f"Answer in {LANGUAGE_NAME[lang]}, citing evidence numbers like [1], [2]."
    )
    past: list[Message] = [{"role": m["role"], "content": m["content"]} for m in history]
    return system, [*past, {"role": "user", "content": user}]
