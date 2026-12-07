"""
Live test scenarios (needs GOOGLE_API_KEY, Neo4j running + built, ChromaDB built).
Runs a set of questions through the real agent and saves the full transcript
(question, every iteration, final answer) to logs/test_transcript.md  -> deliverable "Test Logs".

Run:  python tests/run_scenarios.py
"""

import json
import os
import sys
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"))

from agent.graph import ask, build_graph  # noqa: E402

SCENARIOS = [
    ("1. Policy-only question (should need ONE tool, stop early)",
     ["What is our policy on overtime?"]),
    ("2. Graph-only question",
     ["Which roles belong to the Sales department and what career path does a Sales Representative have?"]),
    ("3. Full employee assessment (prediction + documents + graph)",
     ["Assess this employee: 29 years old, Sales Representative in Sales, monthly income 3000, "
      "works overtime, job satisfaction 1, 1 year at the company, 25 miles from home, single. "
      "What retention actions do you recommend?"]),
    ("4. What-if comparison (several predictions)",
     ["Employee: 27, Laboratory Technician, R&D, income 2500, overtime Yes, job satisfaction 2, "
      "2 years at company. How much would the risk change if overtime were removed and income rose to 4000?"]),
    ("5. Missing information (agent should ask, not invent)",
     ["Can you predict if my employee will leave?"]),
    ("6. Invalid input (tool error handling)",
     ["Predict attrition for an employee with OverTime = maybe, age = -5, job satisfaction 9."]),
    ("7. Out-of-scope question (must not invent an answer)",
     ["What is the weather in Cairo today?"]),
    ("8. Multi-turn: ask for data, then provide it",
     ["Can you predict if my employee will leave?",
      "He is 45, Manager, income 12000, no overtime, job satisfaction 4, 15 years at the company."]),
    ("9. Budget exhaustion (needs more than 5 tool calls -> final answer with 'unresolved')",
     ["Compare the attrition risk of two employees: (a) Sales Representative, age 26, income 2800, "
      "overtime Yes, job satisfaction 1, 1 year at company; (b) Research Scientist, age 38, income 6000, "
      "overtime Yes, job satisfaction 2, 8 years at company. For EACH role also list from the graph the "
      "eligible training and the risk factors, and for EACH search the documents for retention actions. "
      "Then give a full side-by-side plan."]),
]


def main():
    app = build_graph(verbose=True)
    out_path = os.path.join(ROOT, "logs", "test_transcript.md")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# Agent test transcript\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}\n")
        for title, questions in SCENARIOS:
            print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")
            f.write(f"\n## {title}\n")
            history = []
            for q in questions:
                print(f"\nYou: {q}")
                f.write(f"\n**User:** {q}\n")
                try:
                    answer, history, log = ask(app, history, q)
                except Exception as e:
                    answer, log = f"[CRASH] {type(e).__name__}: {e}", []
                print(f"\nAssistant: {answer}")
                f.write(f"\n**Iterations used:** {len(log)}\n")
                for e in log:
                    out = json.dumps(e["output"], ensure_ascii=False, default=str)
                    out = out if len(out) <= 800 else out[:800] + f"... [{len(out) - 800} more chars]"
                    f.write(f"- **Iteration {e['iteration']}/5** - `{e['action']}`\n"
                            f"  - input: `{json.dumps(e['input'], ensure_ascii=False)}`\n"
                            f"  - output: `{out}`\n")
                f.write(f"\n**Assistant:** {answer}\n")
                time.sleep(2)  # be gentle with the free-tier rate limit
    print(f"\nTranscript saved to {out_path}")


if __name__ == "__main__":
    main()
