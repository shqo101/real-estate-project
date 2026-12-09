import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (ACCENT, CITY_COLORS, MUTED, can_explain, chart, explain, info, kpis, label, load_csv, sar,
                    section, setup, style)

meta = info()
setup("Model performance", "أداء النموذج",
      "كيف قارنّا النماذج، ودقة النموذج المختار على بيانات ما شافها أثناء التدريب، ووش أكثر شي يعتمد عليه.")

m = load_csv("models/metrics.csv")
tp = load_csv("models/test_predictions.csv")
fi = load_csv("models/feature_importance.csv")
best = m.iloc[0]

kpis([
    dict(label="النموذج المختار", value=meta["best_model"], sub="أقل متوسط خطأ على بيانات الاختبار"),
    dict(label="متوسط الخطأ (MAE)", value=sar(best["MAE (SAR)"]), unit="ريال", accent="#14B8A6",
         sub="الفرق المتوسط بين المتوقع والفعلي"),
    dict(label="نسبة الخطأ (MAPE)", value=f"{best['MAPE %']}", unit="%", accent="#F59E0B"),
    dict(label="معامل التحديد R²", value=f"{best['R2']:.2f}", accent="#A855F7",
         sub=f"يفسر {best['R2']:.0%} من تباين الإيجار"),
    dict(label="فلل التدريب", value=f"{meta['n_train']:,}", accent="#64748B",
         sub=f"و{meta['n_test']:,} فلة للاختبار (80% / 20%)"),
])

section("مقارنة النماذج الثلاثة",
        "كل نموذج ضُبطت معاملاته بالبحث العشوائي (Randomized Search) مع تحقق متقاطع 5 طيات (5-Fold CV)")
c1, c2 = st.columns([1, 1.15])
with c1:
    mm = m.sort_values("MAE (SAR)", ascending=False)
    fig = go.Figure(go.Bar(x=mm["MAE (SAR)"], y=mm["model"], orientation="h",
                           marker_color=[ACCENT if x == meta["best_model"] else MUTED for x in mm["model"]],
                           text=[sar(v) for v in mm["MAE (SAR)"]], textposition="outside"))
    style(fig, 260, legend=False)
    fig.update_xaxes(title="متوسط الخطأ المطلق (ريال) - الأقل أفضل", range=[0, mm["MAE (SAR)"].max() * 1.2])
    chart(fig)
with c2:
    show = m[["model", "MAE (SAR)", "MAPE %", "R2", "CV log-MAE", "CV std"]].rename(columns={
        "model": "النموذج", "MAE (SAR)": "MAE (ريال)", "CV log-MAE": "CV خطأ", "CV std": "CV انحراف"})
    st.dataframe(show, hide_index=True, use_container_width=True, column_config={
        "MAE (ريال)": st.column_config.NumberColumn(format="localized")})
    with st.expander("أفضل المعاملات لكل نموذج"):
        for _, r in m.iterrows():
            st.markdown(f"**{r['model']}**")
            st.json(json.loads(r["best_params"]), expanded=True)

