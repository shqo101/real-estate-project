import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import BAD, CITY_COLORS, MUTED, WARN, chart, kpis, load_csv, sar, section, setup, style

setup("Suspicious listings", "كشف الإعلانات المشبوهة",
      "كل إعلان في البيانات له درجة شذوذ من 0 إلى 100، تجمع ثلاث إشارات: السعر مقارنة بتوقع النموذج، وندرة تركيبة "
      "المواصفات (Isolation Forest)، وقواعد منطقية.")

a = load_csv("models/anomalies.csv")
if a.empty:
    st.error("شغّل src/detect.py أولاً (run.bat يشغّله تلقائياً).")
    st.stop()

sus, rev = (a["score"] >= 60).sum(), ((a["score"] >= 30) & (a["score"] < 60)).sum()
kpis([
    dict(label="إعلانات مشبوهة", value=f"{sus}", sub=f"{sus / len(a):.1%} من الإعلانات (درجة 60 فأكثر)", accent=BAD),
    dict(label="تحتاج مراجعة", value=f"{rev}", sub="درجة بين 30 و60", accent=WARN),
    dict(label="طبيعية", value=f"{len(a) - sus - rev:,}", accent="#10B981"),
    dict(label="أعلى درجة", value=f"{a['score'].max():.0f}", sub="من 100", accent="#64748B"),
])

c1, c2 = st.columns([1.3, 1])
with c1:
    section("السعر الفعلي مقابل المتوقع", "النقاط الحمراء والبرتقالية هي الإعلانات المشبوهة واللي تحتاج مراجعة")
    a["الحالة"] = a["score"].map(lambda s: "مشبوه" if s >= 60 else ("مراجعة" if s >= 30 else "طبيعي"))
    fig = px.scatter(a.sort_values("score"), x="expected", y="price", color="الحالة",
                     color_discrete_map={"طبيعي": MUTED, "مراجعة": WARN, "مشبوه": BAD}, opacity=.75,
                     hover_data={"district": True, "area": True, "score": True},
                     labels={"expected": "الإيجار المتوقع من النموذج (ريال)", "price": "الإيجار في الإعلان (ريال)",
                             "district": "الحي", "area": "المساحة", "score": "الدرجة"})
    lim = max(a["price"].max(), a["expected"].max())
    fig.add_scatter(x=[0, lim], y=[0, lim], mode="lines", line=dict(dash="dash", color="#64748B"), name="مطابق",
                    hoverinfo="skip")
    style(fig, 440)
    fig.update_xaxes(tickformat=",.0f")
    fig.update_yaxes(tickformat=",.0f")
    chart(fig)
with c2:
    section("توزيع درجات الشذوذ")
    fig = go.Figure(go.Histogram(x=a["score"], nbinsx=30, marker_color=MUTED))
    fig.add_vrect(x0=30, x1=60, fillcolor="rgba(245,158,11,.12)", line_width=0)
    fig.add_vrect(x0=60, x1=100, fillcolor="rgba(239,68,68,.12)", line_width=0)
    style(fig, 300, legend=False)
    fig.update_xaxes(title="الدرجة", range=[0, 100])
    fig.update_yaxes(title="عدد الإعلانات", type="log")
    chart(fig)
    by_city = a.groupby("city").apply(lambda g: (g["score"] >= 30).mean() * 100, include_groups=False).sort_values()
    fig = go.Figure(go.Bar(x=by_city.values, y=by_city.index, orientation="h",
                           marker_color=[CITY_COLORS.get(c) for c in by_city.index],
                           text=[f"{v:.1f}%" for v in by_city.values], textposition="outside"))
    style(fig, 200, legend=False)
    fig.update_layout(title=dict(text="نسبة الإعلانات اللي تحتاج مراجعة", font_size=13, x=1, xanchor="right"))
    fig.update_xaxes(range=[0, by_city.max() * 1.4])
    chart(fig)

section("أعلى الإعلانات شذوذاً", "مع سبب كل واحد. هذي أمثلة على أخطاء إدخال أو أراضٍ واستراحات مسجلة كفلل")
city = st.selectbox("المدينة", ["كل المدن"] + sorted(a["city"].unique()))
t = a if city == "كل المدن" else a[a["city"] == city]
t = t[t["score"] >= 30].head(40)
st.dataframe(
    t[["score", "city", "district", "area", "bedrooms", "bathrooms", "price", "expected", "reasons"]].rename(columns={
        "score": "الدرجة", "city": "المدينة", "district": "الحي", "area": "المساحة", "bedrooms": "غرف",
        "bathrooms": "دورات مياه", "price": "الإيجار (ريال)", "expected": "المتوقع (ريال)", "reasons": "الأسباب"}),
    hide_index=True, use_container_width=True, height=420,
    column_config={"الدرجة": st.column_config.ProgressColumn(format="%d", min_value=0, max_value=100),
                   "الإيجار (ريال)": st.column_config.NumberColumn(format="localized"),
                   "المتوقع (ريال)": st.column_config.NumberColumn(format="localized"),
                   "الأسباب": st.column_config.TextColumn(width="large")})
st.markdown("<div class='note'>المتوقع هنا محسوب بالتحقق المتقاطع (Out-of-fold)، يعني كل إعلان قيّمه نموذج ما شافه "
            "وقت التدريب، عشان ما يحكم النموذج على بيانات حفظها. الأسعار بقيم 2020 الأصلية.</div>",
            unsafe_allow_html=True)
