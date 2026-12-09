import plotly.graph_objects as go
import streamlit as st

from common import (CITY_COLORS, ACCENT, amenities, chart, kpis, label, load_data, sar, section, setup,
                    style)

setup("Budget finder", "وش يناسب ميزانيتك؟",
      "حدد ميزانيتك السنوية والمواصفات اللي تحتاجها، ونطلع لك الأحياء والفلل اللي تقدر عليها.")

df = load_data()
with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    budget = c1.number_input("الميزانية السنوية (ريال)", 20000, 500000, 80000, 5000)
    city = c2.selectbox("المدينة", ["كل المدن"] + sorted(df["city"].unique()))
    min_area = c3.number_input("أقل مساحة (م²)", 100, 1500, 250, 10)
    c1, c2 = st.columns([1, 2])
    min_beds = c1.number_input("أقل عدد غرف نوم", 1, 7, 3)
    must = c2.multiselect("مزايا ضرورية", [a for a in amenities() if a != "kitchen"], format_func=label,
                          placeholder="بدون شرط")

pool = df if city == "كل المدن" else df[df["city"] == city]
fit = pool[(pool["price"] <= budget) & (pool["area"] >= min_area) & (pool["bedrooms"] >= min_beds)]
for m in must:
    fit = fit[fit[m] == 1]

base_n = len(pool)
kpis([
    dict(label="فلل ضمن ميزانيتك", value=f"{len(fit):,}", sub=f"{len(fit) / max(base_n, 1):.0%} من الفلل المعروضة"),
    dict(label="الشهري المكافئ", value=sar(budget / 12), unit="ريال", accent="#14B8A6"),
    dict(label="أكبر مساحة متاحة", value=sar(fit["area"].max()) if len(fit) else "-", unit="م²", accent="#A855F7"),
    dict(label="وسيط إيجار المطابقة", value=sar(fit["price"].median()) if len(fit) else "-", unit="ريال",
         accent="#F59E0B"),
])

if fit.empty:
    need = pool[(pool["area"] >= min_area) & (pool["bedrooms"] >= min_beds)]
    for m in must:
        need = need[need[m] == 1]
    if len(need):
        st.warning(f"ما فيه فلل بهذي الشروط ضمن ميزانيتك. أرخص فلة تطابق المواصفات إيجارها "
                   f"{sar(need['price'].min())} ريال، والوسيط {sar(need['price'].median())} ريال.")
    else:
        st.warning("ما فيه فلل بهذي المواصفات أصلاً. خفّف الشروط.")
    st.stop()

section("أفضل الأحياء لميزانيتك", "الأحياء اللي فيها أكثر خيارات ضمن ميزانيتك. مرّر على العمود لتشوف وسيط الإيجار والمساحة")
g = (fit[fit["district"] != "أخرى"].groupby(["district", "city"]).agg(n=("price", "size"), rent=("price", "median"), area=("area", "median"))
     .reset_index().sort_values("n", ascending=False).head(15).sort_values("n"))
fig = go.Figure(go.Bar(x=g["n"], y=g["district"] + " · " + g["city"], orientation="h",
                       marker_color=[CITY_COLORS.get(c, ACCENT) for c in g["city"]],
                       text=g["n"], textposition="outside",
                       customdata=g[["rent", "area"]],
                       hovertemplate="%{y}<br>عدد الخيارات: %{x}<br>وسيط الإيجار: %{customdata[0]:,.0f}"
                                     "<br>وسيط المساحة: %{customdata[1]:,.0f} م²<extra></extra>"))
style(fig, max(300, 30 * len(g) + 60), legend=False)
fig.update_xaxes(title="عدد الفلل المتاحة", range=[0, g["n"].max() * 1.15])
chart(fig)

section("الخيارات المتاحة", "مرتبة من الأكبر مساحة مقابل السعر (أقل سعر للمتر أولاً)")
cols = ["city", "district", "area", "bedrooms", "bathrooms", "age", "price", "price_per_m2"] + must
show = fit.sort_values("price_per_m2")[cols].rename(columns=label)
st.dataframe(show, hide_index=True, use_container_width=True, height=400, column_config={
    label("price"): st.column_config.NumberColumn(format="localized"),
    label("price_per_m2"): st.column_config.NumberColumn(format="localized"),
})
st.download_button("تحميل القائمة (CSV)", fit[cols].to_csv(index=False).encode("utf-8-sig"),
                   "budget_options.csv", "text/csv", icon=":material/download:")
