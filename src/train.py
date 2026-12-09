"""
Step 2 - Train, tune & compare models / تدريب وضبط ومقارنة النماذج
Usage: python src/train.py

Improvements in v3:
  * location features (district centre latitude / longitude)
  * text features extracted from the ad description (new, master, corner, renovated, luxury, annex)
  * monotonic constraints: amenities and area can only raise the predicted rent
  * price range per city from out-of-fold residuals
  * ablation study: how much each improvement adds

Outputs (models/): model.pkl, metrics.csv, ablation.csv, test_predictions.csv, feature_importance.csv,
                   info.json, model_version.txt
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import json
import os
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score
from sklearn.model_selection import KFold, RandomizedSearchCV, cross_val_predict, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")
RANDOM = 42
VERSION = "4"

df = pd.read_csv("data/clean.csv")
y = np.log1p(df["price"])                       # log rent: handles the right-skewed distribution
X_all = df.drop(columns=["price", "price_per_m2"], errors="ignore")

GEO = ["lat", "lon"]
TEXT = ["new_build", "master", "corner", "renovated", "luxury", "annex"]
# features that may only push the rent UP (monotonic constraint = +1)
INCREASING = {"area", "pool", "elevator", "ac", "driver_room", "maid_room", "basement", "furnished", "roof",
              "frontyard", "garage", "kitchen", "luxury", "renovated", "master", "annex"}

X_tr_all, X_te_all, y_tr, y_te = train_test_split(X_all, y, test_size=0.2, random_state=RANDOM)
cv = KFold(5, shuffle=True, random_state=RANDOM)


def build(features, model_name, params=None, monotonic=True):
    """pipeline for a given feature set; categories fixed on the full data so CV folds share columns"""
    X = X_all[features]
    cat = X.select_dtypes(include=["object", "string"]).columns.tolist()
    num = [c for c in features if c not in cat]
    pre = ColumnTransformer([
        ("num", StandardScaler(), num),
        ("cat", OneHotEncoder(handle_unknown="ignore", categories=[sorted(X_all[c].unique()) for c in cat]), cat),
    ])
    names = pre.fit(X).get_feature_names_out()
    cst = [1 if (monotonic and n.split("__", 1)[1] in INCREASING) else 0 for n in names]
    params = params or {}
    if model_name == "XGBoost":
        model = XGBRegressor(random_state=RANDOM, n_jobs=-1, monotone_constraints=tuple(cst), **params)
    elif model_name == "Random Forest":
        model = RandomForestRegressor(random_state=RANDOM, n_jobs=-1, monotonic_cst=cst, **params)
    else:
        model = Ridge(**params)
    return Pipeline([("pre", pre), ("model", model)])


def evaluate(pipe, features):
    pipe.fit(X_tr_all[features], y_tr)
    pred = np.expm1(pipe.predict(X_te_all[features]))
    true = np.expm1(y_te)
    cv_mae = -cross_val_score(pipe, X_tr_all[features], y_tr, cv=cv, scoring="neg_mean_absolute_error")
    return pred, {"MAE (SAR)": round(mean_absolute_error(true, pred)),
                  "MAPE %": round(mean_absolute_percentage_error(true, pred) * 100, 1),
                  "R2": round(r2_score(true, pred), 3),
                  "CV log-MAE": round(cv_mae.mean(), 4), "CV std": round(cv_mae.std(), 4)}


FULL = X_all.columns.tolist()
BASE = [c for c in FULL if c not in GEO + TEXT]

# ---------------------------------------------------------------- 1) compare model types on the full feature set
grids = {
    "Ridge Regression": {"model__alpha": [0.1, 0.3, 1, 3, 10, 30]},
    "Random Forest": {"model__n_estimators": [200, 400], "model__max_depth": [None, 10, 20],
                      "model__min_samples_leaf": [1, 2, 4], "model__max_features": [0.3, 0.5, 1.0]},
    "XGBoost": {"model__n_estimators": [300, 600, 900], "model__learning_rate": [0.02, 0.05, 0.1],
                "model__max_depth": [3, 4, 6], "model__subsample": [0.7, 0.9],
                "model__colsample_bytree": [0.5, 0.8], "model__min_child_weight": [1, 3, 5]},
}
rows, fitted, best_params = [], {}, {}
for name, grid in grids.items():
    print(f"Tuning {name} ...")
    search = RandomizedSearchCV(build(FULL, name), grid, n_iter=min(15, int(np.prod([len(v) for v in grid.values()]))),
                                cv=cv, scoring="neg_mean_absolute_error", random_state=RANDOM, n_jobs=-1)
    search.fit(X_tr_all, y_tr)
    params = {k.replace("model__", ""): v for k, v in search.best_params_.items()}
    best_params[name] = params
    pipe = build(FULL, name, params)
    pred, m = evaluate(pipe, FULL)
    rows.append({"model": name, **m, "best_params": json.dumps(params)})
    fitted[name] = (pipe, pred)
    print(rows[-1])

metrics = pd.DataFrame(rows).sort_values("MAE (SAR)")
best_name = metrics.iloc[0]["model"]
best_model, best_pred = fitted[best_name]

# ---------------------------------------------------------------- 2) ablation study (XGBoost, same parameters)
print("Ablation study ...")
xp = best_params["XGBoost"]
steps = [
    ("النموذج الأساسي", "Baseline", BASE, False),
    ("+ الموقع الجغرافي", "+ Location (lat/lon)", BASE + GEO, False),
    ("+ نص الإعلان", "+ Ad text features", BASE + GEO + TEXT, False),
    ("+ قيود المزايا", "+ Monotonic constraints", FULL, True),
]
abl = []
for ar, en, feats, mono in steps:
    _, m = evaluate(build(feats, "XGBoost", xp, monotonic=mono), feats)
    abl.append({"step": ar, "step_en": en, "n_features": len(feats), **m})
    print(abl[-1])

os.makedirs("models", exist_ok=True)
metrics.to_csv("models/metrics.csv", index=False)
pd.DataFrame(abl).to_csv("models/ablation.csv", index=False, encoding="utf-8-sig")
joblib.dump(best_model, "models/model.pkl")

# ---------------------------------------------------------------- 3) test predictions, importance, price ranges
true = np.expm1(y_te)
out = X_te_all.copy()
out["actual"] = true.round(0)
out["predicted"] = best_pred.round(0)
out.to_csv("models/test_predictions.csv", index=False, encoding="utf-8-sig")

pi = permutation_importance(best_model, X_te_all, y_te, n_repeats=10, random_state=RANDOM,
                            scoring="neg_mean_absolute_error")
pd.DataFrame({"feature": FULL, "importance": pi.importances_mean, "std": pi.importances_std}) \
  .sort_values("importance", ascending=False).to_csv("models/feature_importance.csv", index=False)

# price range: split-conformal prediction per city (target coverage 80%)
# nonconformity score = |log residual| from out-of-fold predictions; the finite-sample quantile
# ceil((n+1)(1-alpha))/n guarantees >= 80% coverage for new villas from the same distribution
ALPHA = 0.20
oof = cross_val_predict(build(FULL, best_name, best_params[best_name]), X_tr_all, y_tr, cv=cv)
resid = pd.DataFrame({"city": X_tr_all["city"].values, "r": y_tr.values - oof})


def conformal_q(scores):
    n = len(scores)
    level = min(1.0, np.ceil((n + 1) * (1 - ALPHA)) / n)
    return float(np.quantile(np.abs(scores), level, method="higher"))


band = {c: [-conformal_q(g), conformal_q(g)] for c, g in resid.groupby("city")["r"]}
q_all = conformal_q(resid["r"])

# check the guarantee on the untouched test set
test_log_pred = np.log1p(best_pred)
q_test = np.array([band.get(c, [0, q_all])[1] for c in X_te_all["city"]])
inside = np.abs(y_te.values - test_log_pred) <= q_test
coverage = {c: round(float(inside[X_te_all["city"].values == c].mean()), 3) for c in band}
coverage["الكل"] = round(float(inside.mean()), 3)
print("conformal coverage on test set (target 0.80):", coverage)

cat_cols = X_all.select_dtypes(include=["object", "string"]).columns.tolist()
num_cols = [c for c in FULL if c not in cat_cols]
binary = [c for c in num_cols if set(X_all[c].unique()) <= {0, 1}]
info = {
    "version": VERSION,
    "best_model": best_name,
    "features": FULL,
    "categorical": cat_cols,
    "numeric": [c for c in num_cols if c not in binary],
    "binary": binary,
    "text_flags": TEXT,
    "geo": GEO,
    "monotonic_increasing": sorted(INCREASING),
    "resid_q10": -q_all,
    "resid_q90": q_all,
    "band_by_city": band,
    "interval_method": "split-conformal (CV residuals), alpha=0.20",
    "coverage_test": coverage,
    "n_train": int(len(X_tr_all)),
    "n_test": int(len(X_te_all)),
}
# write to a string first, then save as UTF-8 (Windows defaults to cp1252, which cannot store Arabic)
text = json.dumps(info, ensure_ascii=False, indent=1)
with open("models/info.json", "w", encoding="utf-8") as f:
    f.write(text)
with open("models/model_version.txt", "w", encoding="utf-8") as f:
    f.write(VERSION)
print("Best model / أفضل نموذج:", best_name)
