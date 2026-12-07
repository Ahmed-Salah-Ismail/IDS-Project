"""
Agent tools: thin LangChain wrappers around the three independent tools.

  1. predict_attrition_risk  -> ml_tool.predict.predict_attrition      (ML classification)
  2. search_hr_documents     -> vector_tool.retrieve.retrieve_hr_docs  (ChromaDB RAG)
  3. query_hr_graph          -> graph_tool.query_graph.query_hr_graph  (Neo4j)

The backends are imported lazily inside the _ml/_vector/_graph helpers so that
(a) importing this module is cheap and (b) tests can monkeypatch the helpers.
"""

from typing import Literal, Optional

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field


# ------------------------------------------------------------------ backends
def _ml(features: dict) -> dict:
    from ml_tool.predict import predict_attrition
    return predict_attrition(features)


def _vector(query: str, k: int) -> dict:
    from vector_tool.retrieve import retrieve_hr_docs
    return retrieve_hr_docs(query, k=k)


def _graph(query_type: str, name: Optional[str]) -> dict:
    from graph_tool.query_graph import query_hr_graph
    return query_hr_graph(query_type, name)


# ------------------------------------------------------------- 1. ML tool
class AttritionInput(BaseModel):
    """Employee features. Provide only what the user actually told you; omit the rest."""

    Age: Optional[int] = Field(None, description="Age in years")
    MonthlyIncome: Optional[float] = Field(None, description="Monthly income (USD)")
    OverTime: Optional[Literal["Yes", "No"]] = Field(None, description="Works overtime?")
    JobSatisfaction: Optional[int] = Field(None, description="1 (low) to 4 (very high)")
    EnvironmentSatisfaction: Optional[int] = Field(None, description="1 to 4")
    RelationshipSatisfaction: Optional[int] = Field(None, description="1 to 4")
    JobInvolvement: Optional[int] = Field(None, description="1 to 4")
    WorkLifeBalance: Optional[int] = Field(None, description="1 (bad) to 4 (best)")
    YearsAtCompany: Optional[int] = Field(None, description="Years at the company")
    YearsInCurrentRole: Optional[int] = Field(None, description="Years in current role")
    YearsSinceLastPromotion: Optional[int] = Field(None, description="Years since last promotion")
    YearsWithCurrManager: Optional[int] = Field(None, description="Years with current manager")
    TotalWorkingYears: Optional[int] = Field(None, description="Total career years")
    NumCompaniesWorked: Optional[int] = Field(None, description="Number of previous employers")
    DistanceFromHome: Optional[int] = Field(None, description="Commute distance in miles")
    PercentSalaryHike: Optional[int] = Field(None, description="Last salary hike in percent")
    StockOptionLevel: Optional[int] = Field(None, description="0 to 3")
    TrainingTimesLastYear: Optional[int] = Field(None, description="Trainings attended last year")
    JobLevel: Optional[int] = Field(None, description="1 to 5")
    Education: Optional[int] = Field(None, description="1 to 5")
    BusinessTravel: Optional[Literal["Non-Travel", "Travel_Rarely", "Travel_Frequently"]] = None
    MaritalStatus: Optional[Literal["Single", "Married", "Divorced"]] = None
    Department: Optional[Literal["Sales", "Research & Development", "Human Resources"]] = None
    JobRole: Optional[Literal[
        "Sales Representative", "Sales Executive", "Research Scientist",
        "Laboratory Technician", "Research Director", "Manufacturing Director",
        "Healthcare Representative", "Human Resources", "Manager"]] = None


def predict_attrition_risk(**kwargs) -> dict:
    features = {k: v for k, v in kwargs.items() if v is not None}
    return _ml(features)


# ------------------------------------------------------------ 2. Vector tool
class SearchInput(BaseModel):
    query: str = Field(description="Natural-language question about HR policies, e.g. "
                                   "'overtime policy' or 'retention actions for high risk'")
    k: int = Field(3, description="How many passages to retrieve (1-5)", ge=1, le=5)


def search_hr_documents(query: str, k: int = 3) -> dict:
    return _vector(query, k)


# ------------------------------------------------------------- 3. Graph tool
class GraphInput(BaseModel):
    query_type: Literal[
        "list_entities", "roles_in_department", "department_risk_factors",
        "role_profile", "risk_factor_mitigations", "risk_level_actions"]
    name: str = Field(description=(
        "list_entities: Department|JobRole|RiskFactor|Benefit|TrainingProgram|HRPolicy|RiskLevel. "
        "roles_in_department / department_risk_factors: a department name. "
        "role_profile: a job role. "
        "risk_factor_mitigations: a risk factor name OR a dataset feature such as 'OverTime'. "
        "risk_level_actions: High, Medium or Low."))


def query_hr_graph(query_type: str, name: str) -> dict:
    return _graph(query_type, name)


# ----------------------------------------------------------------- registry
TOOLS = [
    StructuredTool.from_function(
        func=predict_attrition_risk,
        name="predict_attrition_risk",
        description=(
            "ML classifier. Estimates the probability that an employee leaves the company "
            "and a risk level (Low/Medium/High). Pass ONLY the employee facts the user gave. "
            "Missing features are filled with dataset medians. Can be called again with "
            "modified values for what-if comparisons. Educational use only."),
        args_schema=AttritionInput,
    ),
    StructuredTool.from_function(
        func=search_hr_documents,
        name="search_hr_documents",
        description=(
            "Semantic search over the company's HR documents (retention policy, overtime, "
            "compensation & benefits, career development, engagement, work-life balance, "
            "risk factors). Returns passages with their source file names. If nothing "
            "relevant exists it returns zero results."),
        args_schema=SearchInput,
    ),
    StructuredTool.from_function(
        func=query_hr_graph,
        name="query_hr_graph",
        description=(
            "Knowledge graph of HR entities and relationships: departments, job roles, risk "
            "factors, benefits, training programs, HR policies and risk levels. Use it to see "
            "which benefits/training/policies mitigate a risk factor, what a role is eligible "
            "for, which roles belong to a department, and which actions a risk level requires."),
        args_schema=GraphInput,
    ),
]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}
