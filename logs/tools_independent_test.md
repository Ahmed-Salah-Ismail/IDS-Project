# Independent tool tests

Generated 2026-12-08 00:02  -  **26/26 passed**

### [PASS] ML - valid input -> structured prediction

```json
{"prediction": "Yes", "probability": 0.5237, "risk_level": "Medium", "provided_feature_names": ["Age", "MonthlyIncome", "OverTime", "JobSatisfaction", "YearsAtCompany", "JobRole", "MaritalStatus"], "provided_features": 7, "missing_features": 23, "top_global_factors": ["MonthlyIncome", "Age", "TotalWorkingYears", "OverTime", "DailyRate"], "note": "Educational risk assessment only - not a real HR decision. 'prediction' is the class at a 50% cutoff; 'risk_level' uses the policy bands (<30% Low, 30-60% Medium, >=60% High), so they can differ. Missing features were filled with dataset medians. top_... [109 more chars]
```

### [PASS] ML - minimal input (2 features) -> defaults fill the rest

```json
{"prediction": "No", "probability": 0.0639, "risk_level": "Low", "provided_feature_names": ["Age", "OverTime"], "provided_features": 2, "missing_features": 28, "top_global_factors": ["MonthlyIncome", "Age", "TotalWorkingYears", "OverTime", "DailyRate"], "note": "Educational risk assessment only - not a real HR decision. 'prediction' is the class at a 50% cutoff; 'risk_level' uses the policy bands (<30% Low, 30-60% Medium, >=60% High), so they can differ. Missing features were filled with dataset medians. top_global_factors are the model's overall most important features, NOT the reasons for th... [23 more chars]
```

### [PASS] ML - case-insensitive / snake_case feature names

```json
{"prediction": "No", "probability": 0.0664, "risk_level": "Low", "provided_feature_names": ["Age", "OverTime", "JobRole"], "provided_features": 3, "missing_features": 27, "top_global_factors": ["MonthlyIncome", "Age", "TotalWorkingYears", "OverTime", "DailyRate"], "note": "Educational risk assessment only - not a real HR decision. 'prediction' is the class at a 50% cutoff; 'risk_level' uses the policy bands (<30% Low, 30-60% Medium, >=60% High), so they can differ. Missing features were filled with dataset medians. top_global_factors are the model's overall most important features, NOT the rea... [34 more chars]
```

### [PASS] ML - what-if: removing overtime changes the probability

```json
[{"prediction": "Yes", "probability": 0.5237, "risk_level": "Medium", "provided_feature_names": ["Age", "MonthlyIncome", "OverTime", "JobSatisfaction", "YearsAtCompany", "JobRole", "MaritalStatus"], "provided_features": 7, "missing_features": 23, "top_global_factors": ["MonthlyIncome", "Age", "TotalWorkingYears", "OverTime", "DailyRate"], "note": "Educational risk assessment only - not a real HR decision. 'prediction' is the class at a 50% cutoff; 'risk_level' uses the policy bands (<30% Low, 30-60% Medium, >=60% High), so they can differ. Missing features were filled with dataset medians. top... [819 more chars]
```

### [PASS] ML - invalid category -> structured error with valid values

```json
{"error": "invalid_input", "details": [{"feature": "OverTime", "value": "maybe", "problem": "invalid category", "valid_values": ["No", "Yes"]}]}
```

### [PASS] ML - out-of-range numbers -> error lists every problem

```json
{"error": "invalid_input", "details": [{"feature": "Age", "value": -5, "problem": "out of range (16 to 100)"}, {"feature": "JobSatisfaction", "value": 9, "problem": "out of range (1 to 4)"}]}
```

### [PASS] ML - non-numeric value -> error

```json
{"error": "invalid_input", "details": [{"feature": "Age", "value": "abc", "problem": "expected a number"}]}
```

### [PASS] ML - unknown feature names only -> error

