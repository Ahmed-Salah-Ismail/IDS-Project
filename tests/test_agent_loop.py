"""
Offline tests for the agent loop (no API key, Neo4j or ChromaDB needed).
A scripted fake LLM replaces Gemini and the three backends are stubbed, so these
tests check ONLY the LangGraph logic: early stop, 5-iteration cap, error handling.

Run:  python tests/test_agent_loop.py        (or: pytest tests)
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402

import agent.graph as graph_mod  # noqa: E402
import agent.tools as tools_mod  # noqa: E402
from agent.graph import ask, build_graph  # noqa: E402


class FakeLLM:
    """Scripted stand-in for the chat model. `script` is a list of AIMessage / callables / Exceptions."""

    def __init__(self, script):
        self.script, self.calls = list(script), 0

    def bind_tools(self, tools, **kw):
        return self

    def invoke(self, messages):
        self.calls += 1
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item(messages) if callable(item) else item


_id = [0]


def tool_call(_tool, **args):
    _id[0] += 1
    return {"name": _tool, "args": args, "id": f"call_{_id[0]}"}


def ai_calls(*calls, text=""):
    return AIMessage(content=text, tool_calls=list(calls))


def run(llm, question="test question"):
    log_path = os.path.join(tempfile.mkdtemp(), "log.jsonl")
    app = build_graph(llm=llm, verbose=False, log_path=log_path)
    return ask(app, [], question)


def stub_backends():
    tools_mod._ml = lambda f: {"prediction": "Yes", "probability": 0.71, "risk_level": "High", "echo": f}
    tools_mod._vector = lambda q, k: {"query": q, "results": [{"content": "...", "source": "overtime_policy.txt"}], "count": 1}
    tools_mod._graph = lambda qt, n: {"query_type": qt, "name": n, "found": True, "result": {}}


# ------------------------------------------------------------------- tests
def test_stops_early_without_tools():
    stub_backends()
    answer, _, log = run(FakeLLM([AIMessage(content="Please tell me the employee's age and income.")]))
    assert log == [] and "age" in answer


def test_stops_early_after_one_tool():
    stub_backends()
    llm = FakeLLM([ai_calls(tool_call("search_hr_documents", query="overtime policy")),
                   AIMessage(content="Policy says max 10h/week (overtime_policy.txt).")])
    answer, _, log = run(llm)
    assert len(log) == 1 and log[0]["iteration"] == 1 and "overtime_policy.txt" in answer


def test_chained_tools_depend_on_results():
    stub_backends()
    llm = FakeLLM([
        ai_calls(tool_call("predict_attrition_risk", OverTime="Yes", Age=28), text="Predict first."),
        ai_calls(tool_call("query_hr_graph", query_type="risk_level_actions", name="High")),
        AIMessage(content="High risk (0.71). Actions from graph."),
    ])
    answer, _, log = run(llm)
    assert [e["action"] for e in log] == ["predict_attrition_risk", "query_hr_graph"]
    assert log[0]["reasoning"] == "Predict first." and log[0]["input"]["OverTime"] == "Yes"


def test_five_iteration_cap_then_final_summary():
    stub_backends()

    def endless(messages):
        if "Do NOT call more tools" in str(messages[-1].content):
            return AIMessage(content="Found: partial results. Unresolved: the rest.")
        return ai_calls(tool_call("search_hr_documents", query="more"))

    answer, _, log = run(FakeLLM([endless]))
    assert len(log) == 5 and [e["iteration"] for e in log] == [1, 2, 3, 4, 5]
    assert "Unresolved" in answer


def test_parallel_calls_never_exceed_budget():
    stub_backends()
    seven = ai_calls(*[tool_call("search_hr_documents", query=f"q{i}") for i in range(7)])
    llm = FakeLLM([seven, AIMessage(content="Found some. Unresolved: others.")])
    answer, msgs, log = run(llm)
    assert len(log) == 5
    tool_msgs = [m for m in msgs if isinstance(m, ToolMessage)]
    assert len(tool_msgs) == 7  # every call got a reply (no dangling tool calls)
    assert sum("iteration_limit_reached" in m.content for m in tool_msgs) == 2


def test_backend_crash_does_not_crash_agent():
    stub_backends()

    def boom(qt, n):
        raise RuntimeError("neo4j exploded")

    tools_mod._graph = boom
    llm = FakeLLM([ai_calls(tool_call("query_hr_graph", query_type="role_profile", name="Manager")),
                   AIMessage(content="The graph is unavailable, so I could not check eligibility.")])
    answer, _, log = run(llm)
    assert log[0]["output"]["error"] == "tool_failed" and "unavailable" in answer


def test_invalid_tool_input_gets_backend_error_listing_all_problems():
    stub_backends()
    seen = {}

    def strict_ml(features):
        seen.update(features)
        return {"error": "invalid_input", "details": [
            {"feature": "OverTime", "problem": "invalid category"},
            {"feature": "Age", "problem": "out of range"}]}

    tools_mod._ml = strict_ml
    llm = FakeLLM([ai_calls(tool_call("predict_attrition_risk", OverTime="maybe", Age=-5)),
                   AIMessage(content="OverTime must be Yes or No; age is out of range.")])
    answer, _, log = run(llm)
    # the schema rejected "maybe", but the backend still saw the user's ORIGINAL values
    assert seen == {"OverTime": "maybe", "Age": -5}
    assert log[0]["output"]["error"] == "invalid_input" and len(log[0]["output"]["details"]) == 2


def test_invalid_input_and_backend_crash_is_still_handled():
    stub_backends()

    def crash(features):
        raise RuntimeError("boom")

    tools_mod._ml = crash
    llm = FakeLLM([ai_calls(tool_call("predict_attrition_risk", OverTime="maybe")),
                   AIMessage(content="Could not run.")])
    _, _, log = run(llm)
    assert log[0]["output"]["error"] == "tool_failed"


def test_empty_args_are_dropped_from_log():
    stub_backends()
    llm = FakeLLM([ai_calls(tool_call("predict_attrition_risk", Age=30, JobLevel=None)),
                   AIMessage(content="done")])
    _, _, log = run(llm)
    assert log[0]["input"] == {"Age": 30}


def test_unknown_tool_is_handled():
    stub_backends()
    llm = FakeLLM([ai_calls(tool_call("delete_everything")), AIMessage(content="ok")])
    _, _, log = run(llm)
    assert log[0]["output"]["error"] == "unknown_tool"


def test_llm_failure_gives_friendly_message():
    answer, _, log = run(FakeLLM([ValueError("boom")]))
    assert "unavailable" in answer and log == []


def test_rate_limit_is_retried():
    graph_mod.time.sleep = lambda s: None
    llm = FakeLLM([RuntimeError("429 RESOURCE_EXHAUSTED"), AIMessage(content="recovered")])
    answer, _, _ = run(llm)
    assert answer == "recovered"


def test_final_node_falls_back_if_llm_dies():
    stub_backends()
    state = {"n": 0}

    def llm_script(messages):
        state["n"] += 1
        if "Do NOT call more tools" in str(messages[-1].content):
            raise ValueError("final failed")
        return ai_calls(tool_call("search_hr_documents", query="x"))

    answer, _, log = run(FakeLLM([llm_script]))
    assert len(log) == 5 and "Unresolved" in answer


if __name__ == "__main__":
    tests = [(n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except Exception as e:
            failed += 1
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
