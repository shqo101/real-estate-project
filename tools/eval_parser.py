"""
Evaluate the rule-based ad parser against the structured columns of the dataset.
Usage: python tools/eval_parser.py   ->  models/parser_eval.csv
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ad_parser import normalize, parse_rules  # noqa: E402

raw = pd.read_csv("data/raw.csv").drop_duplicates()
raw = raw[raw["details"].notna()].copy()
raw["city"] = raw["city"].str.strip()
raw["district"] = raw["district"].str.strip().str.replace(r"[أإآ]", "ا", regex=True)
dists = raw.groupby("city")["district"].apply(lambda s: sorted(s.unique())).to_dict()

parsed = [parse_rules(t, dists) for t in raw["details"]]
rows = []
NAMES = {"district": "الحي", "area": "المساحة", "bedrooms": "غرف النوم", "bathrooms": "دورات المياه",
         "livingrooms": "الصالات", "age": "العمر", "front": "الواجهة", "price": "الإيجار",
         "pool": "مسبح", "elevator": "مصعد", "ac": "مكيفات", "driver_room": "غرفة سائق", "maid_room": "غرفة خادمة",
         "basement": "قبو", "furnished": "مؤثثة", "duplex": "دبلكس", "fireplace": "مدفأة", "roof": "سطح",
         "frontyard": "حوش", "stairs": "درج داخلي", "garage": "كراج", "kitchen": "مطبخ"}
truth_col = {"area": "size", "age": "property_age"}

for f, name in NAMES.items():
    col = truth_col.get(f, f)
    got = [(p[f], t) for p, t in zip(parsed, raw[col]) if f in p]
    coverage = len(got) / len(raw)
    if not got:
        continue
    if f in ("area", "price"):
        acc = sum(abs(a - b) <= 0.1 * b for a, b in got if b) / len(got)
    elif f in ("district", "front"):
        acc = sum(normalize(a) == normalize(b) for a, b in got) / len(got)
    else:
        acc = sum(int(a) == int(b) for a, b in got) / len(got)
    near = (sum(abs(int(a) - int(b)) <= 1 for a, b in got) / len(got)
            if f in ("bedrooms", "bathrooms", "livingrooms", "age") else None)
    rows.append({"field": f, "name": name, "coverage": round(coverage * 100, 1), "accuracy": round(acc * 100, 1),
                 "within_1": round(near * 100, 1) if near is not None else None, "n": len(got)})

out = pd.DataFrame(rows)
out.to_csv("models/parser_eval.csv", index=False, encoding="utf-8-sig")
print(out.to_string(index=False))
print("texts evaluated:", len(raw))
