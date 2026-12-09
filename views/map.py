import plotly.express as px
import streamlit as st

from common import chart, kpis, load_data, load_json, sar, section, setup

setup("District map", "خريطة الأحياء",
      "حدود الأحياء الحقيقية ملوّنة حسب سعر المتر أو الإيجار. مرّر على أي حي لتشوف تفاصيله.")

df = load_data()
geo = load_json("data/districts_geo.json")
if not geo:
    st.error("ملف الخريطة data/districts_geo.json غير موجود.")
    st.stop()

CENTERS = {"الرياض": (24.76, 46.67, 9.6), "جدة": (21.60, 39.17, 10), "الدمام": (26.40, 50.07, 10.5),
           "الخبر": (26.27, 50.19, 11)}
METRICS = {"سعر المتر (ريال/م²)": "ppm", "وسيط الإيجار (ريال)": "rent", "عدد الإعلانات": "n"}

c1, c2, c3, c4 = st.columns([1, 1.3, 1, .9])
city = c1.selectbox("المدينة", list(CENTERS))
metric_name = c2.radio("التلوين حسب", list(METRICS), horizontal=True)
base = c4.radio("خلفية الخريطة", ["شوارع", "بدون"], horizontal=True,
                help="«بدون» تعرض حدود الأحياء فقط، وتنفع إذا الإنترنت ضعيف")
min_n = c3.slider("أقل عدد إعلانات", 1, 15, 3, help="الأحياء الأقل من هذا العدد تظهر بدون لون")
metric = METRICS[metric_name]

g = (df[(df["city"] == city) & (df["district"] != "أخرى")].groupby("district")
     .agg(n=("price", "size"), rent=("price", "median"), ppm=("price_per_m2", "median"), area=("area", "median"))
     .reset_index())
g = g[g["n"] >= min_n]
g["id"] = city + "|" + g["district"]
on_map = {f["id"] for f in geo["features"]}
g = g[g["id"].isin(on_map)]

if g.empty:
    st.info("ما فيه أحياء تحقق الشرط. قلّل الحد الأدنى.")
    st.stop()

kpis([
    dict(label="أحياء على الخريطة", value=f"{len(g)}", sub=f"تغطي {g['n'].sum():,} فلة"),
    dict(label="أغلى حي (سعر المتر)", value=g.loc[g["ppm"].idxmax(), "district"].replace("حي ", ""),
         sub=f"{sar(g['ppm'].max())} ريال/م²", accent="#EF4444"),
    dict(label="أرخص حي (سعر المتر)", value=g.loc[g["ppm"].idxmin(), "district"].replace("حي ", ""),
         sub=f"{sar(g['ppm'].min())} ريال/م²", accent="#10B981"),
    dict(label="الفرق بين الأغلى والأرخص", value=f"{g['ppm'].max() / g['ppm'].min():.1f}x", accent="#F59E0B"),
])

dark = getattr(st.context, "theme", None) is not None and st.context.theme.type == "dark"
lat, lon, zoom = CENTERS[city]
scale = ["#DBEAFE", "#93C5FD", "#3B82F6", "#1D4ED8", "#1E3A8A"] if not dark else \
        ["#1E3A8A", "#1D4ED8", "#3B82F6", "#93C5FD", "#DBEAFE"]
style_name = ("carto-darkmatter" if dark else "carto-positron") if base == "شوارع" else "white-bg"
fig = px.choropleth_map(
    g, geojson=geo, locations="id", color=metric, color_continuous_scale=scale, map_style=style_name,
    center={"lat": lat, "lon": lon}, zoom=zoom, opacity=.72 if base == "شوارع" else .95,
    hover_name="district", custom_data=["n", "rent", "ppm", "area"])
fig.update_traces(marker_line_width=1, marker_line_color="rgba(255,255,255,.6)",
                  hovertemplate="<b>%{hovertext}</b><br>عدد الفلل: %{customdata[0]}"
                                "<br>وسيط الإيجار: %{customdata[1]:,.0f} ريال"
                                "<br>سعر المتر: %{customdata[2]:,.0f} ريال/م²"
                                "<br>وسيط المساحة: %{customdata[3]:,.0f} م²<extra></extra>")
fig.update_layout(height=620, margin=dict(l=0, r=0, t=0, b=0),
                  coloraxis_colorbar=dict(title=metric_name.split(" (")[0], thickness=12, len=.6,
                                          tickformat=",.0f"))
chart(fig)
st.markdown("<div class='note'>حدود الأحياء من مشروع Saudi-Arabia-Regions-Cities-and-Districts المفتوح على GitHub. "
            "الأحياء الرمادية أو غير الظاهرة ليس لها إعلانات كافية في البيانات.</div>", unsafe_allow_html=True)

section("ترتيب الأحياء الظاهرة على الخريطة")
t = g.sort_values(metric, ascending=False)[["district", "n", "rent", "ppm", "area"]].rename(columns={
    "district": "الحي", "n": "عدد الفلل", "rent": "وسيط الإيجار (ريال)", "ppm": "سعر المتر (ريال/م²)",
    "area": "وسيط المساحة (م²)"})
st.dataframe(t, hide_index=True, use_container_width=True, column_config={
    "وسيط الإيجار (ريال)": st.column_config.NumberColumn(format="localized"),
    "سعر المتر (ريال/م²)": st.column_config.NumberColumn(format="localized"),
    "وسيط المساحة (م²)": st.column_config.NumberColumn(format="localized"),
})
