"""The assistant must never run unsafe or unknown columns from a language-model plan."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assistant import _validate, run_plan  # noqa: E402

DF = pd.DataFrame({"city": ["الرياض"] * 4 + ["جدة"] * 2, "district": ["أ", "أ", "أ", "ب", "ج", "ج"],
                   "front": ["شمال"] * 6, "area": [300, 400, 500, 350, 600, 700], "age": [1] * 6,
                   "bedrooms": [4] * 6, "bathrooms": [4] * 6, "livingrooms": [2] * 6,
                   "price": [60000, 80000, 100000, 50000, 120000, 150000], "pool": [0, 1, 1, 0, 1, 1]})
DF["price_per_m2"] = DF["price"] / DF["area"]


def test_unknown_columns_and_ops_are_dropped():
    plan = _validate({"intent": "list", "filters": [{"col": "__import__", "op": "==", "value": 1},
                                                   {"col": "city", "op": "exec", "value": "x"}]}, DF, ["pool"])
    assert plan["filters"] == []


def test_aggregate_by_city():
    plan = _validate({"intent": "aggregate", "group_by": "city", "metric": "median", "target": "price"}, DF, ["pool"])
    res, kind = run_plan(plan, DF)
    assert kind == "aggregate" and set(res["city"]) == {"الرياض", "جدة"}


def test_filter_amenity_and_limit():
    plan = _validate({"intent": "list", "filters": [{"col": "pool", "op": "==", "value": 1}], "sort_by": "price",
                      "sort": "asc", "limit": 2}, DF, ["pool"])
    res, _ = run_plan(plan, DF)
    assert list(res["price"]) == [80000, 100000]


# ---- typical mistakes of small local models (e.g. qwen2.5:3b) must still give the right answer
def test_arabic_column_names_english_city_and_loose_ops():
    raw = {"intent": "aggregate", "filters": [{"col": "المدينة", "op": "=", "value": "Riyadh"}],
           "group_by": "الحي", "metric": "average", "target": "سعر المتر", "sort": "ascending", "limit": "5"}
    plan = _validate(raw, DF, ["pool"], "وش أرخص الأحياء في الرياض")
    assert plan["filters"] == [("city", "==", "الرياض")]
    assert plan["group_by"] == "district" and plan["metric"] == "mean" and plan["sort"] == "asc"
    res, _ = run_plan(plan, DF)
    assert len(res) >= 1 and res["district"].iloc[0] == "أ"


def test_missing_city_is_taken_from_the_question():
    plan = _validate({"intent": "aggregate", "group_by": None, "target": "price"}, DF, ["pool"],
                     "كم متوسط الإيجار في جدة؟")
    assert ("city", "==", "جدة") in plan["filters"]


def test_price_written_as_text_and_boolean_amenity():
    raw = {"intent": "list", "filters": [{"col": "price", "op": "lte", "value": "120 ألف"},
                                         {"col": "مسبح", "op": "==", "value": "yes"}]}
    plan = _validate(raw, DF, ["pool"])
    assert ("price", "<=", 120000) in plan["filters"] and ("pool", "==", 1) in plan["filters"]


def test_unknown_district_is_relaxed_not_empty():
    raw = {"intent": "list", "filters": [{"col": "district", "op": "==", "value": "حي غير موجود"}]}
    plan = _validate(raw, DF, ["pool"])
    res, _ = run_plan(plan, DF)
    assert len(res) > 0 and any("تجاهلنا" in f for f in plan["fixes"])


def test_chinese_characters_are_removed():
    from assistant import clean_text
    assert clean_text("لا توجد نتائج 请 توسيع الشروط") == "لا توجد نتائج توسيع الشروط"
