"""
LangGraph workflow for the Employee Attrition HR Assistant.

                 +-----------+   tool calls?   +-----------+
  user question ->  agent     | ------yes-----> |   tools   |
                 |  (LLM)    | <---budget left-|  (execute)|
                 +-----------+                 +-----------+
                     | no tool calls                 | 5 iterations used
                     v                               v
                    END                        +-----------+
                  (final answer)               |   final   | -> END
                                               +-----------+

* agent  : LLM node. Reads the conversation + tool results, then either calls
           tool(s), asks the user for missing info, or writes the final answer.
* tools  : executes the requested tool calls, enforces the 5-iteration budget,
           catches every error, logs each iteration.
* final  : only reached when the budget is exhausted. Writes the answer from what
           was found and says what is still unresolved.

One "iteration" = one executed tool action (decide -> execute). The agent may stop
after 0, 1, ... or 5 iterations depending on the question.
"""

import json
import os
import time
from datetime import datetime

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, StateGraph
from pydantic import ValidationError

from agent.state import MAX_ITERATIONS, AgentState
from agent.tools import TOOLS, TOOLS_BY_NAME

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(ROOT, "logs")
LOG_FILE = os.path.join(LOG_DIR, "agent_log.jsonl")

SYSTEM_PROMPT = """You are an Employee Attrition HR Assistant. You help HR staff understand
attrition risk and find relevant retention resources. This is EDUCATIONAL decision support only:
predictions must never be used for real employment decisions (hiring, firing, promotion, pay).

You have three tools:
- predict_attrition_risk : ML model -> attrition probability and risk level (Low/Medium/High)
- search_hr_documents    : semantic search over HR policy documents (returns source file names)
- query_hr_graph         : knowledge graph of roles, departments, risk factors, benefits,
                           training programs and policies

HOW TO WORK
1. Decide what the question needs. Call only the tools that help; stop as soon as you can
   answer well. Simple policy questions may need one tool, a full employee assessment
   typically needs prediction + policies + graph.
2. If the user wants a prediction but gave no employee data, ASK for just the 6-8 key facts
   (age, job role, monthly income, overtime, job satisfaction, years at company; optionally
   department, marital status, distance from home) and say everything else is optional.
   Do NOT list every field.
   ONLY pass to predict_attrition_risk the values the user explicitly stated. NEVER infer or
   add a field from context (e.g. do not set JobLevel because the title is "Manager", do not
   guess Department, MaritalStatus or any rating). Never claim the user provided something
   they did not say.
   Never change, round or "fix" a value the user gave. If a value is invalid or not one of the
   allowed options (e.g. OverTime = "maybe", age = -5), do NOT substitute a guess: leave that
   field out (or pass it unchanged so the tool reports the error) and tell the user.
3. After a prediction, tie advice to the employee's OWN values (e.g. overtime = Yes, low
   satisfaction), then use the graph (risk_factor_mitigations, risk_level_actions) and
   documents to find concrete resources. Call risk_level_actions with the EXACT risk_level
   returned by the model; if you also mention actions of a higher band, say clearly that they
   belong to that higher band. 'top_global_factors' are the model's overall
   important features, NOT reasons for this employee - do not present them as such.
4. For "what if" questions, call the prediction tool again with the changed values and
   compare the probabilities.
5. If a tool returns an error, read it: fix the input and retry once, try another tool, or
   tell the user what could not be retrieved. Never pretend a failed tool worked.
6. You have at most {max_it} tool actions per question; {used} used so far.

ANSWER RULES
- Base every statement on tool results. Do not invent numbers, policies, benefits or sources.
- Quote the probability and risk level exactly as returned. 'prediction' uses a 50% cutoff
  while 'risk_level' uses the policy bands, so they can differ (e.g. Yes + Medium): explain
  this briefly instead of presenting them as contradictory. State how many features were
  provided vs. filled with defaults.
- Mention sources: document file names from search results and node names from the graph.
- If something could not be found, say so plainly.
- Be concise and well organised. Reply in the same language the user writes in.
"""


