"""
Build the HR knowledge graph in Neo4j.

Usage:
    python graph_tool/setup_neo4j.py            # create / update (idempotent, uses MERGE)
    python graph_tool/setup_neo4j.py --reset    # wipe the database first

Connection settings come from .env (NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD).
Works with local Docker (bolt://localhost:7687) and Neo4j Aura (neo4j+s://...).

Graph schema
------------
(JobRole)-[:BELONGS_TO]->(Department)
(JobRole)-[:CAREER_PATH_TO]->(JobRole)
(JobRole)-[:ELIGIBLE_FOR]->(Benefit | TrainingProgram)
(RiskFactor)-[:AFFECTS_ROLE]->(JobRole)
(RiskFactor)-[:AFFECTS_DEPARTMENT]->(Department)
(HRPolicy)-[:ADDRESSES]->(RiskFactor)
(Benefit | TrainingProgram)-[:MITIGATES]->(RiskFactor)
(HRPolicy)-[:DEFINES_ACTIONS_FOR]->(RiskLevel)
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv(os.path.join(ROOT, ".env"))

from graph_tool import graph_data as G  # noqa: E402

URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
USER = os.getenv("NEO4J_USER", "neo4j")
PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")

LABELS = ["Department", "JobRole", "RiskFactor", "Benefit",
          "TrainingProgram", "HRPolicy", "RiskLevel"]


def build(session):
    # Uniqueness constraints (also create indexes on name)
    for label in LABELS:
        session.run(
            f"CREATE CONSTRAINT {label.lower()}_name IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.name IS UNIQUE"
        )

    for d in G.DEPARTMENTS:
        session.run("MERGE (:Department {name:$n})", n=d)

    for role, depts in G.JOB_ROLES.items():
        session.run("MERGE (:JobRole {name:$n})", n=role)
        for d in depts:
            session.run(
                "MATCH (r:JobRole {name:$r}), (d:Department {name:$d}) "
                "MERGE (r)-[:BELONGS_TO]->(d)", r=role, d=d)

    for a, b in G.CAREER_PATHS:
        session.run(
            "MATCH (a:JobRole {name:$a}), (b:JobRole {name:$b}) "
            "MERGE (a)-[:CAREER_PATH_TO]->(b)", a=a, b=b)

    for name, (feature, desc) in G.RISK_FACTORS.items():
        session.run(
            "MERGE (r:RiskFactor {name:$n}) SET r.feature=$f, r.description=$d",
            n=name, f=feature, d=desc)

    for name, info in G.RISK_LEVELS.items():
        session.run(
            "MERGE (l:RiskLevel {name:$n}) SET l.range=$r, l.actions=$a",
            n=name, r=info["range"], a=info["actions"])

    for name, doc in G.POLICIES.items():
        session.run("MERGE (p:HRPolicy {name:$n}) SET p.source_doc=$d", n=name, d=doc)
    for level in G.RISK_LEVELS:
        session.run(
            "MATCH (p:HRPolicy {name:$p}), (l:RiskLevel {name:$l}) "
            "MERGE (p)-[:DEFINES_ACTIONS_FOR]->(l)", p=G.RETENTION_POLICY, l=level)

    for name, desc in G.BENEFITS.items():
        session.run("MERGE (b:Benefit {name:$n}) SET b.description=$d", n=name, d=desc)
    for name, desc in G.TRAININGS.items():
        session.run("MERGE (t:TrainingProgram {name:$n}) SET t.description=$d", n=name, d=desc)

    # Eligibility: benefits -> every role; trainings -> listed roles (None = all)
    all_roles = list(G.JOB_ROLES)
    for b in G.BENEFITS:
        for role in all_roles:
            session.run(
                "MATCH (r:JobRole {name:$r}), (b:Benefit {name:$b}) "
                "MERGE (r)-[:ELIGIBLE_FOR]->(b)", r=role, b=b)
    for t, roles in G.ELIGIBILITY.items():
        for role in (all_roles if roles is None else roles):
            session.run(
                "MATCH (r:JobRole {name:$r}), (t:TrainingProgram {name:$t}) "
                "MERGE (r)-[:ELIGIBLE_FOR]->(t)", r=role, t=t)

    for factor, roles in G.FACTOR_AFFECTS_ROLES.items():
        for role in roles:
            session.run(
                "MATCH (f:RiskFactor {name:$f}), (r:JobRole {name:$r}) "
                "MERGE (f)-[:AFFECTS_ROLE]->(r)", f=factor, r=role)
    for factor, depts in G.FACTOR_AFFECTS_DEPARTMENTS.items():
        for d in depts:
            session.run(
                "MATCH (f:RiskFactor {name:$f}), (d:Department {name:$d}) "
                "MERGE (f)-[:AFFECTS_DEPARTMENT]->(d)", f=factor, d=d)

    for policy, factors in G.POLICY_ADDRESSES.items():
        for f in factors:
            session.run(
                "MATCH (p:HRPolicy {name:$p}), (f:RiskFactor {name:$f}) "
                "MERGE (p)-[:ADDRESSES]->(f)", p=policy, f=f)

    for resource, factors in G.MITIGATES.items():
        for f in factors:
            session.run(
                "MATCH (x {name:$x}), (f:RiskFactor {name:$f}) "
                "WHERE x:Benefit OR x:TrainingProgram "
                "MERGE (x)-[:MITIGATES]->(f)", x=resource, f=f)


def main():
    reset = "--reset" in sys.argv
    print(f"Connecting to {URI} as {USER} ...")
    driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))
    try:
        driver.verify_connectivity()
    except Exception as e:
        print(f"\n[ERROR] Cannot connect to Neo4j: {e}")
        print("  - Is the container running?  docker ps")
        print("  - Are NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD in .env correct?")
        sys.exit(1)

    with driver.session() as session:
        if reset:
            print("Wiping existing graph ...")
            session.run("MATCH (n) DETACH DELETE n")
        build(session)

        nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
        rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
        print(f"\nDone. Graph now has {nodes} nodes and {rels} relationships.")
        for rec in session.run(
                "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS c ORDER BY label"):
            print(f"   {rec['label']:<16} {rec['c']}")
    driver.close()


if __name__ == "__main__":
    main()
