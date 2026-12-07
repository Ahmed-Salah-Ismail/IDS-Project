"""
Knowledge-graph content for the HR Attrition assistant.

Everything here is derived from the 7 HR documents in vector_tool/docs and from
the IBM HR dataset (departments / job roles / feature names), so the graph and
the vector database tell a consistent story.

Edit this file to extend the graph, then re-run:  python graph_tool/setup_neo4j.py
"""

# ---------------------------------------------------------------- Departments
DEPARTMENTS = ["Sales", "Research & Development", "Human Resources"]

# ------------------------------------------------------------------ Job roles
# role -> departments it belongs to (dataset: Manager appears in all three)
JOB_ROLES = {
    "Sales Representative": ["Sales"],
    "Sales Executive": ["Sales"],
    "Research Scientist": ["Research & Development"],
    "Laboratory Technician": ["Research & Development"],
    "Research Director": ["Research & Development"],
    "Manufacturing Director": ["Research & Development"],
    "Healthcare Representative": ["Research & Development"],
    "Human Resources": ["Human Resources"],
    "Manager": ["Sales", "Research & Development", "Human Resources"],
}

# (from_role, to_role): typical promotion path (career_development.txt)
CAREER_PATHS = [
    ("Sales Representative", "Sales Executive"),
    ("Sales Executive", "Manager"),
    ("Laboratory Technician", "Research Scientist"),
    ("Research Scientist", "Research Director"),
]

# ---------------------------------------------------------------- Risk levels
# Same thresholds as ml_tool/predict.py. Actions from retention_policy.txt
RISK_LEVELS = {
    "High": {
        "range": "probability >= 60%",
        "actions": [
            "Immediate one-on-one meeting",
            "HR business partner intervention",
            "Retention bonus consideration",
            "Role redesign discussion",
        ],
    },
    "Medium": {
        "range": "probability 30% - 60%",
        "actions": [
            "Bi-weekly check-ins",
            "Career development plan review",
            "Skills development opportunity",
            "Flexible work arrangement",
        ],
    },
    "Low": {
        "range": "probability < 30%",
        "actions": [
            "Standard engagement activities",
            "Annual career discussion",
            "Regular recognition",
        ],
    },
}

# -------------------------------------------------------------- HR policies
# name -> source document in vector_tool/docs (links the graph to the vector DB)
POLICIES = {
    "Employee Retention Policy": "retention_policy.txt",
    "Overtime and Workload Management Policy": "overtime_policy.txt",
    "Career Development Policy": "career_development.txt",
    "Compensation and Benefits Framework": "compensation_benefits.txt",
    "Employee Engagement Programs": "employee_engagement.txt",
    "Work-Life Balance Policy": "work_life_balance.txt",
    "Business Travel Policy": "work_life_balance.txt",
    "Attrition Risk Assessment Guide": "attrition_risk_factors.txt",
}

# Which risk level each policy's actions belong to
RETENTION_POLICY = "Employee Retention Policy"

# ------------------------------------------------------------------- Benefits
# name -> short description (numbers come from compensation_benefits.txt etc.)
BENEFITS = {
    "Health insurance": "Medical, dental and vision coverage",
    "Retirement plan": "Retirement plan with 6 percent match",
    "Wellness stipend": "1200 per year",
    "Professional development budget": "2000 per year",
    "Performance bonus": "10-20 percent for ICs, 20-30 percent for managers",
    "Stock option program": "Stock option levels 0-3",
    "Annual cost-of-living adjustment": "Applied to base salary every year",
    "Overtime compensation": "Paid at 1.5x the regular rate",
    "Flexible work arrangements": "Hybrid and remote options, flexible scheduling",
    "Parental leave": "16 weeks paid",
    "Mental health days": "5 per year",
    "Employee Assistance Program": "EAP counseling",
    "Recognition programs": "Peer-to-peer recognition, spot bonuses, annual awards",
}

# ----------------------------------------------------------- Training programs
TRAININGS = {
    "Internal mobility": "Available after 18 months in role",
    "Tuition reimbursement": "Up to 5250 per year",
    "Professional certification sponsorship": "Sponsored certifications",
    "Leadership development program": "For people moving toward management",
    "Mentorship program": "Pairs employees with mentors",
}

# Who is eligible for which resource (role -> resources). None = every role.
ELIGIBILITY = {
    "Internal mobility": None,
    "Tuition reimbursement": None,
    "Mentorship program": None,
    "Professional certification sponsorship": [
        "Research Scientist", "Laboratory Technician", "Healthcare Representative",
        "Manufacturing Director", "Human Resources",
    ],
    "Leadership development program": [
        "Manager", "Sales Executive", "Research Scientist", "Research Director",
        "Manufacturing Director",
    ],
}
# Benefits are company-wide: every role is eligible.

