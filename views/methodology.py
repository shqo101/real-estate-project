import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import ACCENT, chart, info, label, load_data, load_json, section, setup, style

setup("Methodology", "منهجية المشروع",
      "من البيانات الخام إلى التطبيق: مصدر البيانات، خطوات التنظيف، النماذج، والأدوات المستخدمة.")

rep = load_json("data/cleaning_report.json")
meta = info()
df = load_data()

c1, c2 = st.columns([1.2, 1])
with c1:
    section("مراحل تنظيف البيانات", "عدد الصفوف المتبقية بعد كل خطوة")
    if rep:
        steps = ["البيانات الخام", "حذف المكرر", "حذف الإيجارات أقل من 10 آلاف", "حصر المساحة 100-5000 م²",
                 "حذف القيم الشاذة (IQR)"]
        vals = [rep["rows_before"], rep["after_duplicates"], rep["after_min_price"], rep["after_area_range"],
                rep["after_outliers"]]
        fig = go.Figure(go.Funnel(y=steps, x=vals, textinfo="value+percent initial",
                                  marker=dict(color=[ACCENT, "#14B8A6", "#F59E0B", "#A855F7", "#64748B"])))
        style(fig, 360, legend=False)
        chart(fig)
    else:
        st.info("شغّل src/clean.py لإنشاء تقرير التنظيف.")
with c2:
    section("مسار العمل")
    st.markdown("""
1. **جمع البيانات:** مجموعة SA_Aqar من Kaggle (إعلانات موقع عقار).
2. **التنظيف:** حذف التكرار والأخطاء والقيم الشاذة، وتوحيد الكتابة العربية.
3. **التحليل الاستكشافي:** مقارنة المدن والأحياء والمزايا.
4. **هندسة المتغيرات:** سعر المتر، وتجميع الأحياء النادرة، وتحويل الإيجار للوغاريتم، وإحداثيات مركز كل حي، و6 صفات مستخرجة من نص الإعلان.
5. **النمذجة:** 3 نماذج مع ضبط المعاملات والتحقق المتقاطع، وقيود تمنع المزايا من خفض السعر (Monotonic Constraints).
6. **التقييم:** MAE و MAPE و R² على 20% من البيانات.
7. **التفسير:** قيم SHAP لتوضيح سبب كل توقع.
8. **معالجة اللغة:** استخراج المواصفات من نص الإعلان العربي، مع تقييم الدقة على 1,469 إعلان.
9. **البيانات الجغرافية:** ربط الأحياء بحدودها وإحداثياتها الحقيقية للخريطة وللنموذج.
10. **تحديث الأسعار:** تعديل التوقعات من أسعار 2020 إلى 2024 بمؤشر إيجار الفلل الرسمي (عقود منصة إيجار).
11. **السلاسل الزمنية:** توقع إيجار 2025-2026 بمقارنة 4 نماذج على سنة 2024.
12. **كشف الشذوذ:** Isolation Forest مع انحراف السعر وقواعد منطقية.
13. **الاستثمار:** ربط الإيجار بأسعار بيع الفلل الرسمية لحساب العائد لكل حي.
14. **نطاق السعر:** Split-Conformal Prediction بتغطية 80%.
15. **المساعد الذكي:** نموذج لغوي يحوّل السؤال لخطة استعلام آمنة، والجواب من الأرقام الحقيقية فقط.
16. **النشر:** تطبيق Streamlit من 17 صفحة، مع تقرير PDF، واختبارات آلية، وتدريب ذاتي عند أول تشغيل.
""")

section("قاموس البيانات")
num_cols = df.select_dtypes("number").columns
rows = []
for c in df.columns:
    if c in ("kitchen",):
        continue
    kind = "نص" if c not in num_cols else ("نعم/لا" if set(df[c].unique()) <= {0, 1} else "رقم")
    ex = df[c].mode().iloc[0] if kind != "رقم" else f"{df[c].min():,.0f} - {df[c].max():,.0f}"
    rows.append({"العمود": c, "الاسم": label(c), "النوع": kind,
                 "القيم / النطاق": "نعم: " + f"{df[c].mean():.0%}" if kind == "نعم/لا" else str(ex),
                 "يدخل في النموذج": "نعم" if c in meta.get("features", []) else "لا"})
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=420)

c1, c2 = st.columns(2)
with c1:
    section("الأدوات")
    st.dataframe(pd.DataFrame([
        ("Python 3.12", "لغة البرمجة"), ("pandas, NumPy", "معالجة البيانات"),
        ("scikit-learn", "المعالجة المسبقة والنماذج والتقييم"), ("XGBoost", "نموذج Gradient Boosting"),
        ("Plotly", "الرسوم التفاعلية والخريطة"), ("Streamlit", "واجهة التطبيق"),
        ("SHAP (TreeSHAP في XGBoost)", "تفسير التوقعات"), ("Regex + Ollama (اختياري)", "استخراج المواصفات من النص العربي"),
        ("fpdf2 + HarfBuzz", "تقرير PDF بالعربي"), ("statsmodels", "السلاسل الزمنية (ETS, ARIMA)"),
        ("Isolation Forest", "كشف الإعلانات الشاذة"), ("Ollama / OpenAI-compatible API", "المساعد الذكي"),
        ("pytest", "الاختبارات الآلية"),
    ], columns=["الأداة", "الاستخدام"]), hide_index=True, use_container_width=True)
with c2:
    section("القيود")
    st.markdown("""
- الأسعار من إعلانات، يعني السعر المطلوب وليس الإيجار النهائي.
- الإعلانات من 2020. نعوّض ذلك بمؤشر الإيجار الرسمي، بافتراض إن كل فلل المدينة ارتفعت بنفس النسبة.
- بيانات الخبر والدمام قليلة بعد حذف التكرار.
- لا تتوفر معلومات عن جودة التشطيب أو القرب من الخدمات.
""")