```json
{"error": "no_valid_features", "detail": "None of the provided keys are model features.", "ignored_features": ["Foo"], "valid_features": ["Age", "BusinessTravel", "DailyRate", "Department", "DistanceFromHome", "Education", "EducationField", "EnvironmentSatisfaction", "Gender", "HourlyRate", "JobInvolvement", "JobLevel", "JobRole", "JobSatisfaction", "MaritalStatus", "MonthlyIncome", "MonthlyRate", "NumCompaniesWorked", "OverTime", "PercentSalaryHike", "PerformanceRating", "RelationshipSatisfaction", "StockOptionLevel", "TotalWorkingYears", "TrainingTimesLastYear", "WorkLifeBalance", "YearsAtCo... [81 more chars]
```

### [PASS] ML - empty input -> error

```json
{"error": "invalid_input", "detail": "features must be a non-empty dict."}
```

### [PASS] Vector - 'overtime policy' finds overtime_policy.txt

```json
{"query": "overtime policy", "results": [{"content": "Overtime and Workload Management Policy\n\nExcessive overtime is a major contributor to burnout and attrition.\n\nOvertime Guidelines:\n- Overtime should not exceed 10 hours per week\n- Employees working overtime for 3 months need workload review\n- Overtime compensation at 1.5x regular rate\n- Mandatory rest period of 11 hours between shifts\n- Weekend work requires manager approval\n\nHigh-Risk Patterns:\n- Consistent overtime above 15 hours per week is critical risk\n- Sales and R&D departments show highe", "source": "overtime_policy.txt... [1197 more chars]
```

### [PASS] Vector - semantic match without keywords ('reduce employee burnout')

```json
{"query": "how can we reduce employee burnout", "results": [{"content": "Overtime and Workload Management Policy\n\nExcessive overtime is a major contributor to burnout and attrition.\n\nOvertime Guidelines:\n- Overtime should not exceed 10 hours per week\n- Employees working overtime for 3 months need workload review\n- Overtime compensation at 1.5x regular rate\n- Mandatory rest period of 11 hours between shifts\n- Weekend work requires manager approval\n\nHigh-Risk Patterns:\n- Consistent overtime above 15 hours per week is critical risk\n- Sales and R&D departments show highe", "source": "... [1322 more chars]
```

### [PASS] Vector - career growth question

```json
{"query": "promotion and career growth", "results": [{"content": "Career Development and Growth Opportunities\n\nCareer stagnation is a top reason employees leave.\n\nDevelopment Programs:\n- Internal mobility after 18 months\n- Tuition reimbursement up to 5250 per year\n- Professional certification sponsorship\n- Leadership development program\n- Mentorship program\n\nPromotion Guidelines:\n- Performance reviews twice yearly\n- Promotion cycles in January and July\n- Clear competency frameworks\n- Employees in role over 3 years need career discussion\n\nCareer Paths:\nR&D: Res", "source": "ca... [1057 more chars]
```

### [PASS] Vector - results carry content + source + distance

```json
{"query": "salary and benefits", "results": [{"content": "Compensation and Benefits Framework\n\nCompetitive compensation is foundational to retention.\n\nCompensation Structure:\n- Base salary reviewed annually\n- Performance bonus 10-20 percent for ICs, 20-30 for managers\n- Stock option program levels 0-3\n- Annual cost-of-living adjustments\n\nBenefits Package:\n- Health insurance (medical, dental, vision)\n- Retirement plan with 6 percent match\n- Life and disability insurance\n- Wellness stipend 1200 per year\n- Professional development budget 2000 per year\n\nCo", "source": "compensatio... [667 more chars]
```

### [PASS] Vector - k limits the number of passages

```json
{"query": "retention actions", "results": [{"content": "Employee Retention Policy and Guidelines\n\nOur organization is committed to retaining top talent.\n\nRetention Principles:\n- Proactive identification of flight-risk employees\n- Regular stay interviews quarterly\n- Competitive compensation reviews annually\n- Career pathing discussions\n- Recognition programs\n\nEarly Warning Signs:\n- Decreased engagement\n- Increased absenteeism\n- Reduced participation\n- Frequent complaints\n- Expressed dissatisfaction\n\nRetention Actions by Risk Level:\nHigh Risk (>60%):\n-", "source": "retention_... [113 more chars]
```

### [PASS] Vector - irrelevant question -> zero results (threshold works)

