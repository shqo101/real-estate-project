import re

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (ACCENT, BAD, CITY_COLORS, GOOD, chart, kpis, load_csv, load_data, market_factor, predict, sar,
                    section, setup, style, villa_form)

setup("Investment", "الاستثمار: العائد الإيجاري وقرار الشراء",
      "نربط الإيجار (عقود إيجار وبيانات الإعلانات) بأسعار بيع الفلل الفعلية (مؤشرات البيع من الهيئة العامة للعقار "
      "2024-2026) لنحسب العائد الإيجاري لكل مدينة وحي، ونساعدك تقرر: تشتري ولا تستأجر؟")

cs = load_csv("data/villa_sales_city.csv")
dsales = load_csv("data/villa_sales_district.csv")
if cs.empty:
    st.error("ملفات البيع غير موجودة (data/villa_sales_*.csv).")
    st.stop()
df = load_data()


def key(s):
    return re.sub("[أإآ]", "ا", str(s)).replace("ة", "ه").replace("حي ", "").strip()


# rent per m2 today = data-year median x official rent growth
rent_ppm = {c: g["price_per_m2"].median() * market_factor(c) for c, g in df.groupby("city")}
sale_ppm = cs.groupby("city")["ppm"].median()
sale_val = cs.groupby("city")["avg_value"].median()
yld = {c: rent_ppm[c] / sale_ppm[c] for c in sale_ppm.index if c in rent_ppm}

kpis([dict(label=f"العائد الإيجاري في {c}", value=f"{y:.1%}", sub=f"استرداد القيمة خلال {1 / y:.0f} سنة تقريباً",
           accent=CITY_COLORS.get(c)) for c, y in sorted(yld.items(), key=lambda x: -x[1])])
st.markdown("<div class='note'>العائد الإجمالي = إيجار المتر السنوي ÷ سعر شراء المتر، قبل الصيانة والرسوم والشغور. "
            "العائد الصافي عادة أقل بنقطة إلى نقطتين.</div>", unsafe_allow_html=True)

c1, c2 = st.columns(2)
with c1:
    section("سعر بيع متر الفلل", "مؤشرات البيع الربعية من الهيئة العامة للعقار")
    cs["t"] = cs["year"] + (cs["quarter"] - 1) / 4
    fig = go.Figure()
    for c, g in cs.groupby("city"):
        fig.add_scatter(x=g["t"], y=g["ppm"], name=c, mode="lines+markers", line=dict(color=CITY_COLORS.get(c), width=2.5),
                        customdata=g[["year", "quarter", "deals"]],
                        hovertemplate=c + " %{customdata[0]} Q%{customdata[1]}<br>%{y:,.0f} ريال/م²"
                                          "<br>%{customdata[2]:,} صفقة<extra></extra>")
    style(fig, 340)
    fig.update_xaxes(tickvals=[2024, 2025, 2026], ticktext=["2024", "2025", "2026"])
    fig.update_yaxes(title="ريال/م²", tickformat=",.0f")
    chart(fig)
with c2:
    section("متوسط سعر الفلة مقابل الإيجار السنوي", "كم سنة إيجار تعادل سعر فلة؟")
    idx = load_csv("data/rent_index.csv")
    r24 = idx[idx["year"] == idx["year"].max()].set_index("city")["avg_rent"]
    t = pd.DataFrame({"city": sale_val.index, "value": sale_val.values,
                      "rent": [r24.get(c, np.nan) for c in sale_val.index]})
    t["years"] = t["value"] / t["rent"]
    t = t.sort_values("years")
    fig = go.Figure(go.Bar(x=t["years"], y=t["city"], orientation="h",
                           marker_color=[CITY_COLORS.get(c) for c in t["city"]],
                           text=[f"{y:.0f} سنة" for y in t["years"]], textposition="outside",
                           customdata=t[["value", "rent"]],
                           hovertemplate="%{y}<br>سعر الفلة: %{customdata[0]:,.0f}<br>الإيجار السنوي: "
                                         "%{customdata[1]:,.0f}<extra></extra>"))
    style(fig, 340, legend=False)
    fig.update_xaxes(title="سنوات الإيجار = سعر الفلة", range=[0, t["years"].max() * 1.25])
    chart(fig)

# ---------------- district yields
section("العائد الإيجاري حسب الحي", "إيجار المتر (من الإعلانات، محدّث لـ 2024) ÷ سعر بيع المتر (صفقات 2024-2026)")
c1, c2 = st.columns([1, 1])
city = c1.selectbox("المدينة", list(CITY_COLORS))
min_deals = c2.slider("أقل عدد صفقات بيع في الحي", 10, 200, 30)
rd = (df[(df["city"] == city) & (df["district"] != "أخرى")].groupby("district")
      .agg(n=("price", "size"), rppm=("price_per_m2", "median")).reset_index())
rd = rd[rd["n"] >= 5]
rd["rppm"] = rd["rppm"] * market_factor(city)
rd["k"] = rd["district"].map(key)
sd = dsales[dsales["city"] == city].assign(k=lambda x: x["district"].map(key))
m = rd.merge(sd[["k", "deals", "ppm", "avg_value"]], on="k")
m = m[m["deals"] >= min_deals]
m["yield"] = m["rppm"] / m["ppm"]
if m.empty:
    st.info("ما فيه أحياء كافية بهذا الشرط. قلّل الحد الأدنى.")
