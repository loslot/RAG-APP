"""Unit and integration tests for Agent Harness, Tool Calling, and ReAct Loop."""

import json
import time

from app import agent, ingest
from app.agent.config import AgentConfig
from app.agent.harness import AgentHarness
from app.agent.loop import LoopController, StopController, parse_react_decision
from app.agent.memory import ContextManager
from app.agent.state import AgentDecision, AgentState, ToolCall, ToolResult
from app.agent.tools import (
    ToolContext,
    ToolExecutor,
    ToolOutcome,
    ToolRegistry,
    ToolSpec,
    analyze_code,
    build_default_registry,
    safe_calculate,
)
from app.agent.tools.search_tool import WebResult, is_safe_public_url
from app.rag.retrieval import Source
from app.vectorstore import SearchHit
from pydantic import BaseModel


def test_calculator_and_code_tools_safe():
    assert safe_calculate("sqrt(144) + 3 * (4 + 2)") == 30
    assert safe_calculate("2 ^ 5") == 32

    for bad in ("__import__('os').system('id')", "open('/etc/passwd')", "2 ** 5000"):
        try:
            safe_calculate(bad)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass

    py_report = analyze_code("import math\ndef add(a, b):\n    return a + b\n", "auto")
    assert "Language: python" in py_report
    assert "Imports: math" in py_report
    assert "add(a, b)" in py_report

    bad_py = analyze_code("def broken(:\n    pass\n", "python")
    assert "Syntax error" in bad_py


def test_search_tool_ssrf_guards():
    assert is_safe_public_url("https://example.com/article") is True
    for unsafe in (
        "file:///etc/passwd",
        "http://localhost:8000/health",
        "http://127.0.0.1:11434/api/tags",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/admin",
        "http://my-printer.local/",
    ):
        assert is_safe_public_url(unsafe) is False, unsafe


def test_tool_executor_safety_timeout_and_truncation():
    class SlowArgs(BaseModel):
        delay: float

    def slow_handler(args: SlowArgs, _ctx: ToolContext) -> ToolOutcome:
        time.sleep(args.delay)
        return ToolOutcome(output="x" * 200)

    reg = build_default_registry()
    reg.register(
        ToolSpec(
            name="slow_test",
            description="Sleeps then returns output",
            args_schema=SlowArgs,
            handler=slow_handler,
        )
    )
    executor = ToolExecutor(reg)

    # Unregistered tool is blocked
    unreg = executor.execute(ToolCall("1", "rm_rf", {}), ToolContext())
    assert not unreg.ok and "not registered" in (unreg.error or "")

    # Web tool blocked when allow_web_search=False
    web_blocked = executor.execute(
        ToolCall("2", "search_knowledge", {"query": "transformers"}),
        ToolContext(allow_web_search=False),
    )
    assert not web_blocked.ok and "disabled" in (web_blocked.error or "")

    # Invalid Pydantic args rejected
    bad_args = executor.execute(ToolCall("3", "calculator", {"expression": ""}), ToolContext())
    assert not bad_args.ok and "Invalid arguments" in (bad_args.error or "")

    # Timeout enforced
    timed_out = executor.execute(
        ToolCall("4", "slow_test", {"delay": 0.4}),
        ToolContext(timeout_s=0.05),
    )
    assert not timed_out.ok and "timed out" in (timed_out.error or "")

    # Output cap enforced
    truncated = executor.execute(
        ToolCall("5", "slow_test", {"delay": 0.0}),
        ToolContext(timeout_s=1.0, max_output_chars=50),
    )
    assert truncated.ok and truncated.truncated and "[output truncated]" in truncated.output


def test_context_manager_preserves_same_page_chunks_and_ignores_empty_search():
    ctx = ContextManager(token_budget=1000)
    h1 = SearchHit("doc1:0", "Chunk zero text.", {"doc_id": "doc1", "file_name": "notes.txt", "page": 1, "location": "page 1"}, 0.9)
    h2 = SearchHit("doc1:1", "Chunk one text.", {"doc_id": "doc1", "file_name": "notes.txt", "page": 1, "location": "page 1"}, 0.85)
    added = ctx.add_hits([h1, h2])
    assert len(added) == 2

    # Empty rag_search output must NOT create a fake citable tool source
    ctx.add_observation(
        ToolResult(
            call_id="c1",
            tool="rag_search",
            arguments={"query": "missing"},
            ok=True,
            output="No matching passages found in uploaded documents for 'missing'.",
        )
    )
    assert len(ctx.sources()) == 2

    # Distinct calculator calls both become evidence entries
    ctx.add_observation(ToolResult("c2", "calculator", {"expression": "2+2"}, True, "2+2 = 4"))
    ctx.add_observation(ToolResult("c3", "calculator", {"expression": "3*3"}, True, "3*3 = 9"))
    assert len(ctx.sources()) == 4


