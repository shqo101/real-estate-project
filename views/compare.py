import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import price_note, ACCENT, amenities, chart, label, predict, sar, section, setup, style, villa_form

setup("Compare villas", "مقارنة فلتين",
      "تحتار بين فلتين؟ أدخل مواصفات كل وحدة وشوف الإيجار المتوقع والفرق بينهم والقيمة مقابل السعر.")

TEAL = "#14B8A6"
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.markdown(f"<div style='font-weight:650;color:{ACCENT}'>الفلة (أ)</div>", unsafe_allow_html=True)
        a = villa_form("cmpA", with_submit=False, amen_cols=3)
        price_a = st.number_input("الإيجار المطلوب (ريال، اختياري)", 0, 1000000, 0, 5000, key="pa")
with c2:
    with st.container(border=True):
        st.markdown(f"<div style='font-weight:650;color:{TEAL}'>الفلة (ب)</div>", unsafe_allow_html=True)
        b = villa_form("cmpB", with_submit=False, amen_cols=3,
                       defaults=dict(city="الرياض", district="حي الملقا", area=450, age=1, bedrooms=5,
                                     bathrooms=5, livingrooms=2, kitchen=1, ac=1, pool=1, driver_room=1))
        price_b = st.number_input("الإيجار المطلوب (ريال، اختياري)", 0, 1000000, 0, 5000, key="pb")

p, lo, hi = predict(pd.DataFrame([a, b]))

section("النتيجة", price_note())
cols = st.columns(2)
for i, (name, color, asked) in enumerate([("الفلة (أ)", ACCENT, price_a), ("الفلة (ب)", TEAL, price_b)]):
    v = [a, b][i]
    extra = ""
    if asked:
        d = asked / p[i] - 1
        word = "أعلى" if d > 0 else "أقل"
        extra = f"<div class='r-range'>المطلوب {sar(asked)} ريال، {word} من المتوقع بـ {abs(d):.0%}</div>"
    cols[i].markdown(
        f"<div class='result' style='border-color:{color}'><div class='r-label'>{name} · {v['district']}، {v['city']}</div>"
        f"<div class='r-value' style='font-size:2rem'>{sar(p[i])} <span style='font-size:1rem'>ريال</span></div>"
        f"<div class='r-range'>النطاق: {sar(lo[i])} - {sar(hi[i])}</div>"
        f"<div class='r-range'>سعر المتر المتوقع: {sar(p[i] / v['area'])} ريال/م²</div>{extra}</div>",
        unsafe_allow_html=True)

diff = p[0] - p[1]
if abs(diff) < 500:
    msg = "الفلتين إيجارهم المتوقع متقارب جداً."
else:
    better = "أ" if p[0] / a["area"] < p[1] / b["area"] else "ب"
    msg = (f"الفلة ({'ب' if diff > 0 else 'أ'}) أرخص بـ <b>{abs(diff):,.0f} ريال</b> سنوياً، "
           f"والفلة ({better}) تعطيك مساحة أكثر مقابل كل ريال.")
st.markdown(f"<div class='note' style='margin-top:.8rem'>{msg}</div>", unsafe_allow_html=True)

section("مقارنة المواصفات")
specs = ["area", "age", "bedrooms", "bathrooms", "livingrooms"]
fig = go.Figure()
fig.add_bar(x=[label(s) for s in specs], y=[a[s] / max(a[s], b[s], 1) * 100 for s in specs], name="الفلة (أ)",
            marker_color=ACCENT, text=[a[s] for s in specs], textposition="outside")
fig.add_bar(x=[label(s) for s in specs], y=[b[s] / max(a[s], b[s], 1) * 100 for s in specs], name="الفلة (ب)",
            marker_color=TEAL, text=[b[s] for s in specs], textposition="outside")
style(fig, 340)
fig.update_layout(barmode="group")
fig.update_yaxes(visible=False, range=[0, 125])
chart(fig)

am = [x for x in amenities() if x != "kitchen"]
rows = [{"الميزة": label(x), "الفلة (أ)": "نعم" if a[x] else "-", "الفلة (ب)": "نعم" if b[x] else "-"}
        for x in am if a[x] or b[x]]
if rows:
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
