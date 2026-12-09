"""
Arabic real-estate ad parser / مستخرج المواصفات من نص الإعلان
Rule-based NLP: text normalisation + regular expressions + keyword lists with negation handling.
Optional: a local LLM through Ollama (http://localhost:11434) for harder texts.
"""
import json
import re

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
WORD_NUM = {"واحد": 1, "واحده": 1, "اثنين": 2, "اثنتين": 2, "ثلاث": 3, "ثلاثه": 3, "اربع": 4, "اربعه": 4,
            "خمس": 5, "خمسه": 5, "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7}
CITIES = {"الرياض": ["الرياض", "رياض"], "جدة": ["جده"], "الدمام": ["الدمام", "دمام"], "الخبر": ["الخبر"]}
NEG = r"(?:لا ?يوجد|لايوجد|بدون|بلا|غير متوفر|ما فيه|مافيه|ليس فيها|لا تحتوي)"

# feature -> keywords (already normalised: ة->ه, أ/إ/آ->ا, ى->ي)
AMENITIES = {
    "pool": [r"مسبح", r"حمام سباحه"],
    "elevator": [r"مصعد", r"اصنصير", r"اسانسير"],
    "ac": [r"مكيف", r"تكييف", r"سبليت", r"مركزي"],
    "driver_room": [r"غرف[هة]? ?(?:ال)?(?:سائق|سايق|سواق|سايقين)"],
    "maid_room": [r"غرف[هة]? ?(?:ال)?(?:خادم|خادمه|شغال|شغاله|عامل|عامله)", r"غرفه خدم"],
    "basement": [r"قبو", r"بدروم"],
    "furnished": [r"مفروش", r"مؤثث", r"موثث"],
    "roof": [r"سطح", r"روف"],
    "frontyard": [r"حوش", r"فناء", r"حديقه"],
    "duplex": [r"دب?و?لكس", r"دوبلكس", r"دبلوكس"],
    "stairs": [r"درج"],
    "garage": [r"كراج", r"جراج", r"جراش", r"مدخل سيار", r"موقف سيار", r"مظل[هة]? سيار"],
    "fireplace": [r"مدفا", r"مشب"],
    "kitchen": [r"مطبخ"],
}
# quality signals in the ad text, used as model features (same function in training and in the app)
TEXT_FLAGS = {
    "new_build": [r"جديد", r"لم تسكن", r"ما سكنت", r"اول ساكن", r"حديث البناء", r"حديثه البناء"],
    "master": [r"ماستر", r"جناح"],
    "corner": [r"زاوي[هة]", r"زاويتين", r"على شارعين", r"ركني[هة]"],
    "renovated": [r"مجدد", r"ترميم", r"مرمم", r"تشطيب جديد", r"تم تجديد"],
    "luxury": [r"فاخر", r"فخم", r"راقي", r"مودرن", r"تصميم حديث", r"ديكور", r"تشطيب فاخر", r"سمارت"],
    "annex": [r"ملحق"],
}

FRONTS = [("شمال شرقي", r"شمال(?:يه)? شرقي"), ("شمال غربي", r"شمال(?:يه)? غربي"),
          ("جنوب شرقي", r"جنوب(?:يه)? شرقي"), ("جنوب غربي", r"جنوب(?:يه)? غربي"),
          ("4 شوارع", r"(?:4|اربع) شوارع"), ("3 شوارع", r"(?:3|ثلاث) شوارع"),
          ("شمال", r"شمالي?ه?"), ("جنوب", r"جنوبي?ه?"), ("شرق", r"شرقي?ه?"), ("غرب", r"غربي?ه?")]


def normalize(t: str) -> str:
    t = str(t).translate(AR_DIGITS)
    t = re.sub("[أإآ]", "ا", t).replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ـ", "")
    t = re.sub(r"[ً-ْ]", "", t)              # tashkeel
    t = re.sub(r"(.)\1{2,}", r"\1", t)                 # للايجاااار -> للايجار
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)            # 80,000 -> 80000
    t = re.sub(r"(\d)([^\d\s.])", r"\1 \2", t)         # 4غرف -> 4 غرف
    t = re.sub(r"([^\d\s.])(\d)", r"\1 \2", t)
    return re.sub(r"\s+", " ", t).strip()


def _num_before(t, pattern, lo, hi):
    m = re.search(r"(\d+|" + "|".join(WORD_NUM) + r") ?(?:" + pattern + ")", t)
    if not m:
        return None
    v = int(m.group(1)) if m.group(1).isdigit() else WORD_NUM[m.group(1)]
    return v if lo <= v <= hi else None


def _count(t, pattern, two=None, one=None, cap=10):
    """sum all 'N <pattern>' mentions + dual forms (غرفتين) + lone singular mentions"""
    nums = r"(\d{1,2}|" + "|".join(WORD_NUM) + r") ?(?:" + pattern + ")"
    total, spans = 0, []
    for m in re.finditer(nums, t):
        v = int(m.group(1)) if m.group(1).isdigit() else WORD_NUM[m.group(1)]
        if 1 <= v <= 12:
            total += v
            spans.append(m.span())
    if two:
        total += 2 * len(re.findall(two, t))
    if one:
        for m in re.finditer(one, t):
            if not any(a <= m.start() <= b for a, b in spans):
                total += 1
    return min(total, cap) if total else None