abl = load_csv("models/ablation.csv")
if not abl.empty:
    section("أثر كل تحسين على الدقة (Ablation Study)",
            "نفس النموذج ونفس بيانات الاختبار، ونضيف تحسيناً واحداً في كل خطوة لنقيس قيمته وحده")
    c1, c2 = st.columns([1.3, 1])
    with c1:
        fig = go.Figure()
        fig.add_bar(x=abl["step"], y=abl["R2"], marker_color=[MUTED] + [ACCENT] * (len(abl) - 1),
                    marker_opacity=[1] + [0.55 + 0.45 * i / max(len(abl) - 2, 1) for i in range(len(abl) - 1)],
                    text=[f"{v:.3f}" for v in abl["R2"]], textposition="outside",
                    hovertemplate="%{x}<br>R²: %{y:.3f}<extra></extra>")
        style(fig, 340, legend=False)
        fig.update_yaxes(title="R² (الأعلى أفضل)", range=[0, max(abl["R2"]) * 1.2])
        chart(fig)
    with c2:
        first, last = abl.iloc[0], abl.iloc[-1]
        kpis([
            dict(label=f"R² ارتفع من {first['R2']:.2f}", value=f"{last['R2']:.2f}",
                 sub=f"تحسن نسبي {(last['R2'] - first['R2']) / first['R2']:.0%}", accent="#10B981"),
            dict(label=f"نسبة الخطأ نزلت من {first['MAPE %']}%", value=f"{last['MAPE %']}%",
                 sub=f"وانخفض متوسط الخطأ {first['MAE (SAR)'] - last['MAE (SAR)']:,.0f} ريال", accent="#14B8A6"),
        ])
        st.markdown("<div class='note'><b>الموقع الجغرافي</b>: خط الطول والعرض لمركز الحي، فيفهم النموذج إن الأحياء "
                    "المتجاورة أسعارها متقاربة. <b>نص الإعلان</b>: 6 صفات مستخرجة بمعالجة اللغة (جديدة، ماستر، زاوية، "
                    "مجددة، فاخرة، ملحق). <b>قيود المزايا</b>: النموذج ممنوع يخلّي ميزة مثل المسبح تنزّل السعر.</div>",
                    unsafe_allow_html=True)
    show = abl[["step", "n_features", "MAE (SAR)", "MAPE %", "R2", "CV log-MAE"]].rename(columns={
        "step": "الخطوة", "n_features": "عدد المتغيرات", "MAE (SAR)": "MAE (ريال)", "CV log-MAE": "CV خطأ"})
    st.dataframe(show, hide_index=True, use_container_width=True,
                 column_config={"MAE (ريال)": st.column_config.NumberColumn(format="localized")})

cov = meta.get("coverage_test")
if cov:
    section("هل نطاق السعر صادق؟ (Conformal Prediction)",
            "النطاق محسوب بطريقة Split-Conformal اللي تضمن رياضياً تغطية 80% تقريباً. هنا نختبرها على فلل الاختبار: "
            "كم نسبة الأسعار الحقيقية اللي وقعت داخل النطاق؟")
    cv_t = pd.DataFrame({"city": list(cov), "cov": [v * 100 for v in cov.values()]})
    fig = go.Figure(go.Bar(x=cv_t["city"], y=cv_t["cov"],
                           marker_color=[CITY_COLORS.get(c, "#64748B") for c in cv_t["city"]],
                           text=[f"{v:.0f}%" for v in cv_t["cov"]], textposition="outside"))
    fig.add_hline(y=80, line_dash="dash", line_color="#64748B", annotation_text="الهدف 80%",
                  annotation_position="top right")
    style(fig, 300, legend=False)
    fig.update_yaxes(title="نسبة التغطية %", range=[0, 105])
    chart(fig)
    st.markdown("<div class='note'>الفرق البسيط عن 80% طبيعي مع عدد فلل اختبار صغير في كل مدينة. الضمان على المتوسط، "
                "وليس على كل مدينة بالضبط.</div>", unsafe_allow_html=True)

section("المتوقع مقابل الفعلي", "كل نقطة فلة من بيانات الاختبار. كل ما قربت النقاط من الخط المتقطع كان التوقع أدق")
lim = max(tp["actual"].max(), tp["predicted"].max()) * 1.05
fig = px.scatter(tp, x="actual", y="predicted", color="city", color_discrete_map=CITY_COLORS, opacity=.7,
                 hover_data={"district": True, "area": True},
                 labels={"actual": "الإيجار الفعلي (ريال)", "predicted": "الإيجار المتوقع (ريال)", "city": "المدينة",
                         "district": "الحي", "area": "المساحة"})
fig.add_trace(go.Scatter(x=[0, lim], y=[0, lim], mode="lines", line=dict(dash="dash", color="#64748B"),
                         name="توقع مثالي", hoverinfo="skip"))
style(fig, 480)
fig.update_xaxes(range=[0, lim], tickformat=",.0f")
fig.update_yaxes(range=[0, lim], tickformat=",.0f")
chart(fig)