```json
{"query": "what is the weather today", "results": [], "count": 0, "rejected_by_threshold": 3, "max_distance": 0.7, "note": "No sufficiently relevant documents found (all distances > 0.7). Try rephrasing the question with HR-related terms."}
```

### [PASS] Vector - empty query -> error, no crash

```json
{"query": "   ", "results": [], "count": 0, "error": "Empty query."}
```

### [PASS] Graph - list_entities Department -> 3 departments

```json
{"query_type": "list_entities", "name": "Department", "count": 3, "entity_type": "Department", "results": ["Human Resources", "Research & Development", "Sales"]}
```

### [PASS] Graph - roles_in_department Sales

```json
{"query_type": "roles_in_department", "name": "Sales", "found": true, "result": {"department": "Sales", "roles": ["Sales Representative", "Sales Executive", "Manager"]}}
```

### [PASS] Graph - role_profile Laboratory Technician (career path)

```json
{"query_type": "role_profile", "name": "Laboratory Technician", "found": true, "result": {"role": "Laboratory Technician", "departments": ["Research & Development"], "promotes_to": ["Research Scientist"], "promoted_from": [], "eligible_benefits": ["Health insurance", "Retirement plan", "Wellness stipend", "Professional development budget", "Performance bonus", "Stock option program", "Annual cost-of-living adjustment", "Overtime compensation", "Flexible work arrangements", "Parental leave", "Mental health days", "Employee Assistance Program", "Recognition programs"], "eligible_training": ["Int... [185 more chars]
```

### [PASS] Graph - risk_factor_mitigations by dataset feature name 'OverTime'

```json
{"query_type": "risk_factor_mitigations", "name": "OverTime", "found": true, "result": {"name": "Frequent overtime", "feature": "OverTime", "description": "Overtime is a major contributor to burnout; above 15 hours/week is critical", "benefits": [{"name": "Overtime compensation", "description": "Paid at 1.5x the regular rate"}, {"name": "Flexible work arrangements", "description": "Hybrid and remote options, flexible scheduling"}, {"name": "Employee Assistance Program", "description": "EAP counseling"}], "training_programs": [], "policies": [{"name": "Overtime and Workload Management Policy", ... [39 more chars]
```

### [PASS] Graph - risk_level_actions High

```json
{"query_type": "risk_level_actions", "name": "High", "found": true, "result": {"risk_level": "High", "range": "probability >= 60%", "actions": ["Immediate one-on-one meeting", "HR business partner intervention", "Retention bonus consideration", "Role redesign discussion"], "defined_by": ["Employee Retention Policy"]}}
```

### [PASS] Graph - department_risk_factors R&D

```json
{"query_type": "department_risk_factors", "name": "Research & Development", "found": true, "result": {"department": "Research & Development", "risk_factors": [{"description": "Overtime is a major contributor to burnout; above 15 hours/week is critical", "feature": "OverTime", "risk_factor": "Frequent overtime"}, {"description": "Above 3 years since promotion, or above 4 years in the same role", "feature": "YearsSinceLastPromotion", "risk_factor": "Career stagnation"}]}}
```

### [PASS] Graph - names are case-insensitive

```json
{"query_type": "roles_in_department", "name": "sALES", "found": true, "result": {"department": "Sales", "roles": ["Sales Representative", "Sales Executive", "Manager"]}}
```

### [PASS] Graph - unknown entity -> found=false + list of valid names

```json
{"query_type": "role_profile", "name": "Astronaut", "found": false, "note": "No JobRole named 'Astronaut'. Valid names are listed in 'available'.", "available": ["Healthcare Representative", "Human Resources", "Laboratory Technician", "Manager", "Manufacturing Director", "Research Director", "Research Scientist", "Sales Executive", "Sales Representative"]}
```

### [PASS] Graph - invalid query_type -> error

```json
{"error": "invalid_query_type", "detail": "query_type must be one of ['list_entities', 'roles_in_department', 'department_risk_factors', 'role_profile', 'risk_factor_mitigations', 'risk_level_actions']"}
```

### [PASS] Graph - missing name -> error

```json
{"error": "missing_name", "detail": "Provide 'name' (use query_type='list_entities' to see valid names)."}
```
