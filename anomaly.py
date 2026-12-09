"""
Suspicious-listing detection / كشف الإعلانات المشبوهة
Score 0-100 from three independent signals:
  1. price signal   : how far the asked rent is from the model's expectation (z-score of the log residual,
                      scaled by that city's typical error)
  2. shape signal   : Isolation Forest on the specs (unusual combinations of area, rooms, age, price per m2)
  3. rule signal    : explicit sanity rules (e.g. more bathrooms than rooms can hold, tiny villa with many rooms)
Used both offline (src/anomaly.py -> models/anomalies.csv) and live (paste-ad and deal-checker pages).
"""
import numpy as np
import pandas as pd

SHAPE_COLS = ["area", "bedrooms", "bathrooms", "livingrooms", "age", "log_ppm"]


def shape_frame(df):
    out = df[["area", "bedrooms", "bathrooms", "livingrooms", "age"]].astype(float).copy()
    out["log_ppm"] = np.log(df["price"] / df["area"])
    return out[SHAPE_COLS]


def rules(r):
    """list of (reason, weight) for one listing (dict-like)"""
    out = []
    rooms = r["bedrooms"] + r["livingrooms"]
    if r["bathrooms"] > rooms + 2:
        out.append(("دورات المياه أكثر بكثير من الغرف", 25))
    if r["area"] < 200 and rooms >= 9:
        out.append(("غرف كثيرة جداً لمساحة صغيرة", 25))
    if r["area"] > 1500 and r["bedrooms"] <= 3:
        out.append(("مساحة كبيرة جداً مع غرف قليلة (قد تكون أرض أو استراحة)", 20))
    ppm = r["price"] / r["area"]
    if ppm < 40:
        out.append((f"سعر المتر منخفض جداً ({ppm:,.0f} ريال)", 25))
    if ppm > 900:
        out.append((f"سعر المتر مرتفع جداً ({ppm:,.0f} ريال)", 25))
    if r.get("age", 0) == 0 and r.get("furnished", 0) == 1 and ppm < 80:
        out.append(("جديدة ومؤثثة بسعر منخفض جداً", 15))
    return out


def combine(z, iso, rule_pts):
    """z: price z-score, iso: isolation score in [0,1] (higher = stranger), rule_pts: summed rule weights"""
    price_pts = np.clip((np.abs(z) - 1.0) / 2.0, 0, 1) * 50          # 0 at |z|<=1, 50 at |z|>=3
    shape_pts = np.clip((iso - 0.5) / 0.25, 0, 1) * 30                # 0 at normal, 30 when very isolated
    return np.clip(price_pts + shape_pts + rule_pts, 0, 100)


def level(score):
    if score >= 60:
        return "مشبوه", "bad"
    if score >= 30:
        return "يحتاج مراجعة", "fair"
    return "طبيعي", "good"
