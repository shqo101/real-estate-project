import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import (price_note, market_factor, adjusting, load_csv, ACCENT, BAD, GOOD, MUTED, amenities, chart, info, label, load_data, predict, sar,
                    section, setup, similar, style, villa_form, can_explain, waterfall_sar, value_text,
                    pdf_button)

setup("Rent estimator", "تقدير الإيجار السنوي",
      f"أدخل مواصفات الفلة ويعطيك نموذج {info().get('best_model', '')} الإيجار المتوقع، مع نطاق السعر، "
      "وقيمة كل ميزة، وفلل مشابهة من السوق.")

with st.container(border=True):
    villa = villa_form("est")

if villa is None and "est_result" not in st.session_state:
    st.markdown("<div class='note'>عبّ المواصفات واضغط الزر.</div>", unsafe_allow_html=True)
    st.stop()
if villa is not None:
    st.session_state["est_result"] = villa
villa = st.session_state["est_result"]

df = load_data()
X = pd.DataFrame([villa])
pred, low, high = (v[0] for v in predict(X))
cdf = df[df["city"] == villa["city"]]
ddf = cdf[cdf["district"] == villa["district"]]

fcast = load_csv("models/forecast.csv")
proj_line = ""
if adjusting() and not fcast.empty:
    cf = fcast[fcast["city"] == villa["city"]]
    base24 = cf[(cf["kind"] == "actual") & (cf["year"] == 2024)]["value"].mean()
    end26 = cf[cf["kind"] == "forecast"].tail(1)
    if len(end26) and base24:
        proj_line = (f"<div class='r-range' style='margin-top:.3rem'>المتوقع نهاية 2026: حوالي "
                     f"{sar(pred * end26['value'].iloc[0] / base24)} ريال (حسب توقع اتجاه السوق)</div>")

c1, c2 = st.columns([1.1, 1])
with c1:
    st.markdown(
        f"<div class='result'><div class='r-label'>الإيجار السنوي المتوقع · {price_note()}</div>"
        f"<div class='r-value'>{sar(pred)} <span style='font-size:1.1rem;font-weight:500'>ريال</span></div>"
        f"<div class='r-range'>النطاق المرجّح: {sar(low)} - {sar(high)} ريال</div>"
        f"{proj_line}"
        f"<div class='r-range' style='margin-top:.6rem;opacity:.7'>شهرياً حوالي {sar(pred / 12)} ريال · "
        f"سعر المتر {sar(pred / villa['area'])} ريال/م²</div></div>", unsafe_allow_html=True)
    st.markdown(f"<div class='note' style='margin-top:.6rem'>النطاق يغطي 80% من أخطاء النموذج في {villa['city']} "
                "(محسوب لكل مدينة لحالها بالتحقق المتقاطع).</div>", unsafe_allow_html=True)
    pdf_button(villa, pred, low, high, key="est_pdf")
with c2:
    ref = ddf if len(ddf) >= 5 else cdf
    ref_name = villa["district"] if len(ddf) >= 5 else villa["city"]
    ref_prices = ref["price"] * market_factor(villa["city"])
    pct = (ref_prices < pred).mean()
    fig = go.Figure()
    fig.add_histogram(x=ref_prices, nbinsx=25, marker_color=MUTED, opacity=.6, name="الفلل في " + ref_name)
    fig.add_vline(x=pred, line_color=ACCENT, line_width=3,
                  annotation_text="توقعك", annotation_position="top")
    style(fig, 250, legend=False)
    fig.update_layout(title=dict(text=f"أغلى من {pct:.0%} من فلل {ref_name}", font_size=14, x=1, xanchor="right"))
    fig.update_xaxes(tickformat=",.0f", title=None)
    fig.update_yaxes(title=None)
    chart(fig)