# ------------------------------------------------------------------ helpers
def _text(content) -> str:
    """Flatten AIMessage.content (str or list of blocks) to plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "".join(parts)


def _short(obj, limit=600) -> str:
    s = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, default=str)
    return s if len(s) <= limit else s[:limit] + f"... [{len(s) - limit} more chars]"


def _is_rate_limit(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".lower()
    return any(t in msg for t in ("429", "resource_exhausted", "rate limit", "quota",
                                  "503", "unavailable", "overloaded",
                                  "timeout", "timed out", "deadline"))


def invoke_with_retry(llm, messages, retries=3, base_delay=4.0):
    """Call the LLM; retry with exponential backoff on rate-limit / overload errors."""
    for attempt in range(retries + 1):
        try:
            return llm.invoke(messages)
        except Exception as e:
            if attempt < retries and _is_rate_limit(e):
                delay = base_delay * (2 ** attempt)
                print(f"   [LLM busy/rate-limited, retrying in {delay:.0f}s "
                      f"({attempt + 1}/{retries})]")
                time.sleep(delay)
                continue
            raise


class IterationLogger:
    """Prints each iteration and appends it to logs/agent_log.jsonl."""

    def __init__(self, verbose=True, path=LOG_FILE):
        self.verbose = verbose
        self.path = path

    def log(self, entry: dict):
        if self.verbose:
            print(f"\n[Iteration {entry['iteration']}/{MAX_ITERATIONS}] "
                  f"action: {entry['action']}")
            if entry.get("reasoning"):
                print(f"   reasoning: {_short(entry['reasoning'], 300)}")
            print(f"   input : {_short(entry['input'])}")
            print(f"   output: {_short(entry['output'])}")
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                rec = {"time": datetime.now().isoformat(timespec="seconds"), **entry}
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        except OSError:
            pass  # logging must never crash the agent


def fallback_summary(tool_log: list) -> str:
    """Deterministic answer used if the LLM cannot write the final summary."""
    lines = [f"I used all {MAX_ITERATIONS} allowed tool actions. Raw findings:"]
    for e in tool_log:
        lines.append(f"- Iteration {e['iteration']} ({e['action']}): {_short(e['output'], 300)}")
    lines.append("Unresolved: I could not write a full answer; please narrow the question "
                 "or ask a follow-up.")
    return "\n".join(lines)


# -------------------------------------------------------------------- graph
def build_graph(llm=None, verbose=True, log_path=None):
    """Compile the LangGraph agent. Pass `llm` to inject a different / fake model."""
    if llm is None:
        from langchain_google_genai import ChatGoogleGenerativeAI
        model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
        try:
            # timeout: never hang silently; max_retries=1: our own retry loop
            # (invoke_with_retry) does the waiting AND prints what is happening.
            llm = ChatGoogleGenerativeAI(model=model, temperature=0,
                                         timeout=60, max_retries=1)
        except Exception:  # older/newer library versions with different argument names
            llm = ChatGoogleGenerativeAI(model=model, temperature=0)
    llm_with_tools = llm.bind_tools(TOOLS)
    logger = IterationLogger(verbose=verbose, path=log_path or LOG_FILE)

    # ---------------------------------------------------------------- LLM node
    def agent_node(state: AgentState):
        system = SystemMessage(content=SYSTEM_PROMPT.format(
            max_it=MAX_ITERATIONS, used=state.get("iteration", 0)))
        try:
            response = invoke_with_retry(llm_with_tools, [system] + state["messages"])
        except Exception as e:
            reason = f"{type(e).__name__}: {str(e)[:300]}"
            print(f"\n[LLM ERROR] {reason}")
            return {"messages": [AIMessage(content=(
                "Sorry, the language model is unavailable right now "
                f"({reason}). Please try again in a moment."))]}

        if not response.tool_calls and not _text(response.content).strip():
            response = AIMessage(content="I could not produce an answer. "
                                         "Could you rephrase or give more details?")
        return {"messages": [response]}

    def after_agent(state: AgentState):
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else END

    # --------------------------------------------------------------- tool node
    def tool_node(state: AgentState):
        last = state["messages"][-1]
        reasoning = _text(last.content).strip()
        iteration = state.get("iteration", 0)
        tool_msgs, log_entries = [], []

        for call in last.tool_calls:
            name = call["name"]
            # drop fields the model left empty (None) so logs stay readable
            args = {k: v for k, v in (call.get("args") or {}).items() if v is not None}

            if iteration >= MAX_ITERATIONS:
                result = {"error": "iteration_limit_reached",
                          "detail": "This action was NOT executed: the 5-iteration budget is used up."}
            else:
                iteration += 1
                tool = TOOLS_BY_NAME.get(name)
                if tool is None:
                    result = {"error": "unknown_tool",
                              "detail": f"No tool named '{name}'.",
                              "available_tools": list(TOOLS_BY_NAME)}
                else:
                    try:
                        try:
                            result = tool.invoke(args)
                        except ValidationError:
                            # The LLM-facing schema rejected the arguments. Let the real backend
                            # judge them: it validates every field and returns ALL problems in a
                            # clear, structured error the LLM can act on.
                            result = tool.func(**args)
                    except Exception as e:  # unusable args, backend crash, ...
                        result = {"error": "tool_failed",
                                  "detail": f"{type(e).__name__}: {str(e)[:500]}"}

                entry = {"iteration": iteration, "reasoning": reasoning,
                         "action": name, "input": args, "output": result}
                log_entries.append(entry)
                logger.log(entry)

            tool_msgs.append(ToolMessage(
                content=json.dumps(result, ensure_ascii=False, default=str),
                tool_call_id=call["id"], name=name))

        return {"messages": tool_msgs, "iteration": iteration, "tool_log": log_entries}

    def after_tools(state: AgentState):
        return "final" if state["iteration"] >= MAX_ITERATIONS else "agent"

    # -------------------------------------------------------------- final node
    def final_node(state: AgentState):
        instruction = HumanMessage(content=(
            f"You have used all {MAX_ITERATIONS} tool actions. Do NOT call more tools. "
            "Write the final answer using ONLY the tool results above. Clearly separate: "
            "(1) what you found, (2) what is still unresolved or could not be checked. "
            "For (2), go through the user's ORIGINAL request item by item and explicitly list "
            "every requested item you did not complete or only partly covered because of the limit."))
        try:
            response = invoke_with_retry(llm, [SystemMessage(content=SYSTEM_PROMPT.format(
                max_it=MAX_ITERATIONS, used=MAX_ITERATIONS))] + state["messages"] + [instruction])
            text = _text(response.content).strip()
        except Exception:
            text = ""
        if not text:
            text = fallback_summary(state.get("tool_log", []))
        return {"messages": [AIMessage(content=text)]}

    # ------------------------------------------------------------------- wiring
    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    g.add_node("tools", tool_node)
    g.add_node("final", final_node)
    g.set_entry_point("agent")
    g.add_conditional_edges("agent", after_agent, {"tools": "tools", END: END})
    g.add_conditional_edges("tools", after_tools, {"agent": "agent", "final": "final"})
    g.add_edge("final", END)
    return g.compile()


def ask(app, history: list, question: str):
    """Run one user question. Returns (answer_text, updated_history, tool_log)."""
    messages = history + [HumanMessage(content=question)]
    out = app.invoke(
        {"messages": messages, "iteration": 0, "tool_log": []},
        config={"recursion_limit": 40},
    )
    answer = _text(out["messages"][-1].content).strip()
    return answer, out["messages"], out["tool_log"]
