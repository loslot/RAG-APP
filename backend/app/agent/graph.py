"""LangGraph-style state graph workflow orchestrating the Agentic RAG pipeline."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from .harness import AgentHarness
from .loop.react import reason_step
from .nodes import (
    answer_node,
    observe_node,
    planner_node,
    retrieve_node,
    stream_answer_tokens,
    tool_call_node,
    verify_node,
)
from .state import AgentState, TraceStep

START = "__start__"
END = "__end__"


@dataclass
class _ConditionalEdge:
    router: Callable[[AgentState], str]
    mapping: dict[str, str]


@dataclass
class CompiledStateGraph:
    """Compiled state-machine workflow supporting both `invoke()` and `stream()`."""

    entry_point: str
    nodes: dict[str, Callable[[AgentState], AgentState]]
    edges: dict[str, str]
    conditional_edges: dict[str, _ConditionalEdge]
    harness: AgentHarness

    def _next_node(self, current: str, state: AgentState) -> str:
        if current in self.conditional_edges:
            cond = self.conditional_edges[current]
            key = cond.router(state)
            return cond.mapping.get(key, END)
        return self.edges.get(current, END)

    def stream(self, state: AgentState) -> Iterator[dict[str, Any]]:
        """Execute the graph, yielding live `step` and `token` events."""
        current = self.entry_point
        max_hops = max(25, state.config.max_iterations * 4 + 10)
        hops = 0

        while current != END:
            if hops >= max_hops:
                state.stop_reason = "max_graph_hops"
                break
            hops += 1

            prev_trace_len = len(state.trace)
            if current == "answer" and state.stream:
                for token in stream_answer_tokens(state, self.harness):
                    yield {"type": "token", "text": token}
            else:
                state = self.nodes[current](state)

            for step in state.trace[prev_trace_len:]:
                yield {"type": "step", "step": step.to_dict()}

            current = self._next_node(current, state)

    def invoke(self, state: AgentState) -> AgentState:
        """Execute the workflow synchronously to completion and return final state."""
        state.stream = False
        for _ in self.stream(state):
            pass
        return state


@dataclass
class StateGraph:
    """Declarative workflow builder modeled after LangGraph's StateGraph."""

    harness: AgentHarness
    _entry_point: str = START
    _nodes: dict[str, Callable[[AgentState], AgentState]] = field(default_factory=dict)
    _edges: dict[str, str] = field(default_factory=dict)
    _conditional_edges: dict[str, _ConditionalEdge] = field(default_factory=dict)

    def add_node(self, name: str, fn: Callable[[AgentState], AgentState]) -> "StateGraph":
        self._nodes[name] = fn
        return self

    def set_entry_point(self, name: str) -> "StateGraph":
        self._entry_point = name
        return self

    def add_edge(self, source: str, target: str) -> "StateGraph":
        if source == START:
            self._entry_point = target
        else:
            self._edges[source] = target
        return self

    def add_conditional_edges(
        self,
        source: str,
        router: Callable[[AgentState], str],
        mapping: dict[str, str],
    ) -> "StateGraph":
        self._conditional_edges[source] = _ConditionalEdge(router=router, mapping=mapping)
        return self

    def compile(self) -> CompiledStateGraph:
        return CompiledStateGraph(
            entry_point=self._entry_point,
            nodes=dict(self._nodes),
            edges=dict(self._edges),
            conditional_edges=dict(self._conditional_edges),
            harness=self.harness,
        )


def reason_node(state: AgentState, harness: AgentHarness) -> AgentState:
    """Run one ReAct Reason+Select turn and let LoopController pick the transition."""
    budget = harness.stop_controller.check_budget(state)
    if budget.should_stop:
        state.pending_call = None
        state.stop_reason = budget.reason
        state.trace.append(
            TraceStep(
                node="reason",
                stage="stopping",
                mode=state.agent_mode,
                detail=budget.detail or "Stopping ReAct loop.",
            )
        )
        return state

    llm = harness.get_llm()
    decision = reason_step(state, harness.context, harness.registry, llm.generate)
    state.decision = decision

    route, call, stop_reason = harness.loop_controller.evaluate_decision(
        state, decision, harness.registry, harness.context
    )
    state.pending_call = call
    state.stop_reason = stop_reason

    if route == "tool" and call is not None:
        mode = "web" if call.tool == "search_knowledge" else "agent"
        if mode == "web" or state.agent_mode != "web":
            state.agent_mode = mode
        state.trace.append(
            TraceStep(
                node="reason",
                stage="reasoning",
                mode=state.agent_mode,
                detail=call.thought or f"Selected tool '{call.tool}'.",
                tool=call.tool,
                query=str(call.arguments.get("query") or call.arguments.get("expression") or "")[:200] or None,
            )
        )
    else:
        state.trace.append(
            TraceStep(
                node="reason",
                stage="reasoning",
                mode=state.agent_mode,
                detail=decision.thought or (
                    "Ready to synthesize final answer."
                    if route == "answer"
                    else "No further tools can answer; preparing fallback."
                ),
            )
        )
    return state


def _route_after_retrieve(state: AgentState) -> str:
    return "reason" if state.needs_react else "answer"


def _route_after_reason(state: AgentState) -> str:
    return "tool_call" if state.pending_call is not None else "answer"


def _route_after_verify(state: AgentState) -> str:
    if state.verification and state.verification.needs_more_evidence:
        return "reason"
    return "done"


def build_agent_graph(harness: AgentHarness) -> CompiledStateGraph:
    """Build and compile the Agentic RAG LangGraph-style workflow."""
    graph = StateGraph(harness)
    graph.add_node("planner", lambda s: planner_node(s, harness))
    graph.add_node("retrieve", lambda s: retrieve_node(s, harness))
    graph.add_node("reason", lambda s: reason_node(s, harness))
    graph.add_node("tool_call", lambda s: tool_call_node(s, harness))
    graph.add_node("observe", lambda s: observe_node(s, harness))
    graph.add_node("answer", lambda s: answer_node(s, harness))
    graph.add_node("verify", lambda s: verify_node(s, harness))

    graph.set_entry_point("planner")
    graph.add_edge("planner", "retrieve")
    graph.add_conditional_edges(
        "retrieve",
        _route_after_retrieve,
        {"reason": "reason", "answer": "answer"},
    )
    graph.add_conditional_edges(
        "reason",
        _route_after_reason,
        {"tool_call": "tool_call", "answer": "answer"},
    )
    graph.add_edge("tool_call", "observe")
    graph.add_edge("observe", "reason")
    graph.add_edge("answer", "verify")
    graph.add_conditional_edges(
        "verify",
        _route_after_verify,
        {"reason": "reason", "done": END},
    )
    return graph.compile()