def _has(t, patterns):
    """1 = mentioned, 0 = explicitly negated, None = not mentioned"""
    found = None
    for p in patterns:
        for m in re.finditer(p, t):
            before = t[max(0, m.start() - 18):m.start()]
            before = re.split(r"[،,.؛;\n]", before)[-1]      # a negation never crosses punctuation
            if re.search(NEG + r"\s*\S*\s*$", before):
                return 0
            found = 1
    return found


def parse_rules(text: str, districts_by_city=None) -> dict:
    t = normalize(text)
    out = {}

    # city
    for city, keys in CITIES.items():
        if any(k in t for k in keys):
            out["city"] = city
            break

    # district: longest known name found in the text
    if districts_by_city:
        best = None
        for city, names in districts_by_city.items():
            if out.get("city") and city != out["city"]:
                continue
            for name in names:
                core = normalize(name).replace("حي ", "")
                if len(core) >= 3 and re.search(r"(?:^|\s|ب)" + re.escape(core) + r"(?:\s|$|،|,|\.)", t):
                    if not best or len(core) > len(best[2]):
                        best = (city, name, core)
        if best:
            out.setdefault("city", best[0])
            out["district"] = best[1]

    # area
    m = re.search(r"(?:مساح[هة]?|المساح[هة]?|مساحه الارض|على مساحه|ارض)\D{0,15}(\d{3,4})", t) or \
        re.search(r"(\d{3,4}) ?(?:م|متر|م2|م²|مربع)(?:\s|$)", t)
    if m and 100 <= int(m.group(1)) <= 5000:
        out["area"] = int(m.group(1))

    # rooms: ads list rooms floor by floor, so add every mention (site caps: 7 bedrooms, 5 bathrooms)
    out["bedrooms"] = _count(t, r"(?:غرف|غرفه)(?! ?(?:سائق|سايق|سواق|خادم|شغال|عامل|خدم|كبار|غسيل|طعام|ملابس))",
                             two=r"غرفتين(?! ?(?:سائق|خادم|شغال))", one=r"غرفه ماستر|جناح نوم", cap=7)
    out["bathrooms"] = _count(t, r"(?:دورات|دوره) ?مياه|حمامات|حمام(?! سباحه)",
                              two=r"حمامين|دورتين(?: مياه)?", one=r"دوره مياه|حمام(?! سباحه)", cap=5)
    lv = _num_before(t, r"صالات", 1, 7)
    out["livingrooms"] = lv or (2 if "صالتين" in t else (len(re.findall(r"صال[هة]", t)) or None))

    # age
    if re.search(r"جديد|لم تسكن|ما سكنت|اول ساكن|تشطيب جديد", t):
        out["age"] = 0
    else:
        a = _num_before(t, r"سن(?:ه|وات)", 1, 40)
        m = re.search(r"عمر (?:العقار|الفيلا|الفله|المبني)?\s*(\d{1,2})", t)
        out["age"] = int(m.group(1)) if m else a

    # front
    for name, p in FRONTS:
        if re.search(r"(?:واجه[هة]|واجهه|الواجه[هة])\s*" + p, t) or re.search(r"\b" + p + r"\b", t):
            out["front"] = name
            break

    # price (annual rent)
    m = re.search(r"(\d{2,3}(?:\.\d)?) ?(?:الف|ا?لف|k)", t)
    if m:
        out["price"] = int(float(m.group(1)) * 1000)
    else:
        m = re.search(r"(?:السعر|المطلوب|الايجار|سنوي|بسعر|ب)\D{0,12}(\d{5,6})", t) or re.search(r"(\d{5,6}) ?ريال", t)
        if m and 10000 <= int(m.group(1)) <= 1000000:
            out["price"] = int(m.group(1))

    for f, pats in AMENITIES.items():
        v = _has(t, pats)
        if v is not None:
            out[f] = v
    for f, v in text_flags(text).items():
        if v:
            out[f] = 1
    return {k: v for k, v in out.items() if v is not None}


def text_flags(text) -> dict:
    t = normalize(text) if isinstance(text, str) else ""
    return {f: int(any(_has(t, [p]) == 1 for p in pats)) for f, pats in TEXT_FLAGS.items()}


# ---------------------------------------------------------------- optional local LLM (Ollama)
PROMPT = """You extract villa rental listing details from Arabic text. Reply ONLY with JSON using these keys
(omit a key if not mentioned): city (one of الرياض, جدة, الدمام, الخبر), district (Arabic, start with "حي "),
area (m2 int), bedrooms (int), bathrooms (int), livingrooms (int), age (years int, 0 if new),
price (annual rent SAR int), front (one of شمال, جنوب, شرق, غرب, شمال شرقي, شمال غربي, جنوب شرقي, جنوب غربي),
and 0/1 flags: pool, elevator, ac, driver_room, maid_room, basement, furnished, roof, frontyard, duplex, stairs,
garage, fireplace, kitchen, new_build, master (master bedroom), corner (corner plot), renovated, luxury, annex.
The user message is the ad text."""


def parse_llm(text, provider=None):
    """extract specs with whichever language model is available (local Ollama or cloud API)"""
    import llm
    data = llm.chat([{"role": "system", "content": PROMPT}, {"role": "user", "content": text}],
                    json_mode=True, provider=provider)
    clean = {}
    for k, v in data.items():
        if v in (None, "", "null"):
            continue
        if k in ("city", "district", "front"):
            clean[k] = str(v).strip()
        else:
            try:
                clean[k] = int(float(v))
            except (TypeError, ValueError):
                pass
    return clean
