"""
Streamlit chat interface for the Employee Attrition HR Assistant.

Run from the project root:
    streamlit run ui/app.py

The UI is only a front-end: it calls the same LangGraph agent as the command line
(agent/graph.py) and streams every iteration (tool, input, output) while the
agent works.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path = [ROOT] + [p for p in sys.path if os.path.abspath(p or ".") != HERE]

import streamlit as st  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"))

from agent.graph import _text, build_graph  # noqa: E402
from agent.state import MAX_ITERATIONS  # noqa: E402

st.set_page_config(page_title="HR Attrition Assistant", page_icon="🧑‍💼", layout="wide")

TOOL_BADGES = {
    "predict_attrition_risk": ("🤖", "ML model", "Attrition prediction"),
    "search_hr_documents": ("📚", "ChromaDB", "Semantic search over HR documents"),
    "query_hr_graph": ("🕸️", "Neo4j", "Knowledge-graph query"),
}
RISK_ICON = {"Low": "🟢", "Medium": "🟠", "High": "🔴"}

EXAMPLES = {
    "📚 Overtime policy": "What is our policy on overtime?",
    "🕸️ Sales roles & career path":
        "Which roles belong to the Sales department and what career path does a Sales Representative have?",
    "🧑‍💼 Full employee assessment":
        "Assess this employee: 29 years old, Sales Representative, monthly income 3000, works overtime, "
        "job satisfaction 1, 1 year at the company, 25 miles from home, single. "
        "What retention actions do you recommend?",
    "🔀 What-if scenario":
        "Employee: 27, Laboratory Technician, R&D, income 2500, overtime Yes, job satisfaction 2, "
        "2 years at company. How much would the risk change if overtime were removed and income rose to 4000?",
    "❓ Missing information": "Can you predict if my employee will leave?",
    "⚠️ Invalid input": "Predict attrition for an employee with OverTime = maybe, age = -5, job satisfaction 9.",
}


# ----------------------------------------------------------------- helpers
@st.cache_resource(show_spinner="Starting the agent...")
def get_app():
    return build_graph(verbose=False)  # console printing off; the UI shows the trace


def render_entry(entry: dict):
    """One iteration: tool badge, input and output."""
    icon, backend, _ = TOOL_BADGES.get(entry["action"], ("🔧", "tool", ""))
    out = entry["output"]
    failed = isinstance(out, dict) and "error" in out
    status = "⚠️ error" if failed else "✅ ok"
    st.markdown(f"**Iteration {entry['iteration']}/{MAX_ITERATIONS}** · {icon} `{entry['action']}` "
                f"({backend}) · {status}")
    if entry.get("reasoning"):
        st.caption(f"Reasoning: {entry['reasoning'][:300]}")
    c1, c2 = st.columns([1, 2])
    with c1:
        st.caption("Tool input")
        st.json(entry["input"], expanded=True)
    with c2:
        st.caption("Tool output")
        st.json(out, expanded=False)


def render_predictions(trace: list):
    """Metric cards for every ML prediction in the trace (with delta for what-if runs)."""
    preds = [e["output"] for e in trace
             if e["action"] == "predict_attrition_risk"
             and isinstance(e["output"], dict) and "probability" in e["output"]]
    if not preds:
        return
    cols = st.columns(len(preds))
    prev = None
    for i, (col, p) in enumerate(zip(cols, preds), start=1):
        with col:
            label = "Attrition probability" if len(preds) == 1 else f"Scenario {i}: probability"
            delta = None if prev is None else f"{(p['probability'] - prev) * 100:+.1f} pts"
            st.metric(label, f"{p['probability'] * 100:.1f}%", delta=delta, delta_color="inverse")
            st.caption(f"{RISK_ICON.get(p['risk_level'], '')} Risk level: **{p['risk_level']}** · "
                       f"{p['provided_features']} features given, {p['missing_features']} defaulted")
        prev = p["probability"]


def render_trace(trace: list, expanded=False):
    n = len(trace)
    with st.expander(f"🔍 Agent trace — {n} iteration{'s' if n != 1 else ''} used of {MAX_ITERATIONS}",
                     expanded=expanded):
        if not trace:
            st.write("No tools were needed: the agent answered directly (or asked for more information).")
        for e in trace:
            render_entry(e)
            st.divider()


def system_check():
    """Quick health check of every component (shown in the sidebar)."""
    rows = []
    rows.append(("Gemini API key", bool(os.getenv("GOOGLE_API_KEY")), os.getenv("GEMINI_MODEL", "gemini-flash-latest")))
    rows.append(("ML model file", os.path.exists(os.path.join(ROOT, "ml_tool", "artifacts", "model.pkl")),
                 "ml_tool/artifacts/model.pkl"))
    rows.append(("ChromaDB folder", os.path.isdir(os.path.join(ROOT, "vector_tool", "chroma_db")),
                 "vector_tool/chroma_db"))
    try:
        from graph_tool.query_graph import query_hr_graph
        r = query_hr_graph("list_entities", "Department")
        ok = bool(r.get("results"))
        rows.append(("Neo4j graph", ok, f"{len(r.get('results', []))} departments" if ok
                     else r.get("hint", r.get("error", "empty graph"))))
    except Exception as e:  # noqa: BLE001
        rows.append(("Neo4j graph", False, str(e)[:80]))
    return rows


# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🧑‍💼 HR Assistant")
    st.caption("LangGraph agent · ML · ChromaDB · Neo4j")
    st.info("Educational risk assessment only — never use it for real employment decisions.")

    st.subheader("Try an example")
    for label, question in EXAMPLES.items():
        if st.button(label, use_container_width=True, key=f"ex_{label}"):
            st.session_state["pending"] = question

    st.subheader("Controls")
    if st.button("🗑️ Clear conversation", use_container_width=True):
        st.session_state["messages"], st.session_state["history"] = [], []
        st.rerun()
    if st.button("🩺 Check system", use_container_width=True):
        for name, ok, detail in system_check():
            st.write(f"{'✅' if ok else '❌'} **{name}** — {detail}")

    st.caption(f"Max {MAX_ITERATIONS} tool actions per question. The agent may stop earlier.")

# -------------------------------------------------------------------- main
st.title("Employee Attrition HR Assistant")
st.caption("Ask about attrition risk, HR policies, benefits and retention plans. "
           "Give employee facts (age, role, income, overtime, satisfaction, tenure) to get a prediction.")

if not os.getenv("GOOGLE_API_KEY"):
    st.error("GOOGLE_API_KEY is not set. Copy `.env.example` to `.env`, paste your key "
             "(from https://aistudio.google.com) and restart.")
    st.stop()

st.session_state.setdefault("messages", [])   # what is displayed
st.session_state.setdefault("history", [])    # LangGraph messages (conversation memory)

for m in st.session_state["messages"]:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m["role"] == "assistant":
            render_predictions(m["trace"])
            render_trace(m["trace"])

prompt = st.chat_input("Ask a question about attrition, policies or an employee...")
prompt = prompt or st.session_state.pop("pending", None)

if prompt:
    st.session_state["messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        trace, answer, final_messages = [], "", None
        status = st.status("Agent is thinking...", expanded=True)
        try:
            from langchain_core.messages import HumanMessage

            app = get_app()
            inputs = {"messages": st.session_state["history"] + [HumanMessage(content=prompt)],
                      "iteration": 0, "tool_log": []}
            state = None
            for state in app.stream(inputs, config={"recursion_limit": 40}, stream_mode="values"):
                log = state.get("tool_log", [])
                while len(trace) < len(log):          # a new iteration finished
                    entry = log[len(trace)]
                    trace.append(entry)
                    with status:
                        render_entry(entry)
                        st.divider()
                    status.update(label=f"Agent is working... ({len(trace)}/{MAX_ITERATIONS} actions)")
            final_messages = state["messages"]
            answer = _text(final_messages[-1].content).strip() or "(empty answer)"
            status.update(label=f"Done — {len(trace)} tool action{'s' if len(trace) != 1 else ''} used",
                          state="complete", expanded=False)
        except Exception as e:  # noqa: BLE001
            answer = f"⚠️ Something went wrong: `{type(e).__name__}: {str(e)[:300]}`"
            status.update(label="Error", state="error")

        st.markdown(answer)
        render_predictions(trace)
        render_trace(trace)

    if final_messages is not None:
        st.session_state["history"] = final_messages
    st.session_state["messages"].append({"role": "assistant", "content": answer, "trace": trace})
