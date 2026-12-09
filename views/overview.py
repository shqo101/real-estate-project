import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (CITY_COLORS, chart, insight, kpis, label, load_data, premium_table, sar,
                    section, setup, style)

setup("Overview", "نظرة عامة على سوق إيجار الفلل",
      "ملخص لأهم مؤشرات السوق في الرياض وجدة والدمام والخبر، مبني على 1,416 إعلان فلة للإيجار السنوي بعد التنظيف.")

df = load_data()
by_city = (df.groupby("city").agg(n=("price", "size"), rent=("price", "median"),
                                   ppm=("price_per_m2", "median"), area=("area", "median"))
           .sort_values("rent", ascending=False))

kpis([
    dict(label="عدد الفلل", value=f"{len(df):,}", sub=f"في {df['city'].nunique()} مدن و{df['district'].nunique()} حياً"),
    dict(label="وسيط الإيجار السنوي", value=sar(df["price"].median()), unit="ريال",
         sub=f"حوالي {sar(df['price'].median() / 12)} ريال شهرياً", accent="#14B8A6"),
    dict(label="وسيط سعر المتر", value=sar(df["price_per_m2"].median()), unit="ريال/م²", accent="#F59E0B"),
    dict(label="وسيط المساحة", value=sar(df["area"].median()), unit="م²", accent="#A855F7"),
    dict(label="نطاق الإيجار الشائع", value=f"{df['price'].quantile(.25) / 1000:.0f} - {df['price'].quantile(.75) / 1000:.0f}", unit="ألف ريال",
         sub="نصف الفلل تقع في هذا النطاق", accent="#64748B"),
])

# ---------------- insights
top_city, low_city = by_city.index[0], by_city.index[-1]
dist = df.groupby(["city", "district"]).agg(n=("price", "size"), ppm=("price_per_m2", "median")).reset_index()
dist = dist[(dist["n"] >= 10) & (dist["district"] != "أخرى")]
top_d = dist.sort_values("ppm", ascending=False).iloc[0]
prem = premium_table(df)
corr = df["area"].corr(df["price"])

c1, c2, c3, c4 = st.columns(4)
with c1:
    insight("أغلى مدينة", f"{top_city}: وسيط {sar(by_city.loc[top_city, 'rent'])} ريال، "
            f"أعلى من {low_city} بنسبة {by_city.loc[top_city, 'rent'] / by_city.loc[low_city, 'rent'] - 1:.0%}")
with c2:
    insight("أغلى حي (سعر المتر)", f"{top_d['district']} في {top_d['city']}: {sar(top_d['ppm'])} ريال/م²")
with c3:
    if not prem.empty:
        p = prem.iloc[0]
        insight("الميزة الأكثر رفعاً للإيجار", f"{p['name']}: الوسيط أعلى بـ {p['premium']:.0%}")
with c4:
    insight("أثر المساحة", f"الارتباط بين المساحة والإيجار {corr:.2f}، وهي أقوى عامل رقمي منفرد")

# ---------------- city comparison
section("مقارنة المدن", "وسيط الإيجار وسعر المتر في كل مدينة")
c1, c2 = st.columns([1.1, 1])
with c1:
    t = by_city.reset_index()
    fig = go.Figure(go.Bar(x=t["city"], y=t["rent"], marker_color=[CITY_COLORS.get(c, "#64748B") for c in t["city"]],
                           text=[sar(v) for v in t["rent"]], textposition="outside",
                           customdata=t[["n", "ppm"]],
                           hovertemplate="%{x}<br>وسيط الإيجار: %{y:,.0f} ريال<br>عدد الفلل: %{customdata[0]}"
                                         "<br>سعر المتر: %{customdata[1]:,.0f}<extra></extra>"))
    style(fig, 360, legend=False)
    fig.update_yaxes(title="وسيط الإيجار السنوي (ريال)", tickformat=",.0f", range=[0, t["rent"].max() * 1.18])
    chart(fig)
with c2:
    fig = px.box(df, x="city", y="price", color="city", color_discrete_map=CITY_COLORS, points=False,
                 category_orders={"city": list(by_city.index)})
    style(fig, 360, legend=False)
    fig.update_yaxes(title="الإيجار السنوي (ريال)", tickformat=",.0f", range=[0, df["price"].quantile(.98)])
    fig.update_xaxes(title=None)
    chart(fig)

c1, c2 = st.columns([1, 1.1])
with c1:
    section("حصة كل مدينة من الإعلانات")
    fig = go.Figure(go.Pie(labels=by_city.index, values=by_city["n"], hole=.6, sort=False,
                           marker=dict(colors=[CITY_COLORS.get(c) for c in by_city.index]),
                           textinfo="label+percent", hovertemplate="%{label}: %{value} فلة<extra></extra>"))
    style(fig, 320, legend=False)
    fig.add_annotation(text=f"<b>{len(df):,}</b><br>فلة", showarrow=False, font_size=16)
    chart(fig)
with c2:
    section("ملخص المدن")
    tbl = by_city.reset_index().rename(columns={"city": "المدينة", "n": "عدد الفلل", "rent": "وسيط الإيجار (ريال)",
                                                "ppm": "سعر المتر (ريال/م²)", "area": "وسيط المساحة (م²)"})
    st.dataframe(tbl, hide_index=True, use_container_width=True, column_config={
        "وسيط الإيجار (ريال)": st.column_config.NumberColumn(format="localized"),
        "سعر المتر (ريال/م²)": st.column_config.NumberColumn(format="localized"),
        "وسيط المساحة (م²)": st.column_config.NumberColumn(format="localized"),
        "عدد الفلل": st.column_config.ProgressColumn(format="%d", min_value=0, max_value=int(by_city["n"].max())),
    })
    st.markdown("<div class='note'>الوسيط (Median) هو القيمة في المنتصف، ويُستخدم بدل المتوسط لأنه لا يتأثر "
                "بالإيجارات المرتفعة جداً.</div>", unsafe_allow_html=True)

section("أكثر الأحياء إعلاناً", "أعلى 12 حياً من حيث عدد الفلل المعروضة")
topn = df[df["district"] != "أخرى"].groupby(["district", "city"]).agg(n=("price", "size"), rent=("price", "median")) \
    .reset_index().nlargest(12, "n").sort_values("n")
fig = px.bar(topn, x="n", y="district", color="city", orientation="h", color_discrete_map=CITY_COLORS,
             custom_data=["rent"], labels={"n": "عدد الفلل", "district": ""})
fig.update_traces(hovertemplate="%{y}<br>عدد الفلل: %{x}<br>وسيط الإيجار: %{customdata[0]:,.0f}<extra></extra>")
style(fig, 420)
chart(fig)
