"""
One-time script: build data/districts_geo.json (district polygons + centers)
Source: github.com/homaily/Saudi-Arabia-Regions-Cities-and-Districts (json/districts.json, json/cities.json)
Usage: python tools/build_geo.py path/to/cities.json path/to/districts.json
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import json
import re
import sys

import pandas as pd

ALIASES = {"العريجاء الغربيه": "العريجاء الغربي"}


def norm(s):
    s = re.sub("[أإآ]", "ا", str(s)).replace("ة", "ه").replace("ى", "ي").replace("حي ", "").strip()
    s = re.sub(r"\s+", " ", s)
    return ALIASES.get(s, s)


cities = json.load(open(sys.argv[1], encoding="utf-8"))
districts = json.load(open(sys.argv[2], encoding="utf-8"))
city_ids = {}
for c in cities:
    if c["name_ar"] in ("الرياض", "جدة", "الدمام", "الخبر") and c["name_ar"] not in city_ids:
        city_ids[c["name_ar"]] = c["city_id"]
index = {(d["city_id"], norm(d["name_ar"])): d for d in districts}

# all districts in the RAW data (before rare districts were grouped), so every listing gets coordinates
df = pd.read_csv("data/raw.csv")
df["city"] = df["city"].str.strip()
df["district"] = df["district"].str.strip().str.replace("[أإآ]", "ا", regex=True)
pairs = df[["city", "district"]].drop_duplicates()
features = []
for _, r in pairs.iterrows():
    d = index.get((city_ids[r.city], norm(r.district)))
    if not d:
        print("not found:", r.city, r.district)
        continue
    rings = [[[round(lon, 5), round(lat, 5)] for lat, lon in ring] for ring in d["boundaries"]]
    pts = [p for ring in rings for p in ring]
    center = [sum(p[1] for p in pts) / len(pts), sum(p[0] for p in pts) / len(pts)]
    features.append({"type": "Feature", "id": f"{r.city}|{r.district}",
                     "properties": {"city": r.city, "district": r.district, "lat": center[0], "lon": center[1]},
                     "geometry": {"type": "Polygon", "coordinates": rings}})

json.dump({"type": "FeatureCollection", "features": features}, open("data/districts_geo.json", "w", encoding="utf-8"),
          ensure_ascii=False)
pd.DataFrame([{"city": f["properties"]["city"], "district": f["properties"]["district"],
               "lat": round(f["properties"]["lat"], 5), "lon": round(f["properties"]["lon"], 5)} for f in features]) \
  .to_csv("data/district_coords.csv", index=False, encoding="utf-8-sig")
print("saved", len(features), "districts of", len(pairs))
