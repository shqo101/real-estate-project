import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (ACCENT, CITY_COLORS, amenities, chart, kpis, label, load_data, sar, section,
                    setup, style)

setup("Market explorer", "مستكشف السوق",
      "فلتر الفلل حسب المدينة والحي والمساحة والسعر والمزايا، وشوف التوزيع والعلاقات والبيانات الخام.")

df = load_data()

with st.container(border=True):
    c1, c2, c3 = st.columns([1, 1.4, 1])
    cities = c1.multiselect("المدينة", sorted(df["city"].unique()), placeholder="كل المدن")
    base = df[df["city"].isin(cities)] if cities else df
    districts = c2.multiselect("الحي", sorted(base["district"].unique()), placeholder="كل الأحياء")
    fronts = c3.multiselect("الواجهة", df["front"].value_counts().index.tolist(), placeholder="كل الواجهات")

    c1, c2, c3 = st.columns(3)
    a_min, a_max = int(df["area"].min()), int(df["area"].max())
    area = c1.slider("المساحة (م²)", a_min, min(a_max, 1500), (a_min, min(a_max, 1500)), 10)
    p_max = int(df["price"].max())
    price = c2.slider("الإيجار السنوي (ريال)", 0, p_max, (0, p_max), 5000, format="%d")
    beds = c3.slider("غرف النوم", int(df["bedrooms"].min()), int(df["bedrooms"].max()),
                     (int(df["bedrooms"].min()), int(df["bedrooms"].max())))
    must = st.multiselect("مزايا لازم تكون موجودة", [a for a in amenities() if a != "kitchen"],
                          format_func=label, placeholder="بدون شرط")

f = base.copy()
if districts:
    f = f[f["district"].isin(districts)]
if fronts:
    f = f[f["front"].isin(fronts)]
f = f[f["area"].between(*area) & f["price"].between(*price) & f["bedrooms"].between(*beds)]
for m in must:
    f = f[f[m] == 1]

if f.empty:
    st.warning("ما فيه فلل تطابق هذي الشروط. جرّب توسّع الفلاتر.")
    st.stop()

share = len(f) / len(df)
kpis([
    dict(label="الفلل المطابقة", value=f"{len(f):,}", sub=f"{share:.0%} من السوق"),
    dict(label="وسيط الإيجار", value=sar(f["price"].median()), unit="ريال", accent="#14B8A6",
         sub=f"{f['price'].median() / df['price'].median() - 1:+.0%} مقارنة بالسوق كامل",
         sub_class="k-up" if f["price"].median() > df["price"].median() else "k-down"),
    dict(label="وسيط سعر المتر", value=sar(f["price_per_m2"].median()), unit="ريال/م²", accent="#F59E0B"),
    dict(label="وسيط المساحة", value=sar(f["area"].median()), unit="م²", accent="#A855F7"),
    dict(label="أرخص / أغلى", value=f"{sar(f['price'].min(), True)} / {sar(f['price'].max(), True)}",
         accent="#64748B"),
])

t1, t2, t3, t4 = st.tabs(["توزيع الإيجارات", "المساحة والإيجار", "حسب عدد الغرف", "البيانات"])

with t1:
    fig = px.histogram(f, x="price", nbins=40, color="city" if f["city"].nunique() > 1 else None,
                       color_discrete_map=CITY_COLORS, barmode="overlay", opacity=.75,
                       labels={"price": "الإيجار السنوي (ريال)", "city": "المدينة"})
    med = f["price"].median()
    fig.add_vline(x=med, line_dash="dash", line_color=ACCENT,
                  annotation_text=f"الوسيط {sar(med)}", annotation_position="top")
    style(fig, 420)
    fig.update_yaxes(title="عدد الفلل")
    fig.update_xaxes(tickformat=",.0f")
    chart(fig)

with t2:
    fig = px.scatter(f, x="area", y="price", color="city", color_discrete_map=CITY_COLORS, opacity=.6,
                     hover_data={"district": True, "bedrooms": True, "age": True},
                     labels={"area": "المساحة (م²)", "price": "الإيجار السنوي (ريال)", "city": "المدينة",
                             "district": "الحي", "bedrooms": "غرف النوم", "age": "العمر"})
    if len(f) > 5:
        k, b = np.polyfit(f["area"], f["price"], 1)
        xs = np.linspace(f["area"].min(), f["area"].max(), 50)
        fig.add_trace(go.Scatter(x=xs, y=k * xs + b, mode="lines", name="خط الاتجاه",
                                 line=dict(color="#64748B", dash="dash", width=2)))
        st.markdown(f"<div class='note'>كل 100 م² إضافية ترفع الإيجار بحوالي <b>{sar(k * 100)} ريال</b> "
                    f"سنوياً في الفلل المختارة (خط اتجاه خطي).</div>", unsafe_allow_html=True)
    style(fig, 460)
    fig.update_yaxes(tickformat=",.0f")
    chart(fig)

with t3:
    g = f.groupby("bedrooms").agg(n=("price", "size"), rent=("price", "median"), area=("area", "median")).reset_index()
    fig = go.Figure()
    fig.add_bar(x=g["bedrooms"], y=g["rent"], marker_color=ACCENT, name="وسيط الإيجار",
                text=[sar(v, True) for v in g["rent"]], textposition="outside",
                customdata=g[["n", "area"]],
                hovertemplate="%{x} غرف<br>وسيط الإيجار: %{y:,.0f}<br>عدد الفلل: %{customdata[0]}"
                              "<br>وسيط المساحة: %{customdata[1]:,.0f} م²<extra></extra>")
    style(fig, 400, legend=False)
    fig.update_xaxes(title="عدد غرف النوم", dtick=1)
    fig.update_yaxes(title="وسيط الإيجار (ريال)", tickformat=",.0f", range=[0, g["rent"].max() * 1.2])
    chart(fig)

with t4:
    show = f.drop(columns=["kitchen", "lat", "lon"], errors="ignore").rename(columns=label)
    st.dataframe(show, hide_index=True, use_container_width=True, height=440)
    st.download_button("تحميل البيانات المفلترة (CSV)", f.to_csv(index=False).encode("utf-8-sig"),
                       "filtered_villas.csv", "text/csv", icon=":material/download:")
