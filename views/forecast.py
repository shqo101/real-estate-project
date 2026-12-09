import plotly.graph_objects as go
import streamlit as st

from common import CITY_COLORS, chart, kpis, load_csv, sar, section, setup, style

setup("Rent forecast", "توقع الإيجارات 2025-2026",
      "نموذج سلاسل زمنية مبني على متوسط إيجار الفلل الربع سنوي من عقود منصة إيجار (2019-2024)، "
      "يتوقع الثمانية أرباع القادمة مع نطاق ثقة 80%.")

fc = load_csv("models/forecast.csv")
bt = load_csv("models/forecast_backtest.csv")
if fc.empty:
    st.error("شغّل src/forecast.py أولاً (run.bat يشغّله تلقائياً).")
    st.stop()
fc["label"] = fc["year"].astype(str) + " Q" + fc["quarter"].astype(str)
model = fc["model"].iloc[0]

last_actual = fc[fc["kind"] == "actual"].groupby("city").tail(4).groupby("city")["value"].mean()
end = fc[fc["kind"] == "forecast"].groupby("city").tail(1).set_index("city")
kpis([dict(label=f"{c}: نهاية 2026", value=sar(end.loc[c, "value"]), unit="ريال",
           sub=f"تغير {end.loc[c, 'value'] / last_actual[c] - 1:.0%} عن متوسط 2024", accent=CITY_COLORS.get(c))
      for c in end.sort_values("value", ascending=False).index])

city = st.radio("المدينة", list(CITY_COLORS), horizontal=True)
g = fc[fc["city"] == city]
a, f = g[g["kind"] == "actual"], g[g["kind"] == "forecast"]
color = CITY_COLORS[city]

section(f"إيجار الفلل في {city}: الفعلي والمتوقع", f"النموذج: {model} · المنطقة المظللة = نطاق 80%")
g = g.assign(t=g["year"] + (g["quarter"] - 1) / 4)
a, f = g[g["kind"] == "actual"], g[g["kind"] == "forecast"]
bridge = a.tail(1)
fx = list(bridge["t"]) + list(f["t"])
fig = go.Figure()
fig.add_scatter(x=a["t"], y=a["value"], mode="lines+markers", name="الفعلي (عقود إيجار)",
                line=dict(color=color, width=3), marker=dict(size=6), customdata=a["label"],
                hovertemplate="%{customdata}<br>%{y:,.0f} ريال<extra></extra>")
fig.add_scatter(x=fx + fx[::-1], y=list(bridge["value"]) + list(f["hi"]) + list(f["lo"][::-1]) + list(bridge["value"]),
                fill="toself", fillcolor="rgba(59,130,246,.13)", line=dict(width=0), mode="lines", hoverinfo="skip",
                name="نطاق 80%")
fig.add_scatter(x=fx, y=list(bridge["value"]) + list(f["value"]), mode="lines+markers", name="المتوقع",
                line=dict(color=color, width=3, dash="dash"), marker=dict(size=6, symbol="circle-open"),
                customdata=list(bridge["label"]) + list(f["label"]),
                hovertemplate="%{customdata}<br>%{y:,.0f} ريال<extra></extra>")
fig.add_vline(x=float(bridge["t"].iloc[0]) + 0.125, line_dash="dot", line_color="#64748B",
              annotation_text="بداية التوقع", annotation_position="top")
style(fig, 440)
fig.update_yaxes(title="متوسط الإيجار السنوي (ريال)", tickformat=",.0f")
fig.update_xaxes(tickvals=list(range(2019, 2028)), ticktext=[str(y) for y in range(2019, 2028)], title=None)
chart(fig)

c1, c2 = st.columns([1.1, 1])
with c1:
    section("مقارنة النماذج (اختبار على 2024)",
            "دربنا كل نموذج على 2019-2023 وخلّيناه يتوقع 2024 اللي ما شافها، وقسنا نسبة الخطأ. الأقل أفضل")
    pv = bt.pivot(index="model", columns="city", values="MAPE %")
    pv["المتوسط"] = pv.mean(axis=1).round(1)
    pv = pv.sort_values("المتوسط")
    st.dataframe(pv.reset_index().rename(columns={"model": "النموذج"}), hide_index=True, use_container_width=True)
with c2:
    section("ليش هذا النموذج؟")
    st.markdown(f"""
- **Naive:** يفترض إن الإيجار يبقى مثل آخر ربع.
- **Drift:** يكمل بنفس متوسط النمو التاريخي.
- **ETS:** تمهيد أسّي مع اتجاه يتباطأ تدريجياً.
- **ARIMA:** نموذج إحصائي للارتباط بين الأرباع المتتالية.

فاز **{model}** بأقل خطأ متوسط. مع 24 ربعاً فقط، النماذج البسيطة غالباً تتفوق على المعقدة لأنها ما تبالغ في
تفسير التذبذب.
""")

st.markdown(
    "<div class='note'><b>تحقق خارجي:</b> تقارير السوق لعام 2025 (Cavendish Maxwell، النصف الأول 2025) ذكرت ارتفاع "
    "إيجار الفلل في الرياض بنحو 14% سنوياً، وانخفاضاً طفيفاً في جدة بنحو 3%. يعني الرياض قد ترتفع أسرع من توقع النموذج، "
    "وجدة أبطأ. لهذا النطاق مهم أكثر من الرقم الواحد.<br><b>تنبيه:</b> التوقع مبني على الاتجاه التاريخي فقط، ولا يعرف "
    "عن القرارات الحكومية أو المشاريع الجديدة.</div>", unsafe_allow_html=True)
