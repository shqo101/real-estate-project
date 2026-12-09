"""
Build villa SALE price tables from REGA quarterly sales indicators (2024 - 2026).
Source: github.com/civillizard/Saudi-Real-Estate-Data  (rega/quarterlies/sales/*.csv)
Usage:  python tools/build_sales.py <path to the cloned repo>
Output: data/villa_sales_city.csv      city x quarter: deals, total value, total area
        data/villa_sales_district.csv  city x district (all quarters with district detail pooled)
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import re
import sys
from pathlib import Path

import pandas as pd

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "../saudi-real-estate-data")
CITIES = {"الرياض": "الرياض", "جده": "جدة", "جدة": "جدة", "الدمام": "الدمام", "الخبر": "الخبر"}
ORD = {"1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "Q-": 1}


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce")


def norm(s):
    s = re.sub("[أإآ]", "ا", str(s)).replace("ة", "ه").strip()
    return re.sub(r"\s+", " ", s)


def col(d, *starts):
    for c in d.columns:
        if any(c.strip().startswith(s) for s in starts):
            return c
    return None


city_rows, dist_rows = [], []
for f in sorted((REPO / "rega" / "quarterlies" / "sales").glob("*.csv")):
    if not re.search(r"Riyadh|EP|Makkah", f.name):
        continue
    year = int(re.search(r"(20\d\d)", f.name).group(1))
    qm = re.search(r"(1st|2nd|3rd|4th|Q[1-4])", f.name)
    quarter = ORD[qm.group(1)] if qm else 1
    d = pd.read_csv(f)
    d.columns = [c.strip() for c in d.columns]
    c_city, c_type = col(d, "المدينة"), col(d, "نوع العقار", "النوع")
    c_use = col(d, "تصنيف العقار", "الاستخدام")
    c_deals, c_val = col(d, "عدد الصكوك", "عدد الصفقات"), col(d, "قيمة الصفقات", "مجموع سعر العقار", "مجموع قيم الصفقات")
    c_area, c_dist = col(d, "المساحة", "مجموع المساحات"), col(d, "الحي")
    d = d[d[c_type].astype(str).str.contains("فيل")]
    if c_use:
        d = d[d[c_use].astype(str).str.contains("سكني")]
    d["city"] = d[c_city].map(lambda x: CITIES.get(norm(x)))
    d = d[d["city"].notna()].copy()
    d["deals"], d["value"], d["area"] = num(d[c_deals]), num(d[c_val]), num(d[c_area])
    for city, g in d.groupby("city"):
        city_rows.append({"city": city, "year": year, "quarter": quarter, "deals": g["deals"].sum(),
                          "value": g["value"].sum(), "area": g["area"].sum()})
    if c_dist:
        d["district"] = d[c_dist].map(norm)
        for (city, dist), g in d.groupby(["city", "district"]):
            dist_rows.append({"city": city, "district": dist, "year": year, "quarter": quarter,
                              "deals": g["deals"].sum(), "value": g["value"].sum(), "area": g["area"].sum()})

# quality filter: drop rows whose average deal or price per m2 is impossible for a villa
# (the source has a few corrupted quarters, e.g. Jeddah 2025 Q2-Q3 with 20-36 million SAR per villa)
def sane(df):
    avg, ppm = df["value"] / df["deals"], df["value"] / df["area"]
    return df[(avg.between(200_000, 15_000_000)) & (ppm.between(300, 20_000))]


raw_city = pd.DataFrame(city_rows).groupby(["city", "year", "quarter"], as_index=False).sum()
cs = sane(raw_city).copy()
print("city-quarters dropped by the quality filter:", len(raw_city) - len(cs))
cs["avg_value"] = (cs["value"] / cs["deals"]).round(-3)
cs["ppm"] = (cs["value"] / cs["area"]).round(0)
cs.sort_values(["city", "year", "quarter"]).to_csv("data/villa_sales_city.csv", index=False, encoding="utf-8-sig")

raw_d = pd.DataFrame(dist_rows)
clean_d = sane(raw_d)
print("district-quarter rows dropped by the quality filter:", len(raw_d) - len(clean_d), "of", len(raw_d))
ds = clean_d.groupby(["city", "district"], as_index=False)[["deals", "value", "area"]].sum()
ds["avg_value"] = (ds["value"] / ds["deals"]).round(-3)
ds["ppm"] = (ds["value"] / ds["area"]).round(0)
ds.to_csv("data/villa_sales_district.csv", index=False, encoding="utf-8-sig")
print(cs.groupby("city").tail(2).to_string(index=False))
print("districts with villa sales:", len(ds), "| deals:", int(ds["deals"].sum()))
