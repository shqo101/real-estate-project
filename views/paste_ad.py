import hashlib

import pandas as pd
import streamlit as st

import llm
from ad_parser import parse_llm, parse_rules
from common import (trust_card, price_note, LABELS, amenities, info, label, load_csv, load_data, pdf_button, predict, sar, section, setup,
                    verdict, villa_form)

setup("Paste an ad", "الصق الإعلان",
      "انسخ نص أي إعلان فلة للإيجار من موقع عقار أو حراج والصقه هنا. نستخرج المواصفات من النص العربي تلقائياً "
      "(معالجة اللغة الطبيعية)، ثم نقيّم السعر.")

EXAMPLE = ("للإيجار فيلا دبلكس زاوية في حي الملقا بالرياض، المساحة ٤٠٠م، واجهة شمالية. الأرضي: مجلس رجال ومقلط "
           "وصالة ومطبخ راكب ودورة مياه وغرفة سائق. الأول: ٤ غرف نوم منها ٢ ماستر وصالة ٣ دورات مياه وغرفة خادمة. "
           "مكيفات سبليت، مسبح، مصعد، حوش. الفيلا جديدة لم تسكن. الإيجار السنوي 120 ألف قابل للتفاوض.")

df = load_data()
dists = df[df["district"] != "أخرى"].groupby("city")["district"].apply(lambda s: sorted(s.unique())).to_dict()

if "ad_text" not in st.session_state:
    st.session_state["ad_text"] = ""

with st.container(border=True):
    text = st.text_area("نص الإعلان", key="ad_text", height=170,
                        placeholder="مثال: للإيجار فيلا في حي النرجس مساحة 450م، 5 غرف نوم، مسبح، غرفة سائق، 95 ألف سنوياً...")
    c1, c2, c3 = st.columns([1, 1, 2])
    go_btn = c1.button("حلّل الإعلان", type="primary", icon=":material/auto_awesome:")
    c2.button("جرّب مثال", icon=":material/description:",
              on_click=lambda: st.session_state.update(ad_text=EXAMPLE))

    prov = llm.current()
    use_llm = False
    if prov:
        use_llm = c3.toggle("استخدم الذكاء الاصطناعي في القراءة", value=True,
                            help=f"{prov[2]}. أدق في النصوص الصعبة، وأبطأ من القواعد.")
    else:
        c3.markdown("<div class='note'>لتفعيل القراءة بالذكاء الاصطناعي: شغّل Ollama على جهازك أو أضف مفتاح API.</div>",
                    unsafe_allow_html=True)

if go_btn and text.strip():
    found = parse_rules(text, dists)
    source = "قواعد اللغة (Regex)"
    if use_llm and prov:
        with st.spinner("النموذج اللغوي يقرأ الإعلان..."):
            try:
                ai = parse_llm(text, prov)
                if ai.get("district") and ai["district"] not in sum(dists.values(), []):
                    ai.pop("district")
                found = {**found, **ai}
                source = f"قواعد اللغة + {prov[1]}"
            except Exception as e:
                st.warning(f"ما قدرنا نستخدم النموذج اللغوي ({e}). استخدمنا القواعد فقط.")
    st.session_state["ad_found"] = (found, source, hashlib.md5(text.encode()).hexdigest()[:8])

if "ad_found" not in st.session_state:
    st.stop()

found, source, h = st.session_state["ad_found"]

# ---------------- what we extracted
section("وش طلعنا من الإعلان", f"طريقة الاستخراج: {source}. راجع القيم وعدّل اللي ناقص تحت.")
fields = ["city", "district", "area", "bedrooms", "bathrooms", "livingrooms", "age", "front", "price"] + \
         [a for a in amenities() if a != "kitchen"]
chips = []
for f in fields:
    name = "السعر المطلوب" if f == "price" else label(f).split(" (")[0]
    if f in found:
        v = found[f]
        if f in amenities():
            v = "نعم" if v else "لا"
        elif f == "price":
            v = f"{v:,} ريال"
        chips.append(f"<span class='badge fair' style='margin:0 0 .4rem .4rem'>{name}: {v}</span>")
    else:
        chips.append(f"<span class='badge' style='margin:0 0 .4rem .4rem;opacity:.45;border:1px dashed "
                     f"rgba(128,128,128,.5)'>{name}</span>")