else:
    m = m.sort_values("yield")
    cy = yld.get(city, m["yield"].median())
    fig = go.Figure(go.Bar(x=m["yield"] * 100, y=m["district"], orientation="h",
                           marker_color=[GOOD if v >= cy else "#94A3B8" for v in m["yield"]],
                           text=[f"{v:.1%}" for v in m["yield"]], textposition="outside",
                           customdata=m[["rppm", "ppm", "deals", "n"]],
                           hovertemplate="%{y}<br>العائد: %{x:.1f}%<br>إيجار المتر: %{customdata[0]:,.0f}"
                                         "<br>سعر بيع المتر: %{customdata[1]:,.0f}<br>صفقات البيع: %{customdata[2]:,}"
                                         "<br>إعلانات الإيجار: %{customdata[3]}<extra></extra>"))
    fig.add_vline(x=cy * 100, line_dash="dash", line_color="#64748B",
                  annotation_text=f"متوسط {city} {cy:.1%}", annotation_position="top")
    style(fig, max(300, 28 * len(m) + 70), legend=False)
    fig.update_xaxes(title="العائد الإيجاري الإجمالي %", range=[0, m["yield"].max() * 118])
    chart(fig)
    st.markdown("<div class='note'>الأخضر: عائد أعلى من متوسط المدينة. الأحياء الأغلى (مثل النرجس والعارض في الرياض) "
                "غالباً عائدها أقل، لأن سعر الشراء يرتفع أسرع من الإيجار. المستثمر يبحث عن العائد، والساكن عن الحي.</div>",
                unsafe_allow_html=True)

# ---------------- buy or rent calculator
section("اشتري ولا أستأجر؟", "أدخل مواصفات الفلة وبيانات التمويل، ونقارن تكلفة الخيارين")
with st.container(border=True):
    villa = villa_form("inv", with_submit=False)
    c1, c2, c3, c4 = st.columns(4)
    down = c1.slider("الدفعة الأولى %", 0, 50, 10)
    rate = c2.slider("نسبة التمويل السنوية %", 2.0, 9.0, 5.5, 0.1)
    years = c3.slider("مدة التمويل (سنة)", 5, 30, 25)
    growth = c4.slider("نمو الإيجار السنوي المتوقع %", 0.0, 8.0, 3.0, 0.5)

rent = predict(pd.DataFrame([villa]))[0][0]
sk = key(villa["district"])
srow = dsales[(dsales["city"] == villa["city"]) & (dsales["district"].map(key) == sk) & (dsales["deals"] >= 10)]
ppm_buy = float(srow["ppm"].iloc[0]) if len(srow) else float(sale_ppm.get(villa["city"], np.nan))
price = villa["area"] * ppm_buy
loan = price * (1 - down / 100)
r = rate / 100 / 12
n = years * 12
monthly = loan * r / (1 - (1 + r) ** -n) if r else loan / n

kpis([
    dict(label="سعر الشراء التقديري", value=sar(price), unit="ريال",
         sub=f"{villa['area']} م² × {sar(ppm_buy)} ريال/م² ({'سعر الحي' if len(srow) else 'متوسط المدينة'})"),
    dict(label="الإيجار السنوي المتوقع", value=sar(rent), unit="ريال", sub=f"شهرياً {sar(rent / 12)}", accent="#14B8A6"),
    dict(label="القسط الشهري للتمويل", value=sar(monthly), unit="ريال",
         sub=f"دفعة أولى {sar(price * down / 100)} ريال", accent="#F59E0B"),
    dict(label="العائد الإيجاري لهذي الفلة", value=f"{rent / price:.1%}", sub=f"استرداد خلال {price / rent:.0f} سنة",
         accent="#A855F7"),
])

yrs = np.arange(1, years + 1)
rent_cum = np.cumsum(rent * (1 + growth / 100) ** (yrs - 1))
buy_cum = price * down / 100 + monthly * 12 * yrs
fig = go.Figure()
fig.add_scatter(x=yrs, y=rent_cum, name="الإيجار (تراكمي)", line=dict(color=ACCENT, width=3),
                hovertemplate="سنة %{x}: %{y:,.0f} ريال<extra></extra>")
fig.add_scatter(x=yrs, y=buy_cum, name="الشراء بالتمويل (تراكمي)", line=dict(color=BAD, width=3),
                hovertemplate="سنة %{x}: %{y:,.0f} ريال<extra></extra>")
cross = next((int(y) for y, a, b in zip(yrs, rent_cum, buy_cum) if a >= b), None)
style(fig, 360)
fig.update_xaxes(title="السنوات")
fig.update_yaxes(title="إجمالي المدفوع (ريال)", tickformat=",.0f")
chart(fig)
msg = (f"الإيجار يتجاوز تكلفة الشراء التراكمية بعد <b>{cross} سنة</b>." if cross else
       "خلال مدة التمويل يبقى الإيجار أقل من مجموع ما تدفعه للشراء.")
st.markdown(f"<div class='note'>{msg} وبعد آخر قسط تصير الفلة ملكك (قيمتها اليوم {sar(price)} ريال)، بينما المستأجر "
            "ما يملك شي. الحساب مبسّط: ما يشمل الصيانة ولا ضريبة التصرفات ولا تغير قيمة العقار.</div>",
            unsafe_allow_html=True)
