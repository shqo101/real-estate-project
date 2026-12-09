"""
Build data/rent_index.csv: official average annual VILLA rent per city and year (Ejar contracts, published by REGA).
Source files: github.com/civillizard/Saudi-Real-Estate-Data  (rega/Rental-indicators-*.csv)
Usage: python tools/build_rent_index.py
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

from pathlib import Path

import pandas as pd

SRC = Path("data/rega")
FILES = {"الرياض": "Rental-indicators-for-Cities-in-Riyadh-region.csv",
         "جدة": "Rental-indicators-for-cities-in-Makkah-region.csv",
         "الدمام": "Rental-indicators-for-cities-in-Eastern-Province.csv",
         "الخبر": "Rental-indicators-for-cities-in-Eastern-Province.csv"}
COLS = {"السنة": "year", "الربع": "quarter", "المدينة": "city", "نوع العقار": "type", "مجموع الصفقات": "deals",
        "المتوسط": "avg", "city_ar": "city", "Category": "type", "total_deals": "deals", "average": "avg"}


def norm(s):
    return str(s).strip().replace("ة", "ه").replace("أ", "ا")


rows, qrows = [], []
for city, f in FILES.items():
    d = pd.read_csv(SRC / f)
    d.columns = [COLS.get(c.strip(), c.strip()) for c in d.columns]
    d = d[(d["city"].map(norm) == norm(city)) & d["type"].astype(str).str.contains("فيل")]
    for (year, q), g in d.groupby(["year", "quarter"]):
        qrows.append({"city": city, "year": int(year), "quarter": int(q), "deals": int(g["deals"].sum()),
                      "avg_rent": round((g["avg"] * g["deals"]).sum() / g["deals"].sum())})
    for year, g in d.groupby("year"):
        rows.append({"city": city, "year": int(year), "deals": int(g["deals"].sum()),
                     "avg_rent": round((g["avg"] * g["deals"]).sum() / g["deals"].sum())})

idx = pd.DataFrame(rows).sort_values(["city", "year"])
base = idx[idx["year"] == 2021].set_index("city")["avg_rent"]
idx["index_2021"] = (idx["avg_rent"] / idx["city"].map(base) * 100).round(1)
idx.to_csv("data/rent_index.csv", index=False, encoding="utf-8-sig")
pd.DataFrame(qrows).sort_values(["city", "year", "quarter"]).to_csv("data/rent_index_quarterly.csv", index=False,
                                                                     encoding="utf-8-sig")
print(idx.to_string(index=False))