c1, c2 = st.columns(2)
with c1:
    section("توزيع نسبة الخطأ", "الفرق بين المتوقع والفعلي كنسبة من الفعلي")
    err = (tp["predicted"] / tp["actual"] - 1) * 100
    within = (err.abs() <= 20).mean()
    fig = go.Figure(go.Histogram(x=err.clip(-100, 100), nbinsx=40, marker_color=ACCENT, opacity=.8))
    fig.add_vrect(x0=-20, x1=20, fillcolor="rgba(16,185,129,.12)", line_width=0)
    style(fig, 340, legend=False)
    fig.update_xaxes(title="نسبة الخطأ %")
    fig.update_yaxes(title="عدد الفلل")
    chart(fig)
    st.markdown(f"<div class='note'><b>{within:.0%}</b> من التوقعات خطأها أقل من 20% (المنطقة الخضراء).</div>",
                unsafe_allow_html=True)
with c2:
    section("دقة النموذج في كل مدينة", "نسبة الخطأ المتوسطة (MAPE) حسب المدينة")
    tp["ape"] = (tp["predicted"] - tp["actual"]).abs() / tp["actual"] * 100
    g = tp.groupby("city").agg(mape=("ape", "mean"), n=("ape", "size")).reset_index().sort_values("mape")
    fig = go.Figure(go.Bar(x=g["city"], y=g["mape"], marker_color=[CITY_COLORS.get(c) for c in g["city"]],
                           text=[f"{v:.0f}%<br><span style='font-size:11px'>n={n}</span>" for v, n in zip(g["mape"], g["n"])],
                           textposition="outside"))
    style(fig, 340, legend=False)
    fig.update_yaxes(title="MAPE %", range=[0, g["mape"].max() * 1.3])
    chart(fig)
    st.markdown("<div class='note'>المدن اللي بياناتها قليلة (الخبر والدمام) دقتها أقل.</div>", unsafe_allow_html=True)

section("أهمية المتغيرات",
        "Permutation Importance: كم يزيد خطأ النموذج لو خلطنا قيم المتغير عشوائياً. كل ما زاد، كان المتغير أهم")
f = fi.head(12).iloc[::-1]
fig = go.Figure(go.Bar(x=f["importance"], y=[label(x) for x in f["feature"]], orientation="h",
                       marker_color=ACCENT, error_x=dict(type="data", array=f["std"], color="#94A3B8")))
style(fig, 440, legend=False)
fig.update_xaxes(title="الزيادة في الخطأ (log-MAE)")
chart(fig)

if can_explain():
    section("تفسير النموذج بقيم SHAP",
            "متوسط تأثير كل متغير على التوقع عبر كل فلل الاختبار (بالنسبة المئوية من الإيجار). "
            "SHAP طريقة من نظرية الألعاب توزّع التوقع بشكل عادل على المتغيرات")
    _, phi = explain(tp)
    imp = (np.expm1(phi.abs()) * 100).mean().sort_values().tail(12)
    fig = go.Figure(go.Bar(x=imp.values, y=[label(x) for x in imp.index], orientation="h", marker_color="#14B8A6",
                           text=[f"{v:.1f}%" for v in imp.values], textposition="outside"))
    style(fig, 440, legend=False)
    fig.update_xaxes(title="متوسط التأثير على الإيجار %", range=[0, imp.max() * 1.2])
    chart(fig)

    section("كيف تأثر المساحة على التوقع", "كل نقطة فلة: قيمة SHAP للمساحة مقابل المساحة نفسها")
    dep = pd.DataFrame({"area": tp["area"], "effect": (np.expm1(phi["area"])) * 100, "city": tp["city"]})
    fig = px.scatter(dep, x="area", y="effect", color="city", color_discrete_map=CITY_COLORS, opacity=.7,
                     labels={"area": "المساحة (م²)", "effect": "تأثير المساحة على الإيجار %", "city": "المدينة"})
    fig.add_hline(y=0, line_color="rgba(128,128,128,.5)")
    style(fig, 380)
    chart(fig)
    st.markdown("<div class='note'>تحت الصفر: المساحة نزّلت التوقع. فوق الصفر: رفعته. الفلل الأصغر من حوالي 350 م² "
                "ينزل توقعها عن المتوسط، وبعدها يرتفع الأثر بشكل شبه خطي مع المساحة.</div>", unsafe_allow_html=True)
