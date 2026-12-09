"""
Arabic data assistant / المساعد الذكي
Two-step, safe design:
  1. the language model turns the question into a JSON *query plan* (no code is generated or executed)
  2. our code validates the plan against a whitelist, runs it with pandas, and the model writes the answer
     using ONLY the computed numbers (grounded answer).
"""
import json

import numpy as np
import pandas as pd

import llm

NUMERIC = ["area", "age", "bedrooms", "bathrooms", "livingrooms", "price", "price_per_m2"]
TEXT = ["city", "district", "front"]
OPS = {"==", "!=", ">", ">=", "<", "<=", "in", "contains"}
METRICS = {"median", "mean", "count", "min", "max"}


def schema_text(df, labels, flags):
    cities = sorted(df["city"].unique())
    districts = {c: sorted(df[df["city"] == c]["district"].unique().tolist()) for c in cities}
    lines = ["Columns (name: meaning):"]
    for c in TEXT + NUMERIC:
        lines.append(f"- {c}: {labels.get(c, c)}")
    lines.append("- Yes/No columns (0/1): " + ", ".join(f"{f} ({labels.get(f, f)})" for f in flags))
    lines.append(f"Cities: {cities}")
    for c, ds in districts.items():
        lines.append(f"Districts in {c}: {ds}")
    lines.append(f"Fronts: {sorted(df['front'].unique().tolist())}")
    lines.append("price = annual villa rent in SAR. price_per_m2 = rent / area.")
    return "\n".join(lines)


PLAN_PROMPT = """You are a data analyst for a Saudi villa-rent dataset. Convert the user's Arabic question into a JSON
query plan. Do NOT answer the question. Use only the columns listed.

{schema}

Return JSON with these keys:
{{
 "intent": "aggregate" | "list" | "predict" | "general",
 "filters": [{{"col": "<column>", "op": "==|!=|>|>=|<|<=|in|contains", "value": <value or list>}}],
 "group_by": "<column or null>",           # for aggregate
 "metric": "median|mean|count|min|max",    # for aggregate (default median)
 "target": "<numeric column>",             # what to measure (default price)
 "sort": "asc|desc",
 "sort_by": "<column>",                    # for list
 "limit": <int, default 10>,
 "villa": {{<column>: <value>}},            # for predict: specs the user gave
 "title": "<short Arabic title for the result>"
}}
Rules: column names must be the English names above (city, district, price, ...). City values must be Arabic exactly
as listed. "cheapest" -> sort asc; "most expensive"/"biggest" -> sort desc. For districts use op "contains" with the
core name (e.g. "الملقا"). Use "general" only for questions not answerable from the data.

Examples:
Q: وش أرخص 5 أحياء في الرياض حسب سعر المتر؟
A: {{"intent":"aggregate","filters":[{{"col":"city","op":"==","value":"الرياض"}}],"group_by":"district","metric":"median","target":"price_per_m2","sort":"asc","limit":5,"title":"أرخص أحياء الرياض"}}
Q: كم متوسط إيجار الفلل اللي فيها مسبح في جدة؟
A: {{"intent":"aggregate","filters":[{{"col":"city","op":"==","value":"جدة"}},{{"col":"pool","op":"==","value":1}}],"group_by":null,"metric":"mean","target":"price","title":"متوسط إيجار الفلل بمسبح في جدة"}}
Q: اعرض أكبر الفلل في الخبر تحت 80 ألف
A: {{"intent":"list","filters":[{{"col":"city","op":"==","value":"الخبر"}},{{"col":"price","op":"<=","value":80000}}],"sort_by":"area","sort":"desc","limit":10,"title":"أكبر فلل الخبر تحت 80 ألف"}}
Q: كم إيجار فلة 400 متر في حي الملقا فيها مسبح؟
A: {{"intent":"predict","villa":{{"city":"الرياض","district":"الملقا","area":400,"pool":1}},"title":"تقدير إيجار فلة في الملقا"}}"""

ANSWER_PROMPT = """أنت مساعد عقاري. اكتب باللغة العربية فقط (ممنوع أي لغة أخرى أو حروف غير عربية). اكتب جواباً واضحاً ومختصراً (2-4 جمل) لسؤال المستخدم، معتمداً فقط على
النتائج المحسوبة المرفقة. لا تخترع أرقاماً غير موجودة. اذكر الأرقام مع الوحدة (ريال، م²). إذا كانت النتائج فارغة
قل ذلك واقترح توسيع الشروط. {note}"""


import re

CITY_ALIASES = {"riyadh": "الرياض", "الرياض": "الرياض", "رياض": "الرياض", "jeddah": "جدة", "jedda": "جدة",
                "جده": "جدة", "جدة": "جدة", "dammam": "الدمام", "الدمام": "الدمام", "دمام": "الدمام",
                "khobar": "الخبر", "al khobar": "الخبر", "الخبر": "الخبر", "خبر": "الخبر"}