# ---------------------------------------------------------------- Risk factors
# name -> (dataset feature, description from the docs)
RISK_FACTORS = {
    "Frequent overtime": ("OverTime", "Overtime is a major contributor to burnout; above 15 hours/week is critical"),
    "Low monthly income": ("MonthlyIncome", "Income below market rate increases attrition"),
    "Low salary hike": ("PercentSalaryHike", "Hike below 12 percent may feel undervalued"),
    "No stock options": ("StockOptionLevel", "StockOptionLevel of 0 correlates with higher attrition"),
    "Low job satisfaction": ("JobSatisfaction", "JobSatisfaction of 1-2 is a strong predictor"),
    "Low environment satisfaction": ("EnvironmentSatisfaction", "Level 1 indicates environment concerns"),
    "Low job involvement": ("JobInvolvement", "Level 1 indicates disengagement"),
    "Poor work-life balance": ("WorkLifeBalance", "A rating of 1 is a strong predictor"),
    "Long commute": ("DistanceFromHome", "Above 20 miles shows lower balance"),
    "Frequent business travel": ("BusinessTravel", "Travel_Frequently correlates with lower satisfaction"),
    "Career stagnation": ("YearsSinceLastPromotion", "Above 3 years since promotion, or above 4 years in the same role"),
    "Short tenure": ("YearsAtCompany", "Years 1-3 are high risk; the first year is critical"),
    "Job hopping": ("NumCompaniesWorked", "Many previous employers indicates higher risk"),
    "Single marital status": ("MaritalStatus", "Single employees show higher attrition"),
    "Young age": ("Age", "Employees under 30 show higher rates"),
}

# risk factor -> roles / departments where the docs say it hits hardest
FACTOR_AFFECTS_ROLES = {
    "Frequent overtime": ["Sales Representative", "Laboratory Technician"],
    "Frequent business travel": ["Sales Representative", "Sales Executive"],
    "Career stagnation": ["Laboratory Technician", "Research Scientist"],
}
FACTOR_AFFECTS_DEPARTMENTS = {
    "Frequent overtime": ["Sales", "Research & Development"],
    "Frequent business travel": ["Sales"],
    "Career stagnation": ["Research & Development"],
}

# policy -> risk factors it addresses
POLICY_ADDRESSES = {
    "Overtime and Workload Management Policy": ["Frequent overtime"],
    "Compensation and Benefits Framework": [
        "Low monthly income", "Low salary hike", "No stock options"],
    "Career Development Policy": ["Career stagnation", "Short tenure"],
    "Employee Engagement Programs": [
        "Low job satisfaction", "Low environment satisfaction", "Low job involvement"],
    "Work-Life Balance Policy": [
        "Poor work-life balance", "Long commute", "Frequent business travel"],
    "Business Travel Policy": ["Frequent business travel"],
    "Employee Retention Policy": ["Low job satisfaction", "Short tenure", "Career stagnation"],
    "Attrition Risk Assessment Guide": [
        "Job hopping", "Single marital status", "Young age"],
}

# benefit / training -> risk factors it helps mitigate
MITIGATES = {
    # benefits
    "Overtime compensation": ["Frequent overtime"],
    "Employee Assistance Program": ["Frequent overtime", "Poor work-life balance"],
    "Flexible work arrangements": [
        "Frequent overtime", "Poor work-life balance", "Long commute"],
    "Mental health days": ["Poor work-life balance"],
    "Wellness stipend": ["Poor work-life balance"],
    "Parental leave": ["Poor work-life balance"],
    "Performance bonus": ["Low monthly income", "Low salary hike"],
    "Annual cost-of-living adjustment": ["Low monthly income", "Low salary hike"],
    "Stock option program": ["No stock options", "Low monthly income"],
    "Recognition programs": [
        "Low job satisfaction", "Low job involvement", "Low environment satisfaction"],
    "Professional development budget": ["Career stagnation"],
    # trainings
    "Internal mobility": ["Career stagnation", "Low job satisfaction"],
    "Tuition reimbursement": ["Career stagnation"],
    "Professional certification sponsorship": ["Career stagnation"],
    "Leadership development program": ["Career stagnation"],
    "Mentorship program": ["Short tenure", "Career stagnation", "Low job satisfaction"],
}