def test_parse_react_decision_variants():
    d1 = parse_react_decision('<think>plan</think>```json\n{"thought": "search", "tool": "rag_search", "arguments": {"query": "CNN"}}\n```')
    assert d1.action == "tool" and d1.tool == "rag_search" and d1.arguments == {"query": "CNN"}

    d2 = parse_react_decision('Sure! {"thought": "ready", "action": "answer"}')
    assert d2.action == "answer"

    d3 = parse_react_decision('{"thought": "none", "action": "idk"}')
    assert d3.action == "idk"


def test_loop_and_stop_controllers_prevent_loops_and_premature_idk(app_env):
    reg = build_default_registry()
    ctx = ContextManager(1000)
    ctrl = LoopController(StopController())
    state = AgentState(
        question="What is 15 * 12?",
        search_text="What is 15 * 12?",
        lang="en",
        conversation_id="c1",
        config=AgentConfig(max_iterations=5, allow_web_search=False),
    )

    # Premature idk with a math expression triggers calculator instead of giving up
    route, call, _ = ctrl.evaluate_decision(state, AgentDecision("unsure", "idk"), reg, ctx)
    assert route == "tool" and call is not None and call.tool == "calculator"

    # Repeating identical call is blocked
    same = AgentDecision("again", "tool", "calculator", {"expression": "15 * 12"})
    route2, _, reason2 = ctrl.evaluate_decision(state, same, reg, ctx)
    assert route2 == "idk" and reason2 == "repeated_tool_call"

    # Iteration cap triggers stop
    state.iteration = 5
    route3, _, reason3 = ctrl.evaluate_decision(state, AgentDecision("search", "tool", "rag_search", {"query": "x"}), reg, ctx)
    assert route3 == "idk" and reason3 == "max_iterations"


def test_agent_prevents_premature_idk_with_broadened_rag(app_env, monkeypatch):
    # Index a document and raise MIN_SCORE high enough that strict initial RAG returns 0 hits
    raw = "Transformers use self-attention while CNNs use local convolutional filters.\n"
    ingest.add_doc_result = None
    from app import db
    rec = db.create_document("ml.txt", "txt", len(raw), "hash_ml")
    p = app_env_path = ingest.stored_path(rec["id"], "ml.txt")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(raw, encoding="utf-8")
    ingest.process_document(rec["id"], p, "ml.txt")

    monkeypatch.setenv("MIN_SCORE", "0.99")
    from app import config
    config.get_settings.cache_clear()

    # Even if LLM prematurely returns "idk" on step 1, harness retries with broadened rag_search!
    responses = iter(
        [
            '{"thought": "I do not see anything", "action": "idk"}',
            '{"thought": "Found the passage now", "action": "answer"}',
            "CNNs use local convolutional filters while Transformers use self-attention [1].",
        ]
    )
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(responses))

    res = agent.ask("What is the difference between CNN and Transformer architecture?")
    assert res.agent_mode == "agent"
    assert "self-attention" in res.answer
    assert res.sources and res.sources[0]["file_name"] == "ml.txt"
    assert any(s["node"] == "tool_call" and s["tool"] == "rag_search" for s in res.agent_steps)


