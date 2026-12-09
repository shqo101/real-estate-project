import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import trust_card, price_note, BAD, GOOD, chart, pdf_button, predict, sar, section, setup, similar, style, villa_form
from common import verdict as get_verdict

setup("Deal checker", "تقييم عرض إيجار",
      "لقيت فلة معروضة؟ أدخل السعر المطلوب ومواصفاتها، ونقول لك إذا السعر عادل أو مرتفع أو فرصة.")

with st.container(border=True):
    asked = st.number_input("الإيجار السنوي المطلوب في الإعلان (ريال)", 10000, 1000000, 90000, 5000)
    villa = villa_form("deal", submit_label="قيّم العرض")

if villa is not None:
    st.session_state["deal_result"] = (villa, asked)
if "deal_result" not in st.session_state:
    st.stop()
villa, asked = st.session_state["deal_result"]

pred, low, high = (v[0] for v in predict(pd.DataFrame([villa])))
diff = asked / pred - 1

verdict, cls, msg = get_verdict(asked, pred, low, high)

c1, c2 = st.columns([1, 1.2])
with c1:
    st.markdown(
        f"<div class='result'><div class='r-label'>التقييم · {price_note()}</div>"
        f"<div style='margin:.5rem 0 .8rem'><span class='badge {cls}'>{verdict}</span></div>"
        f"<div class='r-range'>المطلوب: <b>{sar(asked)}</b> ريال</div>"
        f"<div class='r-range'>المتوقع: <b>{sar(pred)}</b> ريال ({sar(low)} - {sar(high)})</div>"
        f"<div class='r-range'>الفرق: <b>{diff:+.0%}</b> ({asked - pred:+,.0f} ريال سنوياً)</div>"
        f"<div class='note' style='margin-top:.8rem'>{msg}</div></div>", unsafe_allow_html=True)
    trust_card(villa, asked)
    st.write("")
    pdf_button(villa, pred, low, high, asked, verdict, key="deal_pdf")
with c2:
    top = max(asked, high) * 1.25
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta", value=asked,
        number=dict(valueformat=",.0f", font_size=38),
        delta=dict(reference=pred, valueformat=",.0f", increasing_color=BAD, decreasing_color=GOOD),
        gauge=dict(axis=dict(range=[0, top], tickformat=",.0f"),
                   bar=dict(color="#64748B", thickness=.25),
                   steps=[dict(range=[0, low], color="rgba(16,185,129,.35)"),
                          dict(range=[low, high], color="rgba(59,130,246,.30)"),
                          dict(range=[high, top], color="rgba(239,68,68,.30)")],
                   threshold=dict(line=dict(color="#3B82F6", width=4), value=pred))))
    style(fig, 300, legend=False)
    fig.update_layout(margin=dict(l=45, r=45, t=30, b=10))
    chart(fig)
    st.markdown("<div class='note'>أخضر: أقل من السوق · أزرق: عادل · أحمر: أعلى من السوق. الخط = الإيجار المتوقع.</div>",
                unsafe_allow_html=True)

section("فلل مشابهة للمقارنة", "استخدمها كحجة في التفاوض")
s = similar(villa)
s = s.assign(diff=(asked / s["price"] - 1) * 100)
st.dataframe(
    s[["district", "area", "bedrooms", "age", "price", "diff"]].rename(columns={
        "district": "الحي", "area": "المساحة (م²)", "bedrooms": "غرف النوم", "age": "العمر",
        "price": "الإيجار (ريال)", "diff": "عرضك مقارنة بها"}),
    hide_index=True, use_container_width=True,
    column_config={"الإيجار (ريال)": st.column_config.NumberColumn(format="localized"),
                   "عرضك مقارنة بها": st.column_config.NumberColumn(format="%+.0f%%")})
cheaper = (s["price"] < asked).sum()
st.markdown(f"<div class='note'>{cheaper} من {len(s)} فلل مشابهة إيجارها أقل من السعر المطلوب.</div>",
            unsafe_allow_html=True)