# ------------------------- SHAP explanation
if can_explain():
    section("ليش هذا السعر؟ تفسير التوقع بـ SHAP",
            "نبدأ من متوسط السوق، وكل عمود يوضح كم رفعت (أخضر) أو نزّلت (أحمر) كل خاصية الإيجار حتى نوصل للتوقع النهائي")
    base, steps = waterfall_sar(villa)
    names = ["متوسط السوق"] + [("خصائص أخرى" if f == "_rest" else f"{label(f)}: {value_text(f, villa)}")
                                for f, _ in steps] + ["التوقع"]
    vals = [base] + [d for _, d in steps] + [0]
    fig = go.Figure(go.Waterfall(
        orientation="v", x=names, y=vals, measure=["absolute"] + ["relative"] * len(steps) + ["total"],
        text=[sar(base)] + [f"{d:+,.0f}" for _, d in steps] + [sar(pred)], textposition="outside",
        increasing=dict(marker_color="rgba(16,185,129,.8)"), decreasing=dict(marker_color="rgba(239,68,68,.8)"),
        totals=dict(marker_color="rgba(100,116,139,.8)"), connector=dict(line=dict(color="rgba(128,128,128,.4)")),
        hovertemplate="%{x}<br>%{y:+,.0f} ريال<extra></extra>"))
    fig.data[0].update(base=0)
    style(fig, 430, legend=False)
    fig.update_yaxes(title="الإيجار السنوي (ريال)", tickformat=",.0f", rangemode="tozero")
    fig.update_xaxes(tickangle=-25)
    chart(fig)
    up = [(f, d) for f, d in steps if d > 0 and f != "_rest"]
    down = [(f, d) for f, d in steps if d < 0 and f != "_rest"]
    msg = []
    if up:
        f, d = max(up, key=lambda x: x[1])
        msg.append(f"أكثر شي رفع السعر: <b>{label(f)}</b> (+{d:,.0f} ريال)")
    if down:
        f, d = min(down, key=lambda x: x[1])
        msg.append(f"أكثر شي نزّله: <b>{label(f)}</b> ({d:,.0f} ريال)")
    st.markdown(f"<div class='note'>{' · '.join(msg)}</div>", unsafe_allow_html=True)

# ------------------------- what-if
section("قيمة كل ميزة لهذي الفلة",
        "كم يتغير الإيجار المتوقع لو أضفت الميزة (أخضر) أو شلتها (أحمر)، مع بقاء باقي المواصفات كما هي. "
        "لو طلعت إضافة ميزة تنزّل السعر، فهذا نمط تعلّمه النموذج من الإعلانات وليس سبباً حقيقياً")
am = [a for a in amenities() if a != "kitchen"]
rows = []
for a in am:
    v = dict(villa)
    v[a] = 1 - villa[a]
    rows.append(v)
alt = predict(pd.DataFrame(rows))[0]
w = pd.DataFrame({"feature": am, "has": [villa[a] for a in am], "new": alt})
w["delta"] = w["new"] - pred
w["name"] = [("إزالة " if h else "إضافة ") + label(f) for f, h in zip(w["feature"], w["has"])]
w = w.reindex(w["delta"].abs().sort_values().index)
fig = go.Figure(go.Bar(x=w["delta"], y=w["name"], orientation="h",
                       marker_color=[GOOD if x > 0 else BAD for x in w["delta"]],
                       text=[f"{x:+,.0f}" for x in w["delta"]], textposition="outside",
                       hovertemplate="%{y}<br>التغيير: %{x:+,.0f} ريال<extra></extra>"))
fig.add_vline(x=0, line_color="rgba(128,128,128,.5)")
style(fig, 70 + 30 * len(w), legend=False)
lim = w["delta"].abs().max() * 1.3
fig.update_xaxes(title="التغيير في الإيجار السنوي (ريال)", range=[-lim, lim], tickformat=",.0f")
chart(fig)

# ------------------------- area sensitivity
section("حساسية الإيجار للمساحة", "الإيجار المتوقع لنفس الفلة لو تغيرت مساحتها")
areas = list(range(200, 801, 25))
rows = [dict(villa, area=a) for a in areas]
p, lo, hi = predict(pd.DataFrame(rows))
fig = go.Figure()
fig.add_scatter(x=areas + areas[::-1], y=list(hi) + list(lo[::-1]), fill="toself", fillcolor="rgba(59,130,246,.12)",
                line=dict(width=0), hoverinfo="skip", name="النطاق")
fig.add_scatter(x=areas, y=p, mode="lines", line=dict(color=ACCENT, width=3), name="المتوقع",
                hovertemplate="%{x} م²: %{y:,.0f} ريال<extra></extra>")
fig.add_scatter(x=[villa["area"]], y=[pred], mode="markers", marker=dict(size=13, color=ACCENT,
                line=dict(width=2, color="white")), name="فلتك")
style(fig, 340)
fig.update_xaxes(title="المساحة (م²)")
fig.update_yaxes(title="الإيجار المتوقع (ريال)", tickformat=",.0f")
chart(fig)

# ------------------------- similar
section("فلل مشابهة من السوق", f"أقرب 8 فلل في {villa['city']} من حيث الحي والمساحة والغرف والعمر")
s = similar(villa)
s = s[["district", "area", "bedrooms", "bathrooms", "age", "price", "price_per_m2"]].rename(columns=label)
st.dataframe(s, hide_index=True, use_container_width=True, column_config={
    label("price"): st.column_config.NumberColumn(format="localized"),
    label("price_per_m2"): st.column_config.NumberColumn(format="localized"),
})
st.markdown(f"<div class='note'>وسيط إيجار الفلل المشابهة: <b>{sar(similar(villa)['price'].median())} ريال</b></div>",
            unsafe_allow_html=True)
