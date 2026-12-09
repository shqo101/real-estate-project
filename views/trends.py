import plotly.graph_objects as go
import streamlit as st

from common import (CITY_COLORS, DATA_YEAR, chart, kpis, latest_year, load_data, rent_index, sar, section, setup,
                    style)

setup("Market trends", "اتجاهات سوق إيجار الفلل",
      "متوسط إيجار الفلل السنوي من عقود منصة إيجار الموثقة (الهيئة العامة للعقار) من 2019 إلى 2024. "
      "نستخدم هذا المؤشر لتحديث توقعات النموذج المبني على بيانات 2020.")

idx = rent_index()
if idx.empty:
    st.error("ملف المؤشر data/rent_index.csv غير موجود. شغّل tools/build_rent_index.py")
    st.stop()

last = latest_year()
growth = idx[idx["year"].isin([DATA_YEAR, last])].pivot(index="city", columns="year", values="avg_rent")
growth["g"] = growth[last] / growth[DATA_YEAR] - 1
growth = growth.sort_values("g", ascending=False)
deals = idx[idx["year"] == last]["deals"].sum()

kpis([dict(label=f"ارتفاع إيجار الفلل في {c}", value=f"{r['g']:.0%}",
           sub=f"من {sar(r[DATA_YEAR])} ({DATA_YEAR}) إلى {sar(r[last])} ريال ({last})", accent=CITY_COLORS.get(c))
      for c, r in growth.iterrows()])

section("متوسط إيجار الفلل السنوي حسب المدينة", f"العقود الموثقة في منصة إيجار · {deals:,} عقد فلة في {last} وحدها")
fig = go.Figure()
for city, g in idx.groupby("city"):
    fig.add_scatter(x=g["year"], y=g["avg_rent"], name=city, mode="lines+markers",
                    line=dict(color=CITY_COLORS.get(city), width=3), marker=dict(size=8),
                    customdata=g["deals"],
                    hovertemplate=city + " %{x}<br>متوسط الإيجار: %{y:,.0f} ريال<br>عدد العقود: %{customdata:,}<extra></extra>")
fig.add_vline(x=DATA_YEAR, line_dash="dot", line_color="#64748B",
              annotation_text="سنة بيانات النموذج", annotation_position="top")
style(fig, 420)
fig.update_xaxes(dtick=1, title=None)
fig.update_yaxes(title="متوسط الإيجار السنوي (ريال)", tickformat=",.0f")
chart(fig)

c1, c2 = st.columns(2)
with c1:
    section(f"المؤشر ({DATA_YEAR} = 100)", "كل مدينة مقارنة بنفسها، عشان تبان سرعة الارتفاع")
    fig = go.Figure()
    for city, g in idx.groupby("city"):
        b = g.set_index("year")["avg_rent"].get(DATA_YEAR)
        fig.add_scatter(x=g["year"], y=g["avg_rent"] / b * 100, name=city, mode="lines",
                        line=dict(color=CITY_COLORS.get(city), width=2.5),
                        hovertemplate=city + " %{x}: %{y:.0f}<extra></extra>")
    fig.add_hline(y=100, line_color="rgba(128,128,128,.5)")
    style(fig, 340)
    fig.update_xaxes(dtick=1)
    chart(fig)
with c2:
    section("عدد عقود الفلل الموثقة", "نمو استخدام منصة إيجار نفسه")
    fig = go.Figure()
    for city, g in idx.groupby("city"):
        fig.add_bar(x=g["year"], y=g["deals"], name=city, marker_color=CITY_COLORS.get(city))
    style(fig, 340)
    fig.update_layout(barmode="group")
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(tickformat=",.0f")
    chart(fig)

section("مقارنة بيانات النموذج بالمؤشر الرسمي", f"وسيط إعلانات عقار مقابل متوسط عقود إيجار في {DATA_YEAR}")
ads = load_data().groupby("city")["price"].median()
rows = []
for city in growth.index:
    rows.append({"المدينة": city, f"وسيط الإعلانات {DATA_YEAR} (ريال)": int(ads.get(city, 0)),
                 f"متوسط العقود {DATA_YEAR} (ريال)": int(growth.loc[city, DATA_YEAR]),
                 f"متوسط العقود {last} (ريال)": int(growth.loc[city, last]),
                 "معامل التحديث": round(growth.loc[city, last] / growth.loc[city, DATA_YEAR], 3)})
st.dataframe(rows, hide_index=True, use_container_width=True)
st.markdown(
    f"<div class='note'><b>كيف نحدّث التوقع؟</b> النموذج يتعلم من إعلانات {DATA_YEAR} العلاقة بين المواصفات والإيجار "
    f"(أثر الحي والمساحة والمزايا). وبعدها نضرب التوقع في معامل التحديث لمدينته، وهو نسبة ارتفاع متوسط عقود "
    f"الفلل الرسمية من {DATA_YEAR} إلى {last}. الافتراض هنا إن الأسعار ارتفعت بنفس النسبة لكل فلل المدينة. "
    "تقدر توقف التحديث من القائمة الجانبية.<br>المصدر: الهيئة العامة للعقار (مؤشرات الإيجار)، عبر مستودع "
    "civillizard/Saudi-Real-Estate-Data على GitHub.</div>", unsafe_allow_html=True)
