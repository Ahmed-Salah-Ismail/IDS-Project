"""
Prediction function for the attrition model.
Exposed to the agent as a LangGraph tool (see agent/tools.py).

Design notes
------------
* Never raises: every problem is returned as a dict with an "error" key so the
  agent can read it and fix its input (or tell the user).
* Unknown categories / non-numeric values are REJECTED with the list of valid
  values (the old version silently replaced them with 0).
* Missing features are filled with dataset medians (defaults.json) and the
  response says how many were filled, so the agent can be honest about it.
"""

import os
import json
import math
import joblib
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARTIFACTS_DIR = os.path.join(BASE_DIR, "artifacts")

_model = None
_feature_columns = None
_encoders = None
_defaults = None

# Allowed ranges for numeric features (inclusive). Anything else only has to be >= 0.
RANGES = {
    "Age": (16, 100),
    "Education": (1, 5),
    "EnvironmentSatisfaction": (1, 4),
    "JobInvolvement": (1, 4),
    "JobLevel": (1, 5),
    "JobSatisfaction": (1, 4),
    "RelationshipSatisfaction": (1, 4),
    "PerformanceRating": (1, 4),
    "StockOptionLevel": (0, 3),
    "WorkLifeBalance": (1, 4),
    "PercentSalaryHike": (0, 100),
}


def _load_artifacts():
    global _model, _feature_columns, _encoders, _defaults
    if _model is None:
        _model = joblib.load(os.path.join(ARTIFACTS_DIR, "model.pkl"))
        _feature_columns = joblib.load(os.path.join(ARTIFACTS_DIR, "feature_columns.pkl"))
        _encoders = joblib.load(os.path.join(ARTIFACTS_DIR, "encoders.pkl"))
        with open(os.path.join(ARTIFACTS_DIR, "defaults.json")) as f:
            _defaults = json.load(f)


def _norm(name: str) -> str:
    return str(name).lower().replace("_", "").replace(" ", "")


def _encode_categorical(col, value):
    """Return (encoded_int, None) or (None, error_dict)."""
    classes = list(_encoders[col].classes_)
    wanted = str(value).strip().lower()
    for i, c in enumerate(classes):
        if str(c).lower() == wanted:
            return int(_encoders[col].transform([c])[0]), None
    return None, {
        "feature": col,
        "value": value,
        "problem": "invalid category",
        "valid_values": classes,
    }


def _encode_numeric(col, value):
    """Return (float, None) or (None, error_dict)."""
    if isinstance(value, bool):
        return None, {"feature": col, "value": value, "problem": "expected a number"}
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None, {"feature": col, "value": value, "problem": "expected a number"}
    if math.isnan(x) or math.isinf(x):
        return None, {"feature": col, "value": value, "problem": "not a finite number"}
    lo, hi = RANGES.get(col, (0, None))
    if x < lo or (hi is not None and x > hi):
        rng = f"{lo} to {hi}" if hi is not None else f">= {lo}"
        return None, {"feature": col, "value": value, "problem": f"out of range ({rng})"}
    return x, None


def predict_attrition(features: dict) -> dict:
    try:
        _load_artifacts()
    except FileNotFoundError:
        return {
            "error": "model_not_found",
            "detail": "Model artifacts are missing. Run: python ml_tool/train_model.py",
        }
    except Exception as e:  # corrupted pickle, sklearn version mismatch, ...
        return {"error": "model_load_failed", "detail": str(e)}

    if not isinstance(features, dict) or not features:
        return {"error": "invalid_input", "detail": "features must be a non-empty dict."}

    canon = {_norm(c): c for c in _feature_columns}
    row, errors, ignored = {}, [], []

    for key, value in features.items():
        col = canon.get(_norm(key))
        if col is None:
            ignored.append(key)
            continue
        if value is None:
            continue  # treated as "not provided"
        if col in _encoders:
            enc, err = _encode_categorical(col, value)
        else:
            enc, err = _encode_numeric(col, value)
        if err:
            errors.append(err)
        else:
            row[col] = enc

    if errors:
        return {"error": "invalid_input", "details": errors}
    if not row:
        return {
            "error": "no_valid_features",
            "detail": "None of the provided keys are model features.",
            "ignored_features": ignored,
            "valid_features": list(_feature_columns),
        }

    provided_names = list(row.keys())
    for col in _feature_columns:
        if col not in row:
            row[col] = float(_defaults.get(col, 0))

    X = pd.DataFrame([row], columns=_feature_columns)
    try:
        pred = int(_model.predict(X)[0])
        proba = float(_model.predict_proba(X)[0][1])
    except Exception as e:
        return {"error": "prediction_failed", "detail": str(e)}

    # Thresholds match docs/retention_policy.txt (High > 60%, Medium 30-60%, Low < 30%)
    if proba >= 0.6:
        risk = "High"
    elif proba >= 0.3:
        risk = "Medium"
    else:
        risk = "Low"

    importances = _model.feature_importances_
    top_global = [
        n for n, _ in sorted(zip(_feature_columns, importances),
                             key=lambda x: x[1], reverse=True)[:5]
    ]

    out = {
        "prediction": "Yes" if pred == 1 else "No",
        "probability": round(proba, 4),
        "risk_level": risk,
        "provided_feature_names": provided_names,
        "provided_features": len(provided_names),
        "missing_features": len(_feature_columns) - len(provided_names),
        "top_global_factors": top_global,
        "note": (
            "Educational risk assessment only - not a real HR decision. "
            "'prediction' is the class at a 50% cutoff; 'risk_level' uses the policy bands "
            "(<30% Low, 30-60% Medium, >=60% High), so they can differ. "
            "Missing features were filled with dataset medians. "
            "top_global_factors are the model's overall most important features, "
            "NOT the reasons for this specific employee."
        ),
    }
    if ignored:
        out["ignored_features"] = ignored
    return out


if __name__ == "__main__":
    sample = {
        "Age": 29,
        "MonthlyIncome": 3000,
        "OverTime": "Yes",
        "JobSatisfaction": 1,
        "YearsAtCompany": 1,
        "DistanceFromHome": 25,
        "MaritalStatus": "Single",
        "Department": "Sales",
        "JobRole": "Sales Representative",
    }
    print(json.dumps(predict_attrition(sample), indent=2, ensure_ascii=False))
