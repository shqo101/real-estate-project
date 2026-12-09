import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (ACCENT, CITY_COLORS, MUTED, amenities, chart, kpis, label, load_data, sar, section,
                    setup, style)

setup("District analysis", "تحليل الأحياء",
      "ترتيب الأحياء حسب سعر المتر والإيجار، وملف تفصيلي لأي حي مقارنة بمدينته.")

df = load_data()
c1, c2 = st.columns([1, 1])
city = c1.selectbox("المدينة", sorted(df["city"].unique()), index=sorted(df["city"].unique()).index("الرياض"))
min_n = c2.slider("أقل عدد إعلانات للحي", 3, 30, 8,
                  help="الأحياء اللي إعلاناتها قليلة تعطي أرقام غير موثوقة")

cdf = df[df["city"] == city]
g = (cdf[cdf["district"] != "أخرى"].groupby("district")
     .agg(n=("price", "size"), rent=("price", "median"), ppm=("price_per_m2", "median"), area=("area", "median"))
     .reset_index())
g = g[g["n"] >= min_n].sort_values("ppm", ascending=False)

if g.empty:
    st.info("ما فيه أحياء بعدد إعلانات كافٍ. قلّل الحد الأدنى.")
    st.stop()

city_ppm = cdf["price_per_m2"].median()
section(f"ترتيب أحياء {city} حسب سعر المتر",
        f"الخط المتقطع = وسيط المدينة ({sar(city_ppm)} ريال/م²). {len(g)} حياً تحقق الحد الأدنى.")
gg = g.sort_values("ppm")
colors = [CITY_COLORS.get(city, ACCENT) if v >= city_ppm else MUTED for v in gg["ppm"]]
fig = go.Figure(go.Bar(x=gg["ppm"], y=gg["district"], orientation="h", marker_color=colors,
                       text=[sar(v) for v in gg["ppm"]], textposition="outside",
                       customdata=gg[["n", "rent"]],
                       hovertemplate="%{y}<br>سعر المتر: %{x:,.0f}<br>عدد الفلل: %{customdata[0]}"
                                     "<br>وسيط الإيجار: %{customdata[1]:,.0f}<extra></extra>"))
fig.add_vline(x=city_ppm, line_dash="dash", line_color="#64748B")
style(fig, max(320, 26 * len(gg) + 60), legend=False)
fig.update_xaxes(title="وسيط سعر المتر (ريال/م²)", range=[0, gg["ppm"].max() * 1.15])
chart(fig)

section("الإيجار مقابل حجم السوق", "كل دائرة حي: الموقع حسب الإيجار والمساحة، والحجم حسب عدد الإعلانات")
fig = px.scatter(g, x="area", y="rent", size="n", text="district", size_max=40,
                 color_discrete_sequence=[CITY_COLORS.get(city, ACCENT)],
                 labels={"area": "وسيط المساحة (م²)", "rent": "وسيط الإيجار (ريال)", "n": "عدد الفلل"})
fig.update_traces(textposition="top center", textfont_size=11, marker=dict(opacity=.7))
style(fig, 460, legend=False)
fig.update_yaxes(tickformat=",.0f")
chart(fig)

# ---------------- district profile
section("ملف الحي", "اختر حياً لمقارنته بمدينته")
district = st.selectbox("الحي", g.sort_values("n", ascending=False)["district"].tolist())
d = cdf[cdf["district"] == district]
rank = g.reset_index(drop=True).index[g.reset_index(drop=True)["district"] == district][0] + 1


def delta(a, b):
    return f"{a / b - 1:+.0%} عن المدينة"


kpis([
    dict(label="عدد الفلل", value=f"{len(d)}", sub=f"الترتيب {rank} من {len(g)} في سعر المتر"),
    dict(label="وسيط الإيجار", value=sar(d["price"].median()), unit="ريال", accent="#14B8A6",
         sub=delta(d["price"].median(), cdf["price"].median()),
         sub_class="k-up" if d["price"].median() > cdf["price"].median() else "k-down"),
    dict(label="سعر المتر", value=sar(d["price_per_m2"].median()), unit="ريال/م²", accent="#F59E0B",
         sub=delta(d["price_per_m2"].median(), city_ppm),
         sub_class="k-up" if d["price_per_m2"].median() > city_ppm else "k-down"),
    dict(label="وسيط المساحة", value=sar(d["area"].median()), unit="م²", accent="#A855F7",
         sub=delta(d["area"].median(), cdf["area"].median())),
    dict(label="متوسط العمر", value=f"{d['age'].mean():.1f}", unit="سنة", accent="#64748B"),
])

c1, c2 = st.columns(2)
with c1:
    st.markdown("<div class='note'>توزيع الإيجار: الحي مقابل المدينة</div>", unsafe_allow_html=True)
    fig = go.Figure()
    fig.add_histogram(x=cdf["price"], name=city, marker_color=MUTED, opacity=.55, histnorm="percent", nbinsx=30)
    fig.add_histogram(x=d["price"], name=district, marker_color=CITY_COLORS.get(city, ACCENT), opacity=.85,
                      histnorm="percent", nbinsx=20)
    style(fig, 360)
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(title="الإيجار السنوي (ريال)", tickformat=",.0f")
    fig.update_yaxes(title="% من الفلل")
    chart(fig)
with c2:
    st.markdown("<div class='note'>نسبة الفلل اللي فيها كل ميزة</div>", unsafe_allow_html=True)
    am = [a for a in amenities() if a != "kitchen"]
    share_d = [d[a].mean() * 100 for a in am]
    share_c = [cdf[a].mean() * 100 for a in am]
    names = [label(a) for a in am]
    fig = go.Figure()
    fig.add_bar(y=names, x=share_c, name=city, orientation="h", marker_color=MUTED)
    fig.add_bar(y=names, x=share_d, name=district, orientation="h", marker_color=CITY_COLORS.get(city, ACCENT))
    style(fig, 360)
    fig.update_layout(barmode="group", bargap=.25)
    fig.update_xaxes(title="%", range=[0, 100])
    chart(fig)