st.markdown("<div>" + "".join(chips) + "</div>", unsafe_allow_html=True)
n_found = sum(f in found for f in fields)
st.markdown(f"<div class='note'>استخرجنا {n_found} من {len(fields)} معلومة. "
            "الخانات الباهتة ما ذُكرت في الإعلان، وعبّيناها تحت بقيم افتراضية.</div>", unsafe_allow_html=True)

# ---------------- editable form prefilled
city = found.get("city", "الرياض")
city_d = df[df["city"] == city]
defaults = dict(city=city, district=found.get("district", city_d["district"].mode()[0]),
                front=found.get("front", "شمال"), area=found.get("area", int(city_d["area"].median())),
                age=found.get("age", 3), bedrooms=found.get("bedrooms", 5), bathrooms=found.get("bathrooms", 4),
                livingrooms=found.get("livingrooms", 2))
for a in amenities():
    defaults[a] = found.get(a, 1 if a == "kitchen" else 0)
for k, lim in (("bedrooms", 7), ("bathrooms", 5), ("livingrooms", 7), ("age", 40)):
    defaults[k] = min(int(defaults[k]), lim)

section("راجع المواصفات")
with st.container(border=True):
    asked = st.number_input("الإيجار السنوي المطلوب (ريال)", 0, 1000000, int(found.get("price", 0)), 5000,
                            key=f"ad_price_{h}", help="خلّه صفر إذا الإعلان ما ذكر السعر")
    villa = villa_form(f"ad_{h}", with_submit=False, defaults=defaults)

pred, low, high = (v[0] for v in predict(pd.DataFrame([villa])))

section("التقييم")
c1, c2 = st.columns([1.2, 1])
with c1:
    extra = ""
    vlabel = None
    if asked:
        vlabel, cls, msg = verdict(asked, pred, low, high)
        extra = (f"<div style='margin:.6rem 0'><span class='badge {cls}'>{vlabel}</span></div>"
                 f"<div class='r-range'>المطلوب {sar(asked)} ريال ({asked / pred - 1:+.0%} عن المتوقع)</div>"
                 f"<div class='note' style='margin-top:.4rem'>{msg}</div>")
    st.markdown(
        f"<div class='result'><div class='r-label'>الإيجار السنوي المتوقع · {price_note()}</div>"
        f"<div class='r-value'>{sar(pred)} <span style='font-size:1.1rem'>ريال</span></div>"
        f"<div class='r-range'>النطاق المرجّح: {sar(low)} - {sar(high)} ريال</div>{extra}</div>",
        unsafe_allow_html=True)
with c2:
    if asked:
        trust_card(villa, asked)
    st.write("")
    pdf_button(villa, pred, low, high, asked or None, vlabel, key=f"ad_pdf_{h}")
    st.markdown("<div class='note' style='margin-top:.6rem'>لتفسير مفصّل للسعر افتح صفحة «تقدير الإيجار».</div>",
                unsafe_allow_html=True)

ev = load_csv("models/parser_eval.csv")
if not ev.empty:
    with st.expander("دقة استخراج المواصفات من النص (تقييم على 1,469 إعلان حقيقي)"):
        st.markdown("<div class='note'>قارنّا ما يستخرجه المحلل من نص الإعلان بالبيانات المهيكلة لنفس الإعلان. "
                    "<b>التغطية</b>: نسبة الإعلانات اللي ذكرت المعلومة في النص. <b>الدقة</b>: نسبة الاستخراج الصحيح "
                    "منها. <b>±1</b>: الدقة مع السماح بفرق غرفة واحدة.</div>", unsafe_allow_html=True)
        show = ev[["name", "coverage", "accuracy", "within_1", "n"]].rename(columns={
            "name": "المعلومة", "coverage": "التغطية %", "accuracy": "الدقة %", "within_1": "الدقة ±1 %", "n": "عدد"})
        st.dataframe(show, hide_index=True, use_container_width=True, column_config={
            "الدقة %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)})
