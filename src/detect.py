"""
Step 4 - Score every listing for suspiciousness / تقييم موثوقية كل إعلان
Usage: python src/detect.py  ->  models/anomalies.csv, models/iso.pkl, models/anomaly_info.json
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import IsolationForest
from sklearn.model_selection import KFold, cross_val_predict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anomaly import combine, rules, shape_frame  # noqa: E402

df = pd.read_csv("data/clean.csv")
info = json.load(open("models/info.json", encoding="utf-8"))
model = joblib.load("models/model.pkl")
X = df[info["features"]]
y = np.log1p(df["price"])

# 1) price signal: out-of-fold predictions so every listing is judged by a model that never saw it
oof = cross_val_predict(clone(model), X, y, cv=KFold(5, shuffle=True, random_state=42))
resid = y - oof
sigma = resid.groupby(df["city"]).std().to_dict()
z = resid / df["city"].map(sigma)

# 2) shape signal
S = shape_frame(df)
iso = IsolationForest(n_estimators=300, contamination="auto", random_state=42).fit(S)
iso_score = -iso.score_samples(S)          # ~0.35 normal ... ~0.75 very isolated

# 3) rules
rule_list = [rules(r) for r in df.to_dict("records")]
rule_pts = np.array([sum(w for _, w in rl) for rl in rule_list])

score = combine(z.values, iso_score, rule_pts)
reasons = []
for zi, isc, rl in zip(z.values, iso_score, rule_list):
    rs = [r for r, _ in rl]
    if abs(zi) > 1.5:
        rs.insert(0, f"السعر {'أعلى' if zi > 0 else 'أقل'} من المتوقع بشكل كبير ({abs(zi):.1f} انحراف معياري)")
    if isc > 0.6:
        rs.append("تركيبة مواصفات نادرة مقارنة بباقي الفلل")
    reasons.append(" · ".join(rs))

out = df[["city", "district", "area", "bedrooms", "bathrooms", "livingrooms", "age", "price", "price_per_m2"]].copy()
out["expected"] = np.expm1(oof).round(-2)
out["z"] = z.round(2)
out["iso"] = iso_score.round(3)
out["score"] = score.round(0)
out["reasons"] = reasons
out.sort_values("score", ascending=False).to_csv("models/anomalies.csv", index=False, encoding="utf-8-sig")
joblib.dump(iso, "models/iso.pkl")
with open("models/anomaly_info.json", "w", encoding="utf-8") as f:
    json.dump({"sigma_by_city": sigma}, f, ensure_ascii=False, indent=1)

print("suspicious (>=60):", int((score >= 60).sum()), "| review (30-60):", int(((score >= 30) & (score < 60)).sum()),
      "| normal:", int((score < 30).sum()))
print(out.sort_values("score", ascending=False).head(5)[["city", "district", "area", "price", "expected", "score",
                                                         "reasons"]].to_string(index=False))
