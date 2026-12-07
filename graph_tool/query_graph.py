"""
Graph query function (Neo4j).
Exposed to the agent as a LangGraph tool (see agent/tools.py).

The agent does NOT write Cypher. It picks one of a fixed set of query types and
gives a name; each query type maps to a parameterised Cypher template. This
keeps the tool safe (no injection, no destructive queries) and makes it hard
for the LLM to produce invalid queries.

Query types
-----------
list_entities            name = Department | JobRole | RiskFactor | Benefit |
                                 TrainingProgram | HRPolicy | RiskLevel
roles_in_department      name = department
department_risk_factors  name = department
role_profile             name = job role   (department, career path, resources, risk factors)
risk_factor_mitigations  name = risk factor OR dataset feature (e.g. "OverTime")
risk_level_actions       name = High | Medium | Low

Never raises: problems come back as {"error": ...}.
"""

import os
import sys
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv

load_dotenv(os.path.join(ROOT, ".env"))

URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
USER = os.getenv("NEO4J_USER", "neo4j")
PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")

ENTITY_LABELS = ["Department", "JobRole", "RiskFactor", "Benefit",
                 "TrainingProgram", "HRPolicy", "RiskLevel"]
QUERY_TYPES = ["list_entities", "roles_in_department", "department_risk_factors",
               "role_profile", "risk_factor_mitigations", "risk_level_actions"]

_driver = None


def _get_driver():
    global _driver
    if _driver is None:
        from neo4j import GraphDatabase
        _driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))
    return _driver


def _run(cypher: str, **params):
    with _get_driver().session() as session:
        return session.run(cypher, **params).data()


def _names(label: str):
    return [r["name"] for r in _run(f"MATCH (n:{label}) RETURN n.name AS name ORDER BY name")]


# --------------------------------------------------------------- query bodies
def _list_entities(name):
    label = next((l for l in ENTITY_LABELS if l.lower() == (name or "").lower()), None)
    if label is None:
        return {"error": "invalid_name",
                "detail": f"For list_entities, name must be one of {ENTITY_LABELS}"}
    return {"entity_type": label, "results": _names(label)}


def _roles_in_department(name):
    rows = _run(
        "MATCH (r:JobRole)-[:BELONGS_TO]->(d:Department) "
        "WHERE toLower(d.name)=toLower($n) "
        "RETURN d.name AS department, collect(r.name) AS roles", n=name)
    return rows[0] if rows else None


def _department_risk_factors(name):
    rows = _run(
        "MATCH (f:RiskFactor)-[:AFFECTS_DEPARTMENT]->(d:Department) "
        "WHERE toLower(d.name)=toLower($n) "
        "RETURN d.name AS department, collect({risk_factor: f.name, "
        "feature: f.feature, description: f.description}) AS risk_factors", n=name)
    if rows:
        return rows[0]
    # department may exist but have no linked factors
    exists = _run("MATCH (d:Department) WHERE toLower(d.name)=toLower($n) "
                  "RETURN d.name AS department", n=name)
    return {"department": exists[0]["department"], "risk_factors": []} if exists else None


def _role_profile(name):
    role = _run("MATCH (r:JobRole) WHERE toLower(r.name)=toLower($n) "
                "RETURN r.name AS role", n=name)
    if not role:
        return None
    role = role[0]["role"]
    out = {"role": role}
    out["departments"] = [r["d"] for r in _run(
        "MATCH (:JobRole {name:$r})-[:BELONGS_TO]->(d) RETURN d.name AS d", r=role)]
    out["promotes_to"] = [r["x"] for r in _run(
        "MATCH (:JobRole {name:$r})-[:CAREER_PATH_TO]->(x) RETURN x.name AS x", r=role)]
    out["promoted_from"] = [r["x"] for r in _run(
        "MATCH (x)-[:CAREER_PATH_TO]->(:JobRole {name:$r}) RETURN x.name AS x", r=role)]
    out["eligible_benefits"] = [r["x"] for r in _run(
        "MATCH (:JobRole {name:$r})-[:ELIGIBLE_FOR]->(x:Benefit) RETURN x.name AS x", r=role)]
    out["eligible_training"] = [r["x"] for r in _run(
        "MATCH (:JobRole {name:$r})-[:ELIGIBLE_FOR]->(x:TrainingProgram) RETURN x.name AS x", r=role)]
    out["risk_factors_hitting_this_role"] = [r["x"] for r in _run(
        "MATCH (f:RiskFactor)-[:AFFECTS_ROLE]->(:JobRole {name:$r}) RETURN f.name AS x", r=role)]
    return out


