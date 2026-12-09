"""
Saudi Villa Rent - Analysis & Prediction (multi-page app)
تشغيل: streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="إيجارات الفلل في السعودية", page_icon=":material/home_work:",
                   layout="wide", initial_sidebar_state="expanded")

pages = {
    "التحليل": [
        st.Page("views/overview.py", title="نظرة عامة", icon=":material/space_dashboard:", default=True),
        st.Page("views/trends.py", title="اتجاهات السوق", icon=":material/trending_up:"),
        st.Page("views/forecast.py", title="توقع 2025-2026", icon=":material/query_stats:"),
        st.Page("views/explorer.py", title="مستكشف السوق", icon=":material/travel_explore:"),
        st.Page("views/map.py", title="خريطة الأحياء", icon=":material/map:"),
        st.Page("views/districts.py", title="تحليل الأحياء", icon=":material/location_city:"),
        st.Page("views/features.py", title="أثر المزايا", icon=":material/tune:"),
    ],
    "أدوات ذكية": [
        st.Page("views/assistant.py", title="المساعد الذكي", icon=":material/smart_toy:"),
        st.Page("views/paste_ad.py", title="الصق الإعلان", icon=":material/content_paste_search:"),
        st.Page("views/estimator.py", title="تقدير الإيجار", icon=":material/calculate:"),
        st.Page("views/deal.py", title="تقييم عرض إيجار", icon=":material/fact_check:"),
        st.Page("views/budget.py", title="حسب ميزانيتك", icon=":material/account_balance_wallet:"),
        st.Page("views/invest.py", title="الاستثمار: شراء أو إيجار", icon=":material/savings:"),
        st.Page("views/compare.py", title="مقارنة فلتين", icon=":material/compare_arrows:"),
        st.Page("views/anomalies.py", title="كشف الإعلانات المشبوهة", icon=":material/gpp_maybe:"),
    ],
    "النموذج والمشروع": [
        st.Page("views/performance.py", title="أداء النموذج", icon=":material/monitoring:"),
        st.Page("views/methodology.py", title="منهجية المشروع", icon=":material/schema:"),
    ],
}

with st.sidebar:
    st.markdown(
        "<div style='direction:rtl;padding:.2rem 0 .6rem'>"
        "<div style='font-weight:700;font-size:1.15rem'>إيجارات الفلل</div>"
        "<div style='opacity:.65;font-size:.82rem'>تحليل وتوقع الإيجار السنوي في 4 مدن سعودية</div></div>",
        unsafe_allow_html=True)
    st.toggle("تحديث الأسعار لعام 2024", value=True, key="adjust",
              help="التوقعات تُضرب في نسبة ارتفاع إيجار الفلل في كل مدينة من 2020 إلى 2024، حسب عقود منصة إيجار "
                   "المنشورة من الهيئة العامة للعقار. صفحات التحليل تبقى على بيانات 2020 الأصلية.")
    import llm
    llm.sidebar_status()

from common import ensure_models  # noqa: E402

ensure_models()
st.navigation(pages, position="sidebar", expanded=True).run()
