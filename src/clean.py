"""
Step 1 - Data cleaning / تنظيف البيانات
Usage: python src/clean.py data/raw.csv
Output: data/clean.csv
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import sys
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ad_parser import TEXT_FLAGS, text_flags  # noqa: E402

# Possible column names in different Saudi real-estate datasets
# أسماء الأعمدة المحتملة في داتا سيتات العقار المختلفة
COLUMN_ALIASES = {
    "price": ["price", "السعر", "سعر", "total_price", "price_sar"],
    "city": ["city", "المدينة", "مدينة"],
    "district": ["district", "neighborhood", "neighbourhood", "الحي", "حي"],
    "area": ["area", "size", "space", "المساحة", "مساحة", "area_sqm"],
    "bedrooms": ["bedrooms", "beds", "rooms", "غرف", "عدد الغرف", "غرف النوم"],
    "bathrooms": ["bathrooms", "baths", "wc", "livings_wc", "دورات المياه", "حمامات"],
    "property_type": ["property_type", "type", "category", "نوع العقار", "النوع"],
    "age": ["age", "property_age", "عمر العقار", "العمر"],
    "street_width": ["street_width", "عرض الشارع"],
}


REPORT = {}


def normalize(name: str) -> str:
    return re.sub(r"[\s\-]+", "_", str(name).strip().lower())


def map_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename dataset columns to standard names."""
    rename = {}
    norm_cols = {normalize(c): c for c in df.columns}
    for std, aliases in COLUMN_ALIASES.items():
        for a in aliases:
            if normalize(a) in norm_cols and norm_cols[normalize(a)] not in rename:
                rename[norm_cols[normalize(a)]] = std
                break
    df = df.rename(columns=rename)
    if "price" not in df.columns:
        raise ValueError(f"No price column found. Columns: {list(df.columns)}")
    # drop free-text columns (ad description) - not used by the model
    text_cols = [c for c in df.columns if normalize(c) in ("details", "description", "الوصف")]
    return df.drop(columns=text_cols)


def to_number(s: pd.Series) -> pd.Series:
    """'1,200,000 ريال' -> 1200000"""
    return pd.to_numeric(
        s.astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce"
    )


def clean(df: pd.DataFrame) -> pd.DataFrame:
    # text features from the ad description (before the text column is dropped)
    txt = next((c for c in df.columns if normalize(c) in ("details", "description", "الوصف")), None)
    flags = pd.DataFrame([text_flags(t) for t in (df[txt] if txt else [""] * len(df))], index=df.index)
    df = pd.concat([df, flags], axis=1)
    df = map_columns(df).copy()
    report = {"rows_before": len(df)}

    # numeric columns
    for c in ["price", "area", "bedrooms", "bathrooms", "age", "street_width"]:
        if c in df:
            df[c] = to_number(df[c])

    # text columns: trim + unify Arabic letters (أ/إ/آ -> ا, ة -> ه)
    for c in df.select_dtypes(include=["object", "string"]).columns:
        if c in df:
            df[c] = (
                df[c].astype(str).str.strip()
                .str.replace(r"[أإآ]", "ا", regex=True)
                .replace({"nan": np.nan, "": np.nan})
            )

    df = df.drop_duplicates()
    report["after_duplicates"] = len(df)
    df = df[df["price"] >= 10000]  # remove wrong/monthly entries
    report["after_min_price"] = len(df)
    if "area" in df:
        df = df[(df["area"] >= 100) & (df["area"] <= 5000)]
    report["after_area_range"] = len(df)

    # remove price outliers with IQR on price per m2 (or on price)
    target = df["price"] / df["area"] if "area" in df else df["price"]
    q1, q3 = target.quantile([0.25, 0.75])
    iqr = q3 - q1
    mask = target.between(q1 - 1.5 * iqr, q3 + 1.5 * iqr)
    df = df[mask]
    report["after_outliers"] = len(df)

    # fill missing values
    for c in df.select_dtypes("number").columns:
        df[c] = df[c].fillna(df[c].median())
    for c in df.select_dtypes(include=["object", "string"]).columns:
        df[c] = df[c].fillna("غير محدد")

    # coordinates of the district centre (before rare districts are grouped)
    coords_file = ROOT / "data" / "district_coords.csv"
    if coords_file.exists() and "district" in df:
        coords = pd.read_csv(coords_file)
        df = df.merge(coords, on=["city", "district"], how="left")
        city_mean = df.groupby("city")[["lat", "lon"]].transform("mean")
        df["lat"] = df["lat"].fillna(city_mean["lat"]).round(5)
        df["lon"] = df["lon"].fillna(city_mean["lon"]).round(5)
        report["with_coords"] = round(float(df["lat"].notna().mean()), 3)

    # keep rare districts grouped to avoid noise
    if "district" in df:
        counts = df["district"].value_counts()
        rare = counts[counts < 5].index
        df.loc[df["district"].isin(rare), "district"] = "أخرى"

    if "area" in df:
        df["price_per_m2"] = (df["price"] / df["area"]).round(0)

    report["rows_after"] = len(df)
    report["districts"] = int(df["district"].nunique()) if "district" in df else 0
    print("Cleaning report / تقرير التنظيف:", report)
    REPORT.update(report)
    return df.reset_index(drop=True)


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "data/raw.csv"
    raw = pd.read_csv(src, encoding_errors="ignore")
    out = clean(raw)
    out.to_csv("data/clean.csv", index=False, encoding="utf-8-sig")
    import json
    with open("data/cleaning_report.json", "w", encoding="utf-8") as f:
        json.dump(REPORT, f, ensure_ascii=False, indent=1)
    print("Saved data/clean.csv", out.shape)
