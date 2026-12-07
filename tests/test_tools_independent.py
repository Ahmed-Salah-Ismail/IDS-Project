"""
Independent tool tests: each of the three tools is tested ALONE (no agent, no LLM).
Requires: model trained, ChromaDB built, Neo4j reachable and graph built.

Run:  python tests/test_tools_independent.py
Output: console + logs/tools_independent_test.md   (-> deliverable "Test Logs")
"""

import json
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

LOG_PATH = os.path.join(ROOT, "logs", "tools_independent_test.md")
RESULTS = []  # (tool, title, passed)
LINES = []


def short(obj, n=600):
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return s if len(s) <= n else s[:n] + f"... [{len(s) - n} more chars]"


def case(tool, title, call, check):
    """Run call(); check(result) -> bool decides PASS/FAIL. Never crashes the test run."""
    try:
        result = call()
        ok = bool(check(result))
    except Exception as e:  # noqa: BLE001
        result, ok = {"test_crashed": f"{type(e).__name__}: {e}"}, False
    RESULTS.append((tool, title, ok))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {tool:<7} {title}")
    LINES.append(f"### [{mark}] {tool} - {title}\n\n```json\n{short(result)}\n```\n")


# ------------------------------------------------------------------- ML tool
def test_ml():
    from ml_tool.predict import predict_attrition as p

    good = {"Age": 29, "MonthlyIncome": 3000, "OverTime": "Yes", "JobSatisfaction": 1,
            "YearsAtCompany": 1, "JobRole": "Sales Representative", "MaritalStatus": "Single"}
    case("ML", "valid input -> structured prediction", lambda: p(good),
         lambda r: r["prediction"] in ("Yes", "No") and 0 <= r["probability"] <= 1
         and r["risk_level"] in ("Low", "Medium", "High") and r["provided_features"] == 7)
    case("ML", "minimal input (2 features) -> defaults fill the rest",
         lambda: p({"Age": 40, "OverTime": "No"}),
         lambda r: "probability" in r and r["missing_features"] == 28)
    case("ML", "case-insensitive / snake_case feature names",
         lambda: p({"age": 40, "over_time": "no", "job_role": "manager"}),
         lambda r: r.get("provided_features") == 3)
    case("ML", "what-if: removing overtime changes the probability",
         lambda: (p({**good, "OverTime": "Yes"}), p({**good, "OverTime": "No"})),
         lambda r: r[0]["probability"] != r[1]["probability"])
    case("ML", "invalid category -> structured error with valid values",
         lambda: p({"OverTime": "maybe"}),
         lambda r: r["error"] == "invalid_input" and r["details"][0]["valid_values"] == ["No", "Yes"])
    case("ML", "out-of-range numbers -> error lists every problem",
         lambda: p({"Age": -5, "JobSatisfaction": 9}),
         lambda r: r["error"] == "invalid_input" and len(r["details"]) == 2)
    case("ML", "non-numeric value -> error", lambda: p({"Age": "abc"}),
         lambda r: r["error"] == "invalid_input")
    case("ML", "unknown feature names only -> error", lambda: p({"Foo": 1}),
         lambda r: r["error"] == "no_valid_features")
    case("ML", "empty input -> error", lambda: p({}), lambda r: r["error"] == "invalid_input")


# --------------------------------------------------------------- Vector tool
def test_vector():
    from vector_tool.retrieve import retrieve_hr_docs as r

    def sources(res):
        return {x["source"] for x in res["results"]}

    case("Vector", "'overtime policy' finds overtime_policy.txt",
         lambda: r("overtime policy", k=3),
         lambda x: x["count"] >= 1 and "overtime_policy.txt" in sources(x))
    case("Vector", "semantic match without keywords ('reduce employee burnout')",
         lambda: r("how can we reduce employee burnout", k=3), lambda x: x["count"] >= 1)
    case("Vector", "career growth question", lambda: r("promotion and career growth", k=3),
         lambda x: x["count"] >= 1 and "career_development.txt" in sources(x))
    case("Vector", "results carry content + source + distance",
         lambda: r("salary and benefits", k=2),
         lambda x: all({"content", "source", "distance"} <= set(i) for i in x["results"]) and x["count"] >= 1)
    case("Vector", "k limits the number of passages", lambda: r("retention actions", k=1),
         lambda x: x["count"] <= 1)
    case("Vector", "irrelevant question -> zero results (threshold works)",
         lambda: r("what is the weather today", k=3), lambda x: x["count"] == 0 and "note" in x)
    case("Vector", "empty query -> error, no crash", lambda: r("   "), lambda x: "error" in x)


# ---------------------------------------------------------------- Graph tool
def test_graph():
    from graph_tool.query_graph import query_hr_graph as q

    case("Graph", "list_entities Department -> 3 departments",
         lambda: q("list_entities", "Department"), lambda x: x["count"] == 3)
    case("Graph", "roles_in_department Sales", lambda: q("roles_in_department", "Sales"),
         lambda x: "Sales Representative" in x["result"]["roles"])
    case("Graph", "role_profile Laboratory Technician (career path)",
         lambda: q("role_profile", "Laboratory Technician"),
         lambda x: "Research Scientist" in x["result"]["promotes_to"])
    case("Graph", "risk_factor_mitigations by dataset feature name 'OverTime'",
         lambda: q("risk_factor_mitigations", "OverTime"),
         lambda x: x["found"] and len(x["result"]["benefits"]) >= 1 and len(x["result"]["policies"]) >= 1)
    case("Graph", "risk_level_actions High", lambda: q("risk_level_actions", "High"),
         lambda x: len(x["result"]["actions"]) == 4)
    case("Graph", "department_risk_factors R&D", lambda: q("department_risk_factors", "Research & Development"),
         lambda x: x["found"])
    case("Graph", "names are case-insensitive", lambda: q("roles_in_department", "sALES"),
         lambda x: x["found"])
    case("Graph", "unknown entity -> found=false + list of valid names",
         lambda: q("role_profile", "Astronaut"),
         lambda x: x["found"] is False and len(x["available"]) > 0)
    case("Graph", "invalid query_type -> error", lambda: q("drop_database", "x"),
         lambda x: x["error"] == "invalid_query_type")
    case("Graph", "missing name -> error", lambda: q("role_profile", None),
         lambda x: x["error"] == "missing_name")


def main():
    print("=" * 66 + "\n Independent tool tests (no agent, no LLM)\n" + "=" * 66)
    for name, fn in (("ML", test_ml), ("Vector", test_vector), ("Graph", test_graph)):
        try:
            fn()
        except Exception as e:  # noqa: BLE001  (e.g. missing package)
            RESULTS.append((name, "tool could not be loaded", False))
            print(f"[FAIL] {name:<7} could not load tool: {type(e).__name__}: {e}")
            LINES.append(f"### [FAIL] {name} - could not load tool\n\n`{type(e).__name__}: {e}`\n")

    passed = sum(1 for *_, ok in RESULTS if ok)
    summary = f"{passed}/{len(RESULTS)} passed"
    per_tool = {t: [ok for tt, _, ok in RESULTS if tt == t] for t in ("ML", "Vector", "Graph")}
    print("\n" + summary + "   " + "  ".join(f"{t}: {sum(v)}/{len(v)}" for t, v in per_tool.items()))

    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write(f"# Independent tool tests\n\nGenerated {datetime.now():%Y-%m-%d %H:%M}  -  **{summary}**\n\n")
        f.write("\n".join(LINES))
    print(f"Log saved to {LOG_PATH}")
    sys.exit(0 if passed == len(RESULTS) else 1)


if __name__ == "__main__":
    main()
