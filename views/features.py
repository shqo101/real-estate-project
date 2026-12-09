import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (ACCENT, CITY_COLORS, chart, dumbbell, label, load_data, premium_table, sar, section,
                    setup, style)

setup("Feature impact", "أثر المزايا والمواصفات على الإيجار",
      "كم ترفع كل ميزة الإيجار؟ وهل الغرف والعمر والواجهة تفرق؟ مقارنات مباشرة من بيانات السوق.")

df = load_data()
c1, c2 = st.columns(2)
city = c1.selectbox("المدينة", ["كل المدن"] + sorted(df["city"].unique()))
metric = c2.radio("المقياس", ["الإيجار السنوي", "سعر المتر"], horizontal=True,
                  help="سعر المتر يلغي أثر المساحة: يقارن بشكل أعدل لأن الفلل اللي فيها مزايا غالباً أكبر")
d = df if city == "كل المدن" else df[df["city"] == city]
col, unit = ("price", "ريال") if metric == "الإيجار السنوي" else ("price_per_m2", "ريال/م²")

t = premium_table(d, col)
section("فرق الإيجار مع وبدون كل ميزة",
        "النقطة الرمادية = وسيط الفلل بدون الميزة، والزرقاء = مع الميزة. النسبة هي الفرق.")
if t.empty:
    st.info("البيانات غير كافية لهذي المدينة.")
else:
    chart(dumbbell(t, unit))
    st.markdown("<div class='note'>هذي مقارنة وصفية وليست سببية. مثلاً الفلل اللي فيها مسبح غالباً أكبر وأحدث، "
                "فجزء من الفرق يرجع لهذا. اختر «سعر المتر» عشان تلغي أثر المساحة.</div>", unsafe_allow_html=True)

    with st.expander("جدول التفاصيل"):
        tb = t[["name", "without", "with_", "premium", "share", "n_with"]].rename(columns={
            "name": "الميزة", "without": f"بدون ({unit})", "with_": f"مع ({unit})", "premium": "الفرق",
            "share": "نسبة الفلل اللي فيها", "n_with": "عدد الفلل"})
        tb["الفرق"] = (tb["الفرق"] * 100).round(0)
        tb["نسبة الفلل اللي فيها"] = (tb["نسبة الفلل اللي فيها"] * 100).round(0)
        st.dataframe(tb, hide_index=True, use_container_width=True, column_config={
            f"بدون ({unit})": st.column_config.NumberColumn(format="localized"),
            f"مع ({unit})": st.column_config.NumberColumn(format="localized"),
            "الفرق": st.column_config.NumberColumn(format="%+d%%"),
            "نسبة الفلل اللي فيها": st.column_config.ProgressColumn(format="%d%%", min_value=0, max_value=100),
        })

c1, c2 = st.columns(2)
with c1:
    section("العمر والإيجار", "وسيط الإيجار حسب فئة عمر العقار")
    bins = [-1, 0, 2, 5, 10, 100]
    names = ["جديدة", "1-2 سنة", "3-5 سنوات", "6-10 سنوات", "أكثر من 10"]
    d2 = d.assign(age_g=pd.cut(d["age"], bins, labels=names))
    g = d2.groupby("age_g", observed=True).agg(v=(col, "median"), n=(col, "size")).reset_index()
    fig = go.Figure(go.Bar(x=g["age_g"].astype(str), y=g["v"], marker_color=ACCENT,
                           marker_opacity=[1, .85, .7, .55, .4][:len(g)],
                           text=[sar(v, col == "price") for v in g["v"]], textposition="outside",
                           customdata=g["n"], hovertemplate="%{x}<br>%{y:,.0f}<br>عدد الفلل: %{customdata}<extra></extra>"))
    style(fig, 360, legend=False)
    fig.update_yaxes(title=unit, tickformat=",.0f", range=[0, g["v"].max() * 1.2])
    chart(fig)
with c2:
    section("الواجهة والإيجار", "وسيط الإيجار حسب اتجاه واجهة الفلة")
    g = d.groupby("front").agg(v=(col, "median"), n=(col, "size")).reset_index()
    g = g[g["n"] >= 8].sort_values("v")
    fig = go.Figure(go.Bar(x=g["v"], y=g["front"], orientation="h", marker_color="#14B8A6",
                           text=[sar(v, col == "price") for v in g["v"]], textposition="outside",
                           customdata=g["n"], hovertemplate="%{y}<br>%{x:,.0f}<br>عدد الفلل: %{customdata}<extra></extra>"))
    style(fig, 360, legend=False)
    fig.update_xaxes(title=unit, tickformat=",.0f", range=[0, g["v"].max() * 1.2])
    chart(fig)

section("مصفوفة الارتباط", "قوة العلاقة بين المواصفات الرقمية والإيجار (من -1 إلى 1)")
num = ["price", "price_per_m2", "area", "age", "bedrooms", "bathrooms", "livingrooms", "pool", "ac",
       "driver_room", "basement", "elevator"]
corr = d[num].corr().round(2)
names = [label(c) for c in num]
fig = px.imshow(corr.values, x=names, y=names, text_auto=True, zmin=-1, zmax=1,
                color_continuous_scale=["#EF4444", "rgba(128,128,128,.08)", "#3B82F6"], aspect="auto")
style(fig, 520, legend=False)
fig.update_layout(coloraxis_showscale=False)
fig.update_xaxes(tickangle=-40)
chart(fig)
st.markdown("<div class='note'>أعلى ارتباط مع الإيجار للمساحة. عدد غرف النوم ارتباطه ضعيف، يعني الغرف الكثيرة "
            "لا تعني بالضرورة إيجار أعلى.</div>", unsafe_allow_html=True)
