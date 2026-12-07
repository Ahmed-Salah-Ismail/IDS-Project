"""
Setup checker: verifies that everything the project needs is installed and working.

Put this file in the project root (next to README.md) and run:
    python check_setup.py

It never prints your API key or passwords.
"""

import importlib
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

results = []


def check(name, fn):
    try:
        detail = fn()
        results.append((name, True, detail or ""))
        print(f"[ OK ] {name}" + (f"  ->  {detail}" if detail else ""))
    except Exception as e:
        msg = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
        results.append((name, False, msg))
        print(f"[FAIL] {name}  ->  {msg}")


# ------------------------------------------------------------------ 1. Python
def python_version():
    v = sys.version_info
    if v < (3, 10):
        raise RuntimeError(f"Python {v.major}.{v.minor} is too old (use 3.11)")
    if not (hasattr(sys, "real_prefix") or sys.prefix != getattr(sys, "base_prefix", sys.prefix)):
        raise RuntimeError("venv is not activated (run venv\\Scripts\\activate)")
    return f"Python {v.major}.{v.minor}.{v.micro} (venv active)"


# ---------------------------------------------------------------- 2. Packages
PACKAGES = ["pandas", "sklearn", "joblib", "dotenv", "chromadb", "sentence_transformers",
            "neo4j", "langgraph", "langchain_core", "langchain_google_genai"]


def packages():
    missing = []
    for p in PACKAGES:
        try:
            importlib.import_module(p)
        except Exception:
            missing.append(p)
    if missing:
        raise RuntimeError("missing/broken: " + ", ".join(missing))
    return f"{len(PACKAGES)} packages import fine"


# ------------------------------------------------------------------- 3. .env
def env_file():
    from dotenv import load_dotenv
    path = os.path.join(ROOT, ".env")
    if not os.path.exists(path):
        raise RuntimeError(".env not found in project root (is it named .env.txt?)")
    load_dotenv(path, override=True)
    problems = []
    if not os.getenv("GOOGLE_API_KEY"):
        problems.append("GOOGLE_API_KEY empty")
    uri = os.getenv("NEO4J_URI", "")
    if not uri:
        problems.append("NEO4J_URI empty")
    elif "localhost" in uri or "127.0.0.1" in uri:
        problems.append("NEO4J_URI still points to localhost (use your Aura URI)")
    if not os.getenv("NEO4J_PASSWORD"):
        problems.append("NEO4J_PASSWORD empty")
    if problems:
        raise RuntimeError("; ".join(problems))
    return f"NEO4J_URI={uri}"


# ---------------------------------------------------------------- 4. ML tool
def ml_tool():
    from ml_tool.predict import predict_attrition
    r = predict_attrition({"Age": 29, "OverTime": "Yes", "MonthlyIncome": 3000})
    if "error" in r:
        raise RuntimeError(f"{r['error']}: {r.get('detail', '')} "
                           "(run: python ml_tool\\train_model.py)")
    return f"prediction={r['prediction']}, probability={r['probability']}, risk={r['risk_level']}"


# ------------------------------------------------------------- 5. Vector tool
def vector_tool():
    from vector_tool.retrieve import retrieve_hr_docs
    r = retrieve_hr_docs("overtime policy", k=2)
    if isinstance(r, dict) and r.get("error"):
        raise RuntimeError(str(r["error"]) + " (run: python vector_tool\\build_db.py)")
    count = r.get("count") if isinstance(r, dict) else None
    if count is None and isinstance(r, dict):
        count = len(r.get("results", []))
    if not count:
        raise RuntimeError("search returned 0 results (run: python vector_tool\\build_db.py)")
    return f"{count} passages retrieved"


# -------------------------------------------------------------- 6. Graph tool
def graph_tool():
    from graph_tool.query_graph import query_hr_graph
    r = query_hr_graph("list_entities", "Department")
    if r.get("error") == "graph_unavailable":
        raise RuntimeError("cannot reach Neo4j - check URI/user/password and that the "
                           "Aura instance is Running")
    if r.get("error"):
        raise RuntimeError(f"{r['error']}")
    if not r.get("results"):
        raise RuntimeError("connected, but graph is empty (run: python graph_tool\\setup_neo4j.py)")
    p = query_hr_graph("risk_factor_mitigations", "OverTime")
    if not p.get("found"):
        raise RuntimeError("graph is incomplete (run: python graph_tool\\setup_neo4j.py --reset)")
    return f"departments={r['results']}, 'OverTime' has "\
           f"{len(p['result']['benefits'])} benefits linked"


# ---------------------------------------------------------------- 7. Gemini
def gemini():
    from langchain_google_genai import ChatGoogleGenerativeAI
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
    llm = ChatGoogleGenerativeAI(model=model, temperature=0)
    reply = llm.invoke("Reply with exactly one word: pong")
    content = reply.content
    if isinstance(content, list):
        content = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return f"model '{model}' replied: {str(content).strip()[:30]}"


# ----------------------------------------------------------- 8. Agent wiring
def agent_wiring():
    from agent.graph import build_graph
    build_graph(verbose=False)
    return "LangGraph agent compiles"


def main():
    print("=" * 62)
    print(" Project setup check")
    print("=" * 62)
    check("1. Python + venv", python_version)
    check("2. Python packages", packages)
    check("3. .env file", env_file)
    check("4. ML tool (model + predict)", ml_tool)
    check("5. Vector tool (ChromaDB)", vector_tool)
    check("6. Graph tool (Neo4j)", graph_tool)
    check("7. Gemini API", gemini)
    check("8. Agent (LangGraph)", agent_wiring)

    failed = [r for r in results if not r[1]]
    print("\n" + "=" * 62)
    if not failed:
        print(" Everything works. Start the agent with:  python agent\\main.py")
    else:
        print(f" {len(failed)} check(s) failed. Fix them in order (top to bottom):")
        for name, _, msg in failed:
            print(f"   - {name}: {msg}")
    print("=" * 62)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
