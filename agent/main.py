"""
Command-line interface for the Employee Attrition HR Assistant.

Run from the project root:
    python agent/main.py          (or: python -m agent.main)

Commands inside the chat:  /clear  start a new conversation   |   exit  quit
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# Put the project root on sys.path (so `agent`, `ml_tool`, ... import) and make sure the
# agent/ folder itself is NOT on it (its graph.py/state.py/tools.py would shadow others).
sys.path = [ROOT] + [p for p in sys.path if os.path.abspath(p or ".") != HERE]

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"))

BANNER = """
==============================================================
  Employee Attrition HR Assistant   (LangGraph + ML + ChromaDB + Neo4j)
  Educational risk assessment only - not for real HR decisions.
  Type your question. Commands: /clear  |  exit
==============================================================
"""


def main():
    if not os.getenv("GOOGLE_API_KEY"):
        print("GOOGLE_API_KEY is not set.\n"
              "  1. Get a key from https://aistudio.google.com  (Get API key)\n"
              "  2. Copy .env.example to .env and paste the key in it.")
        sys.exit(1)

    from agent.graph import ask, build_graph

    try:
        app = build_graph()
    except Exception as e:
        print(f"Could not start the agent: {type(e).__name__}: {e}")
        sys.exit(1)

    print(BANNER)
    history = []
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            print("Bye!")
            break
        if question.lower() == "/clear":
            history = []
            print("Conversation cleared.")
            continue

        print("   (thinking... press Ctrl+C to cancel)")
        try:
            answer, history, _ = ask(app, history, question)
        except KeyboardInterrupt:
            print("\n[Cancelled] You can ask another question.")
            continue
        except Exception as e:  # last line of defence: never crash the CLI
            print(f"\n[Unexpected error] {type(e).__name__}: {e}")
            continue
        print(f"\nAssistant: {answer}")


if __name__ == "__main__":
    main()