COL_ALIASES = {"المدينه": "city", "الحي": "district", "حي": "district", "الواجهه": "front", "المساحه": "area",
               "مساحه": "area", "size": "area", "العمر": "age", "عمر العقار": "age", "property_age": "age",
               "غرف النوم": "bedrooms", "الغرف": "bedrooms", "rooms": "bedrooms", "دورات المياه": "bathrooms",
               "الصالات": "livingrooms", "السعر": "price", "الايجار": "price", "الايجار السنوي": "price",
               "rent": "price", "annual_rent": "price", "سعر المتر": "price_per_m2", "price_per_meter": "price_per_m2",
               "price_per_sqm": "price_per_m2", "ppm": "price_per_m2", "مسبح": "pool", "مصعد": "elevator",
               "مكيفات": "ac", "غرفه سائق": "driver_room", "غرفه خادمه": "maid_room", "قبو": "basement",
               "مؤثثه": "furnished", "حوش": "frontyard", "كراج": "garage", "سطح": "roof", "دبلكس": "duplex"}
OP_ALIASES = {"=": "==", "eq": "==", "equals": "==", "is": "==", "ne": "!=", "gt": ">", "gte": ">=", "lt": "<",
              "lte": "<=", "less_than": "<", "greater_than": ">", "like": "contains", "includes": "contains"}
AGG_ALIASES = {"average": "mean", "avg": "mean", "متوسط": "mean", "وسيط": "median", "عدد": "count",
               "sum": "count", "minimum": "min", "maximum": "max"}


def _norm(x):
    x = re.sub("[أإآ]", "ا", str(x)).replace("ة", "ه").replace("ى", "ي").strip().lower()
    return re.sub(r"\s+", " ", x)


def _col(c, cols):
    if c in cols:
        return c
    n = _norm(c).replace("_", " ")
    for k, v in COL_ALIASES.items():
        if n == _norm(k):
            return v
    n2 = n.replace(" ", "_")
    return n2 if n2 in cols else None


def _num(v):
    if isinstance(v, (int, float)):
        return v
    t = _norm(v)
    if t in ("true", "yes", "نعم", "موجود"):
        return 1
    if t in ("false", "no", "لا"):
        return 0
    m = re.search(r"[\d.]+", t.replace(",", ""))
    if not m:
        return None
    n = float(m.group(0))
    return n * 1000 if ("الف" in t or "k" in t) and n < 10000 else n


def _value(col, v, df):
    if col == "city":
        vals = v if isinstance(v, list) else [v]
        out = [CITY_ALIASES.get(_norm(x), x) for x in vals]
        return out if isinstance(v, list) else out[0]
    if col in ("district", "front"):
        return v
    if isinstance(v, list):
        return [_num(x) for x in v]
    return _num(v)


def _city_in(question):
    """city named in the question (whole words, also with prefixes like ب / و / في)"""
    words = set()
    for w in re.findall(r"[\w]+", _norm(question)):
        words.update({w, re.sub(r"^(?:و|ب|ف|ل)", "", w)})
    for alias, city in CITY_ALIASES.items():
        if _norm(alias) in words:
            return city
    return None


def _validate(plan, df, flags, question=""):
    cols = set(TEXT + NUMERIC + list(flags))
    intent = str(plan.get("intent", "aggregate")).lower()
    clean = {"intent": intent if intent in ("aggregate", "list", "predict", "general") else "aggregate",
             "filters": [], "title": plan.get("title") or "", "fixes": []}
    for f in plan.get("filters") or []:
        if not isinstance(f, dict):
            continue
        c = _col(f.get("col") or f.get("column") or "", cols)
        op = str(f.get("op") or f.get("operator") or "==").strip().lower()
        op = OP_ALIASES.get(op, op)
        v = f.get("value")
        if c is None or op not in OPS or v is None:
            clean["fixes"].append(f"تجاهلنا شرطاً غير مفهوم: {f}")
            continue
        v = _value(c, v, df)
        if v is None:
            continue
        if c == "district" and op == "==":
            op = "contains"
        clean["filters"].append((c, op, v))
    # the question names a city but the plan forgot it -> add it
    city_q = _city_in(question)
    if city_q and not any(c == "city" for c, _, _ in clean["filters"]):
        clean["filters"].append(("city", "==", city_q))
        clean["fixes"].append(f"أضفنا شرط المدينة {city_q} من نص السؤال")
    g = plan.get("group_by")
    clean["group_by"] = _col(g, cols) if g else None
    m = str(plan.get("metric") or "median").lower()
    m = AGG_ALIASES.get(m, m)
    clean["metric"] = m if m in METRICS else "median"
    t = _col(plan.get("target") or "price", cols)
    clean["target"] = t if t in NUMERIC else "price"
    srt = str(plan.get("sort") or "desc").lower()
    clean["sort"] = "asc" if srt.startswith("asc") or srt in ("ascending", "تصاعدي", "low") else "desc"
    sb = _col(plan.get("sort_by") or "", cols)
    clean["sort_by"] = sb or clean["target"]
    lim = _num(plan.get("limit") or 10)
    clean["limit"] = int(max(1, min(lim or 10, 30)))
    villa = {}
    for k, v in (plan.get("villa") or {}).items():
        c = _col(k, cols)
        if c:
            villa[c] = _value(c, v, df) if c != "district" else str(v)
    clean["villa"] = villa
    if clean["intent"] == "predict" and "city" not in villa and city_q:
        villa["city"] = city_q
    return clean


