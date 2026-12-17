# Tool Calling

LosRAG uses structured JSON tool calling (`backend/app/agent/tools/`) so the LLM can request specific, explicitly registered actions without ever executing arbitrary Python or shell code.

## Registered Tools

| Tool Name | Module | Purpose | Web Required |
|---|---|---|---|
| `rag_search` | `agent/tools/rag_tool.py` | Searches ChromaDB via `app.rag.retrieve` (or relaxed threshold with `broaden=true` when strict initial search returned nothing). | No |
| `search_knowledge` | `agent/tools/search_tool.py` | Searches public web sources (DuckDuckGo Lite, Yahoo, Wikipedia fallback) and extracts readable page text when local docs lack the answer. | Yes (`AGENT_WEB_SEARCH=true` and request `web_search != false`) |
| `calculator` | `agent/tools/calculator_tool.py` | Safely evaluates arithmetic and math expressions (`+`, `-`, `*`, `/`, `**`, `%`, `sqrt`, `round`, `sin`, `cos`, `tan`, `log`, `log10`, `exp`, `pi`, `e`) via Python `ast` whitelisting. Never calls `eval()` or `exec()`. | No |
| `code_analyzer` | `agent/tools/code_tool.py` | Performs static inspection on source snippets (language detection, line counts, Python AST syntax/imports/classes/functions, or JS/TS/SQL symbol scan). Never executes code. | No |

## Structured Decision Format

During the ReAct `reason` step, the LLM emits one JSON object:

```json
{
  "thought": "Initial document search returned nothing; broaden retrieval for CNN vs Transformer.",
  "tool": "rag_search",
  "arguments": {
    "query": "CNN and Transformer architecture differences",
    "top_k": 5,
    "broaden": true
  }
}
```

Or when ready to conclude:
- `{"thought": "...", "action": "answer"}`
- `{"thought": "...", "action": "idk"}`

`parse_react_decision` (`agent/loop/react.py`) strips `<think>` blocks, extracts fenced or inline JSON objects, and handles malformed small-model outputs safely.

## Security & Execution Guarantees

1. **Allow-list only**: `SafetyGuard.authorize` rejects any tool name not explicitly registered in `ToolRegistry`.
2. **Schema validation**: Every call's `arguments` dict is validated via Pydantic (`RagSearchArgs`, `SearchKnowledgeArgs`, `CalculatorArgs`, `CodeAnalyzerArgs`).
3. **Timeout & output caps**: `ToolExecutor.execute` bounds every tool run to `AGENT_TOOL_TIMEOUT_S` (default `15s`) and truncates output at `AGENT_MAX_TOOL_OUTPUT` (default `4000` chars).
4. **SSRF protection**: `search_tool.is_safe_public_url` rejects non-HTTP(S) schemes, `localhost`, `.local`, loopback, private, link-local, reserved, and unspecified IPs—including across HTTP redirects in `fetch_page_text`.