def _risk_factor_mitigations(name):
    factor = _run(
        "MATCH (f:RiskFactor) WHERE toLower(f.name)=toLower($n) OR toLower(f.feature)=toLower($n) "
        "RETURN f.name AS name, f.feature AS feature, f.description AS description", n=name)
    if not factor:
        return None
    f = factor[0]
    out = dict(f)
    out["benefits"] = _run(
        "MATCH (b:Benefit)-[:MITIGATES]->(:RiskFactor {name:$f}) "
        "RETURN b.name AS name, b.description AS description", f=f["name"])
    out["training_programs"] = _run(
        "MATCH (t:TrainingProgram)-[:MITIGATES]->(:RiskFactor {name:$f}) "
        "RETURN t.name AS name, t.description AS description", f=f["name"])
    out["policies"] = _run(
        "MATCH (p:HRPolicy)-[:ADDRESSES]->(:RiskFactor {name:$f}) "
        "RETURN p.name AS name, p.source_doc AS source_doc", f=f["name"])
    return out


def _risk_level_actions(name):
    rows = _run(
        "MATCH (l:RiskLevel) WHERE toLower(l.name)=toLower($n) "
        "OPTIONAL MATCH (p:HRPolicy)-[:DEFINES_ACTIONS_FOR]->(l) "
        "RETURN l.name AS risk_level, l.range AS range, l.actions AS actions, "
        "collect(p.name) AS defined_by", n=name)
    return rows[0] if rows else None


_DISPATCH = {
    "roles_in_department": (_roles_in_department, "Department"),
    "department_risk_factors": (_department_risk_factors, "Department"),
    "role_profile": (_role_profile, "JobRole"),
    "risk_factor_mitigations": (_risk_factor_mitigations, "RiskFactor"),
    "risk_level_actions": (_risk_level_actions, "RiskLevel"),
}


# ------------------------------------------------------------------ public API
def query_hr_graph(query_type: str, name: Optional[str] = None) -> dict:
    """Run one predefined query against the HR knowledge graph."""
    if query_type not in QUERY_TYPES:
        return {"error": "invalid_query_type",
                "detail": f"query_type must be one of {QUERY_TYPES}"}
    if not name or not str(name).strip():
        return {"error": "missing_name",
                "detail": "Provide 'name' (use query_type='list_entities' to see valid names)."}
    name = str(name).strip()

    try:
        if query_type == "list_entities":
            result = _list_entities(name)
            if "error" in result:
                return {"query_type": query_type, "name": name, **result}
            return {"query_type": query_type, "name": name, "count": len(result["results"]), **result}

        fn, label = _DISPATCH[query_type]
        result = fn(name)
        if result is None:
            return {
                "query_type": query_type, "name": name, "found": False,
                "note": f"No {label} named '{name}'. Valid names are listed in 'available'.",
                "available": _names(label),
            }
        return {"query_type": query_type, "name": name, "found": True, "result": result}

    except Exception as e:  # connection refused, auth failure, Cypher error...
        return {
            "query_type": query_type, "name": name, "error": "graph_unavailable",
            "detail": f"{type(e).__name__}: {e}",
            "hint": "Check that Neo4j is running and the graph was built "
                    "(python graph_tool/setup_neo4j.py).",
        }


if __name__ == "__main__":
    import json

    tests = [
        ("list_entities", "Department"),
        ("roles_in_department", "Sales"),
        ("role_profile", "Sales Representative"),
        ("risk_factor_mitigations", "OverTime"),      # lookup by dataset feature
        ("risk_level_actions", "High"),
        ("role_profile", "Astronaut"),                # not found -> lists valid names
    ]
    for qt, nm in tests:
        print(f"\n>>> {qt}({nm!r})")
        print(json.dumps(query_hr_graph(qt, nm), indent=2, ensure_ascii=False))