def _apply_one(out, c, op, v):
    s = out[c]
    if op == "contains":
        core = _norm(str(v)).replace("حي ", "")
        return out[s.map(_norm).str.contains(core, regex=False)]
    if op == "in":
        vals = v if isinstance(v, list) else [v]
        if c in TEXT:
            vals = {_norm(x) for x in vals}
            return out[s.map(_norm).isin(vals)]
        return out[s.isin(vals)]
    if c in TEXT:
        hit = s.map(_norm) == _norm(v)
        return out[hit] if op == "==" else out[~hit]
    try:
        v = float(v)
    except (TypeError, ValueError):
        return out
    return out[{"==": s == v, "!=": s != v, ">": s > v, ">=": s >= v, "<": s < v, "<=": s <= v}[op]]


def _apply_filters(df, filters, fixes=None):
    out = df
    for c, op, v in filters:
        nxt = _apply_one(out, c, op, v)
        if nxt.empty and c in TEXT and fixes is not None:
            fixes.append(f"ما لقينا «{v}» في {c}، فتجاهلنا هذا الشرط")
            continue
        out = nxt
    return out


def run_plan(plan, df):
    """returns (result DataFrame, kind)"""
    d = _apply_filters(df, plan["filters"], plan.setdefault("fixes", []))
    if plan["intent"] == "aggregate":
        if plan["group_by"]:
            g = d.groupby(plan["group_by"])[plan["target"]]
            res = (g.size() if plan["metric"] == "count" else g.agg(plan["metric"])).rename("value").to_frame()
            res["n"] = g.size()
            if plan["group_by"] == "district":
                res = res[res["n"] >= 3]
            res = res.sort_values("value", ascending=plan["sort"] == "asc").head(plan["limit"]).reset_index()
        else:
            val = len(d) if plan["metric"] == "count" else (d[plan["target"]].agg(plan["metric"]) if len(d) else np.nan)
            res = pd.DataFrame([{"value": val, "n": len(d)}])
        return res, "aggregate"
    if plan["intent"] == "list":
        cols = ["city", "district", "area", "bedrooms", "bathrooms", "age", "price", "price_per_m2"]
        res = d.sort_values(plan["sort_by"], ascending=plan["sort"] == "asc")[cols].head(plan["limit"])
        return res, "list"
    return d.head(0), plan["intent"]


def make_plan(question, df, labels, flags, history=None, provider=None):
    msgs = [{"role": "system", "content": PLAN_PROMPT.format(schema=schema_text(df, labels, flags))}]
    for h in (history or [])[-4:]:
        msgs.append({"role": h["role"], "content": h["content"][:500]})
    msgs.append({"role": "user", "content": question})
    raw = llm.chat(msgs, json_mode=True, temperature=0, provider=provider)
    if not isinstance(raw, dict):
        raw = {}
    return raw, _validate(raw, df, flags, question)


def write_answer(question, plan, result, note="", extra_facts="", provider=None):
    table = result.head(15).to_csv(index=False) if len(result) else "(لا توجد نتائج)"
    msgs = [{"role": "system", "content": ANSWER_PROMPT.format(note=note)},
            {"role": "user", "content": f"السؤال: {question}\n\nالخطة: {json.dumps(plan, ensure_ascii=False)}\n\n"
                                        f"النتائج المحسوبة:\n{table}\n{extra_facts}"}]
    text = llm.chat(msgs, temperature=0.2, provider=provider)
    return clean_text(text)


def clean_text(text):
    """small models sometimes slip into Chinese or other scripts: keep Arabic, Latin, digits, punctuation"""
    text = re.sub(r"[\u2E80-\u9FFF\uAC00-\uD7AF\u3040-\u30FF\u0400-\u04FF]+", "", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()