def test_agent_web_fallback_and_honest_idk_when_all_fail(app_env, monkeypatch):
    monkeypatch.setenv("AGENT_WEB_SEARCH", "true")
    from app import config
    from app.agent.tools import search_tool
    config.get_settings.cache_clear()

    monkeypatch.setattr(
        search_tool,
        "search_websites",
        lambda q, lang="en", max_results=4: [
            WebResult(
                title="CNN vs Transformer",
                url="https://example.org/cnn-transformer",
                domain="example.org",
                snippet="CNNs process local grids; Transformers use global self-attention.",
                content="CNNs process local grids with kernels, whereas Transformers use global self-attention.",
            )
        ],
    )
    monkeypatch.setattr(search_tool, "enrich_results", lambda results: results)

    responses = iter(
        [
            '{"thought": "Docs lack answer, search web", "tool": "search_knowledge", "arguments": {"query": "CNN vs Transformer"}}',
            '{"thought": "Web returned answer", "action": "answer"}',
            "Transformers rely on global self-attention while CNNs use local kernels [1].",
        ]
    )
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(responses))

    res = agent.ask("What is the difference between CNN and Transformer?", web_search=True)
    assert res.agent_mode == "web"
    assert res.sources[0]["source_type"] == "web"
    assert res.sources[0]["url"] == "https://example.org/cnn-transformer"

    # When web search ALSO returns nothing, agent must stay honest and not invent facts
    monkeypatch.setattr(search_tool, "search_websites", lambda q, lang="en", max_results=4: [])
    fail_responses = iter(['{"thought": "try web", "tool": "search_knowledge", "arguments": {"query": "unknown xyz"}}', '{"thought": "nothing found", "action": "idk"}'])
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(fail_responses))

    res_fail = agent.ask("Who won the fictional 2099 Mars cup?", web_search=True)
    assert "I don't know based on your documents." in res_fail.answer
    assert res_fail.sources == []


def test_agent_stream_recovers_from_premature_fast_rag_idk(app_env, monkeypatch):
    from app import db
    raw = "Python dictionaries store key-value pairs.\n"
    rec = db.create_document("py.txt", "txt", len(raw), "hash_py")
    p = ingest.stored_path(rec["id"], "py.txt")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(raw, encoding="utf-8")
    ingest.process_document(rec["id"], p, "py.txt")

    # Fast RAG stream first yields IDK; verify node escalates to ReAct without leaking IDK tokens!
    stream_calls = iter(
        [
            iter(["I don't know ", "based on your documents."]),
            iter(["CNNs use filters ", "and Transformers use attention [1]."]),
        ]
    )
    generate_calls = iter(
        [
            '{"thought": "use web", "tool": "search_knowledge", "arguments": {"query": "CNN Transformer"}}',
            '{"thought": "done", "action": "answer"}',
        ]
    )
    from app.agent.tools import search_tool
    monkeypatch.setattr(
        search_tool,
        "search_websites",
        lambda q, lang="en", max_results=4: [
            WebResult("ML Guide", "https://example.org/ml", "example.org", "CNN vs Transformer", "CNN uses filters, Transformer uses attention.")
        ],
    )
    monkeypatch.setattr(search_tool, "enrich_results", lambda r: r)
    monkeypatch.setattr(app_env, "stream", lambda s, m: next(stream_calls))
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(generate_calls))

    events = list(agent.ask_stream("CNN vs Transformer?", web_search=True))
    tokens = "".join(e["text"] for e in events if e["type"] == "token")
    assert "I don't know" not in tokens
    assert tokens == "CNNs use filters and Transformers use attention [1]."
    assert events[-1]["type"] == "done" and events[-1]["agent_mode"] == "web"


def test_agent_math_and_code_without_documents(app_env, monkeypatch):
    calc_responses = iter(
        [
            '{"thought": "Use calculator", "tool": "calculator", "arguments": {"expression": "12 * 15"}}',
            '{"thought": "Got result", "action": "answer"}',
            "12 * 15 equals 180 [1].",
        ]
    )
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(calc_responses))
    res_calc = agent.ask("What is 12 * 15?")
    assert res_calc.agent_mode == "agent"
    assert res_calc.answer == "12 * 15 equals 180 [1]."
    assert res_calc.sources[0]["source_type"] == "tool"
    assert res_calc.sources[0]["file_name"] == "calculator"

    code_responses = iter(
        [
            '{"thought": "Inspect code statically", "tool": "code_analyzer", "arguments": {"code": "def greet(name):\\n    return name", "language": "python"}}',
            '{"thought": "Inspected", "action": "answer"}',
            "The function `greet(name)` is valid Python [1].",
        ]
    )
    monkeypatch.setattr(app_env, "generate", lambda s, m: next(code_responses))
    res_code = agent.ask("Analyze this code:\n```python\ndef greet(name):\n    return name\n```")
    assert res_code.agent_mode == "agent"
    assert res_code.sources[0]["file_name"] == "code_analyzer"

