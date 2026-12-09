import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import llm
from assistant import make_plan, run_plan, write_answer
from common import (ACCENT, LABELS, adjusting, amenities, chart, info, label, load_csv, load_data, market_factor,
                    predict, price_note, sar, setup, style)

setup("AI assistant", "المساعد الذكي",
      "اسأل عن سوق إيجار الفلل بالعربي. المساعد يحوّل سؤالك لاستعلام آمن على البيانات، ويجاوب من الأرقام الحقيقية فقط.")

EXAMPLES = ["وش أرخص 5 أحياء في الرياض حسب سعر المتر؟", "كم متوسط إيجار الفلل اللي فيها مسبح في جدة؟",
            "اعرض أكبر الفلل في الخبر تحت 80 ألف", "كم إيجار فلة 400 متر في حي الملقا فيها مسبح وغرفة سائق؟"]

provider = llm.current()
if provider is None:
    st.warning("المساعد يحتاج نموذج لغوي. على جهازك: شغّل Ollama (مثلاً `ollama run qwen2.5:3b`) وحدّث الصفحة. "
               "وبعد النشر أونلاين: أضف مفتاح API في إعدادات Secrets (شوف ملف secrets.example.toml).")
    st.stop()
st.markdown(f"<div class='note'>النموذج المستخدم: {provider[2]} · الأسعار {price_note()}</div>", unsafe_allow_html=True)
if provider[0] == "ollama" and any(x in provider[1] for x in (":0.5b", ":1.5b", ":3b")):
    st.info("النموذج الحالي صغير، وممكن يغلط في الأسئلة المعقدة. للحصول على نتائج أدق نزّل نموذج أكبر: "
            "`ollama pull qwen2.5:7b` (يحتاج 8 جيجا رام)، وبعدها اختره من القائمة الجانبية.")

# data with prices adjusted to today's market when the sidebar switch is on
df = load_data().copy()
if adjusting():
    k = df["city"].map(market_factor)
    df["price"] = (df["price"] * k).round(-2)
    df["price_per_m2"] = (df["price_per_m2"] * k).round(0)
flags = [a for a in amenities()]

if "chat" not in st.session_state:
    st.session_state["chat"] = []

cols = st.columns(len(EXAMPLES))
for c, ex in zip(cols, EXAMPLES):
    if c.button(ex, use_container_width=True):
        st.session_state["pending_q"] = ex


def render(msg):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("table") is None and msg.get("plan"):
            with st.expander("الخطة اللي فهمها المساعد"):
                st.json(msg["plan"], expanded=True)
        if msg.get("table") is not None:
            t = msg["table"]
            if msg.get("chart"):
                x, y = t.columns[0], "value"
                fig = go.Figure(go.Bar(x=t[y], y=t[x].astype(str), orientation="h", marker_color=ACCENT,
                                       text=[sar(v) for v in t[y]], textposition="outside"))
                style(fig, 60 + 32 * len(t), legend=False)
                fig.update_yaxes(autorange="reversed")
                fig.update_xaxes(range=[0, t[y].max() * 1.2], tickformat=",.0f")
                chart(fig, key=f"c{id(msg)}")
            with st.expander("البيانات والخطة"):
                st.dataframe(t.rename(columns={**LABELS, "value": "القيمة", "n": "عدد الفلل"}), hide_index=True,
                             use_container_width=True)
                st.json(msg.get("plan", {}), expanded=False)


for m in st.session_state["chat"]:
    render(m)

q = st.chat_input("اكتب سؤالك...") or st.session_state.pop("pending_q", None)
if q:
    st.session_state["chat"].append({"role": "user", "content": q})
    render(st.session_state["chat"][-1])
    with st.chat_message("assistant"):
        with st.spinner("أحلل السؤال..."):
            try:
                history = [{"role": m["role"], "content": m["content"]} for m in st.session_state["chat"][:-1]]
                raw, plan = make_plan(q, df, LABELS, flags, history)
                result, kind = run_plan(plan, df)
                extra = ""
                if kind == "predict":
                    meta = info()
                    city = plan["villa"].get("city", "الرياض")
                    base = df[df["city"] == city]
                    villa = {"city": city, "district": plan["villa"].get("district", base["district"].mode()[0]),
                             "front": plan["villa"].get("front", "شمال"),
                             "area": plan["villa"].get("area", int(base["area"].median())), "age": 3,
                             "bedrooms": 5, "bathrooms": 4, "livingrooms": 2}
                    villa.update({k: v for k, v in plan["villa"].items() if k in meta["features"]})
                    if villa["district"] not in base["district"].values:
                        match = [d for d in base["district"].unique() if str(villa["district"]).replace("حي ", "") in d]
                        villa["district"] = match[0] if match else base["district"].mode()[0]
                    p, lo, hi = (v[0] for v in predict(pd.DataFrame([villa])))
                    result = pd.DataFrame([{"المتوقع": round(p), "الحد الأدنى": round(lo), "الحد الأعلى": round(hi),
                                            **{label(k): v for k, v in villa.items()}}])
                elif kind == "general":
                    fi = load_csv("models/feature_importance.csv").head(6)
                    m = load_csv("models/metrics.csv").head(1)
                    extra = (f"\nحقائق عن المشروع: أهم المتغيرات {', '.join(label(x) for x in fi['feature'])}. "
                             f"دقة النموذج: MAPE {m['MAPE %'].iloc[0]}%، R² {m['R2'].iloc[0]}. "
                             f"عدد الفلل {len(df)} في 4 مدن.")
                note = f"الأسعار {price_note()}."
                if kind in ("aggregate", "list") and (result is None or len(result) == 0 or
                                                      result.get("value", pd.Series([1])).isna().all()):
                    answer = ("ما لقيت فلل تطابق هذا السؤال. افتح «البيانات والخطة» تحت عشان تشوف كيف فهمت السؤال، "
                              "وجرّب تصيغه بشكل أوضح (مثلاً اذكر المدينة واسم الحي بدون كلمة «حي»).")
                else:
                    answer = write_answer(q, plan, result, note, extra)
                if plan.get("fixes"):
                    answer += "\n\n" + "\n".join(f"- {f}" for f in plan["fixes"])
            except Exception as e:
                answer, result, plan, kind = f"ما قدرت أجاوب على هذا السؤال ({e}). جرّب تصيغه بشكل ثاني.", None, {}, "error"
        msg = {"role": "assistant", "content": answer, "plan": plan,
               "table": result if result is not None and len(result) else None,
               "chart": kind == "aggregate" and plan.get("group_by") is not None and result is not None and len(result) > 1}
        st.session_state["chat"].append(msg)
        st.rerun()

if st.session_state["chat"]:
    if st.button("محادثة جديدة", icon=":material/refresh:"):
        st.session_state["chat"] = []
        st.rerun()
