# Employee Attrition HR Assistant (Project 8)

Course: Introduction to Data Science

An agentic AI application built with **LangGraph**. An LLM (Gemini) understands HR questions,
chooses between three tools, reads their results and writes a grounded answer.

| Tool | Technology | What it does |
|------|------------|--------------|
| ML classifier | scikit-learn RandomForest (IBM HR Attrition dataset) | Predicts attrition probability and risk level (Low / Medium / High) |
| Vector search | ChromaDB + `all-MiniLM-L6-v2` | Semantic search over 7 HR policy documents |
| Knowledge graph | Neo4j | Relationships between departments, job roles, risk factors, benefits, training programs and policies |

> **Educational decision support only.** Predictions must never be used for real employment decisions.
> The dataset is public and anonymised. LangGraph controls the workflow; it is not a database, and RAG is
> a retrieval technique, not LangGraph.

## Architecture

![Architecture diagram](docs/architecture.png)

(Same workflow as an editable Mermaid diagram:)

```mermaid
flowchart TD
    U([User question]) --> A["agent (LLM node)<br/>reason + select tool"]
    A -->|tool calls?| D{{"tool calls<br/>requested?"}}
    D -- "no: final answer / ask user" --> E([END])
    D -- yes --> T["tools node<br/>execute + log + error handling<br/>iteration += 1"]
    T --> M["ml_tool<br/>predict_attrition_risk"]
    T --> V["vector_tool<br/>search_hr_documents (ChromaDB)"]
    T --> G["graph_tool<br/>query_hr_graph (Neo4j)"]
    M --> R{{"iteration >= 5?"}}
    V --> R
    G --> R
    R -- "no: observe / retry" --> A
    R -- "yes: budget used up" --> F["final node<br/>what was found + what is unresolved"]
    F --> E
```

**State** (`agent/state.py`): `messages`, `iteration` (counter), `tool_log`.

**Agent loop rules** (all implemented in `agent/graph.py`):
- Maximum **5 iterations** per question; one iteration = one executed tool action. The agent decides after every result and **may stop early** (0-5 tool calls).
- If several tool calls arrive in one message, only the remaining budget is executed; the rest get an `iteration_limit_reached` result.
- Tool results are returned to the LLM as **JSON**.
- Invalid inputs, unknown tools, backend crashes and LLM failures are caught and returned as structured errors, so the agent never crashes. Rate-limit (429) errors are retried with exponential backoff.
- When the 5 iterations are used up, the **final node** writes an answer stating what was found and what is unresolved (with a deterministic fallback if the LLM fails).
- Every iteration is logged (number, reasoning if the model gave any, action, tool input, tool output) to the console and to `logs/agent_log.jsonl`.
- The system prompt forbids inventing values or sources and requires citing document file names and graph node names.

## Project structure

```
agent/          graph.py (LangGraph workflow) | state.py | tools.py | main.py (CLI)
ui/             app.py (Streamlit chat interface)
ml_tool/        train_model.py | predict.py | artifacts/
vector_tool/    docs/*.txt | build_db.py | retrieve.py | chroma_db/
graph_tool/     graph_data.py (graph content) | setup_neo4j.py | query_graph.py
tests/          test_tools_independent.py | test_agent_loop.py (offline) | run_scenarios.py (live)
docs/           architecture.png | make_diagram.py
data/           WA_Fn-UseC_-HR-Employee-Attrition.csv
logs/           agent_log.jsonl | test_transcript.md | tools_independent_test.md
```

## Installation

Requires **Python 3.11**, and Docker (or a free Neo4j Aura instance).

```bash
python -m venv venv
venv\Scripts\activate          # Windows CMD   (Linux/macOS: source venv/bin/activate)
python -m pip install -r requirements.txt
```

### 1. Environment variables
```bash
copy .env.example .env         # Linux/macOS: cp .env.example .env
```
Edit `.env` and set `GOOGLE_API_KEY` (free key from https://aistudio.google.com -> *Get API key*).
Never commit `.env`.

### 2. Build the three tools (each works independently)
```bash
python ml_tool/train_model.py        # trains and saves model.pkl, encoders.pkl, ... in ml_tool/artifacts
python vector_tool/build_db.py       # chunks docs, embeds, stores in vector_tool/chroma_db

docker run -d --name neo4j-hr -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password123 neo4j:latest
python graph_tool/setup_neo4j.py     # creates nodes + relationships (add --reset to rebuild)
```
Neo4j Browser is at http://localhost:7474 (try `MATCH (n)-[r]->(m) RETURN n,r,m LIMIT 50`).
To use Neo4j Aura instead of Docker, put its URI/user/password in `.env`.

Test each tool alone:
```bash
python ml_tool/predict.py
python vector_tool/retrieve.py
python graph_tool/query_graph.py
```

### 3. Run the agent
**Web interface (Streamlit)** - chat window that shows every agent iteration live
(tool, input, output), probability cards for ML predictions, example questions and a system check:
```bash
python -m pip install streamlit
streamlit run ui/app.py
```
**Command line:**
```bash
python agent/main.py
```
Example questions:
- `What is our policy on overtime?`
- `Assess this employee: 29, Sales Representative, income 3000, overtime, job satisfaction 1, 1 year at the company. What should HR do?`
- `What would change if overtime were removed and income rose to 4000?`

## Tests

```bash
python tests/test_tools_independent.py   # 26 checks: each tool tested ALONE (no agent/LLM) -> logs/tools_independent_test.md
python tests/test_agent_loop.py          # 13 offline tests of the LangGraph loop with a fake LLM (early stop, 5-iteration cap, errors)
python tests/run_scenarios.py            # 9 live scenarios with the real LLM -> logs/test_transcript.md (every iteration: action, input, output)
```
`logs/agent_log.jsonl` additionally records every iteration of every real run.

## Graph schema

```
(JobRole)-[:BELONGS_TO]->(Department)
(JobRole)-[:CAREER_PATH_TO]->(JobRole)
(JobRole)-[:ELIGIBLE_FOR]->(Benefit | TrainingProgram)
(RiskFactor)-[:AFFECTS_ROLE]->(JobRole)         (RiskFactor)-[:AFFECTS_DEPARTMENT]->(Department)
(HRPolicy)-[:ADDRESSES]->(RiskFactor)
(Benefit | TrainingProgram)-[:MITIGATES]->(RiskFactor)
(HRPolicy)-[:DEFINES_ACTIONS_FOR]->(RiskLevel)
```
The agent never writes Cypher: `query_hr_graph` offers fixed query types with parameterised templates.

## Known limitations
- Model accuracy is modest (recall on the minority "Attrition" class is low); it is a demonstration of the pipeline, not a production model.
- Features the user does not provide are filled with dataset medians; the agent reports how many.
- The free Gemini tier has rate limits; if you hit them the agent retries, then reports the problem.
