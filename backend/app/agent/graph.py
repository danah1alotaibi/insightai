"""The assistant as a LangGraph state machine.

    plan -> act -> plan ... -> answer -> verify

Demo mode plans with rules and answers with templates. With a language model, the model
plans and writes, but it can only call the listed tools, and `verify` discards any answer
that contains a number the tools did not return.
"""

import json
import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agent import compose, grounding, llm, rules
from app.agent.tools import Toolbox

logger = logging.getLogger("insightai")
MAX_ROUNDS = 4
MAX_CALLS = 6


class State(TypedDict):
    question: str
    history: list[dict]
    toolbox: Toolbox
    mode: str  # "demo" or "llm"
    messages: list[dict]
    pending: list[dict]
    results: list[dict]
    rounds: int
    draft: str
    parts: list[dict]
    notice: str | None


def _plan(state: State) -> dict:
    box = state["toolbox"]
    if state["mode"] == "demo":
        calls = rules.plan(state["question"], box.work) if not state["rounds"] else []
        return {"pending": calls, "rounds": state["rounds"] + 1}
    messages = state["messages"]
    if not messages:
        language = "Arabic" if box.lang == "ar" else "English"
        messages = [
            {"role": "system", "content": llm.SYSTEM.format(language=language)},
            *state["history"],
            {"role": "user", "content": state["question"]},
        ]
    try:
        reply = llm.chat(messages)
    except llm.LLMError as error:
        logger.warning("llm_failed: %s", error)
        # Start again without the model instead of failing.
        return {"mode": "demo", "notice": "llm_failed", "rounds": 0, "results": [], "pending": []}
    calls = llm.tool_calls(reply)[:MAX_CALLS] if state["rounds"] < MAX_ROUNDS else []
    kept = {"role": "assistant", "content": reply.get("content") or ""}
    if calls:
        kept["tool_calls"] = reply["tool_calls"][: len(calls)]
    return {
        "messages": [*messages, kept],
        "pending": calls,
        "rounds": state["rounds"] + 1,
        "draft": kept["content"],
    }


def _act(state: State) -> dict:
    results, messages = list(state["results"]), list(state["messages"])
    for call in state["pending"]:
        result = state["toolbox"].run(call["name"], call["args"])
        results.append({"name": call["name"], "args": call["args"], "result": result})
        if state["mode"] == "llm":
            shown = {k: v for k, v in result.items() if k != "chart"}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(shown, ensure_ascii=False, default=str),
                }
            )
    return {"results": results, "messages": messages, "pending": []}


def _answer(state: State) -> dict:
    box = state["toolbox"]
    if state["mode"] == "llm" and state["draft"].strip():
        return {"parts": [{"kind": "answer", "text": state["draft"].strip()}]}
    return {"parts": compose.compose(state["results"], box.lang, box.currency)}


def _verify(state: State) -> dict:
    if state["mode"] != "llm" or not state["draft"].strip():
        return {}
    unsupported = grounding.unsupported_numbers(
        state["draft"], [step["result"] for step in state["results"]]
    )
    if not unsupported:
        return {}
    logger.warning("ungrounded_answer: %d numbers", len(unsupported))
    box = state["toolbox"]
    return {
        "parts": compose.compose(state["results"], box.lang, box.currency),
        "notice": "answer_replaced",
    }


def _after_plan(state: State) -> str:
    if state["mode"] == "demo" and state["rounds"] == 0:
        return "plan"
    return "act" if state["pending"] else "answer"


def _build():
    graph = StateGraph(State)
    for name, node in (("plan", _plan), ("act", _act), ("answer", _answer), ("verify", _verify)):
        graph.add_node(name, node)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", _after_plan, ["plan", "act", "answer"])
    graph.add_edge("act", "plan")
    graph.add_edge("answer", "verify")
    graph.add_edge("verify", END)
    return graph.compile()


_graph = _build()


def ask(toolbox: Toolbox, question: str, history: list[dict], use_llm: bool) -> dict:
    state = _graph.invoke(
        State(
            question=question,
            history=history,
            toolbox=toolbox,
            mode="llm" if use_llm else "demo",
            messages=[],
            pending=[],
            results=[],
            rounds=0,
            draft="",
            parts=[],
            notice=None,
        )
    )
    return {
        "mode": state["mode"],
        "notice": state["notice"],
        "parts": state["parts"],
        "steps": [{"tool": s["name"], "args": s["args"]} for s in state["results"]],
        "charts": [s["result"]["chart"] for s in state["results"] if s["result"].get("chart")],
    }
