"""
Shared helpers for every page: data/model loading, styling, villa form, prediction.
أدوات مشتركة لكل الصفحات
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent

# ---------------------------------------------------------------- labels
LABELS = {
    "city": "المدينة", "district": "الحي", "front": "الواجهة",
    "area": "المساحة (م²)", "age": "عمر العقار (سنة)", "bedrooms": "غرف النوم",
    "bathrooms": "دورات المياه", "livingrooms": "الصالات", "kitchen": "مطبخ",
    "garage": "كراج", "driver_room": "غرفة سائق", "maid_room": "غرفة خادمة",
    "furnished": "مؤثثة", "ac": "مكيفات", "roof": "سطح", "pool": "مسبح",
    "frontyard": "حوش", "basement": "قبو", "duplex": "دبلكس", "stairs": "درج داخلي",
    "elevator": "مصعد", "fireplace": "مدفأة", "price": "الإيجار السنوي (ريال)",
    "new_build": "جديدة لم تسكن", "master": "غرفة ماستر", "corner": "زاوية", "renovated": "مجددة",
    "luxury": "تشطيب فاخر", "annex": "ملحق", "lat": "خط العرض", "lon": "خط الطول", "location": "الموقع الجغرافي",
    "price_per_m2": "سعر المتر (ريال/م²)",
}

CITY_COLORS = {"الرياض": "#3B82F6", "جدة": "#14B8A6", "الدمام": "#F59E0B", "الخبر": "#A855F7"}
ACCENT, MUTED = "#3B82F6", "#94A3B8"
GOOD, BAD, WARN = "#10B981", "#EF4444", "#F59E0B"


def label(c):
    return LABELS.get(c, c)


def sar(x, short=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    if short and abs(x) >= 1000:
        return f"{x / 1000:,.0f} ألف"
    return f"{x:,.0f}"


# ---------------------------------------------------------------- loading
@st.cache_data
def load_data():
    return pd.read_csv(ROOT / "data" / "clean.csv")


@st.cache_data
def load_json(name):
    p = ROOT / name
    if not p.exists():
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError):
        st.error(f"الملف {name} تالف، غالباً لأن التدريب توقف قبل ما يخلص. شغّل retrain.bat وانتظر لين يخلص.")
        st.stop()


@st.cache_data
def load_csv(name):
    p = ROOT / name
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


@st.cache_resource
def load_model():
    return joblib.load(ROOT / "models" / "model.pkl")


def info():
    return load_json("models/info.json")


def amenities():
    """binary yes/no features"""
    return info().get("binary", [])


# ---------------------------------------------------------------- styling
CSS = """
<style>
.stMainBlockContainer, section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {direction: rtl; text-align: right;}
.stMainBlockContainer {padding-top: 3.6rem; max-width: 1250px;}
.stPlotlyChart, [data-testid="stDataFrame"], [data-testid="stTable"] {direction: ltr;}
[data-testid="stSidebarNav"] {direction: rtl;}
h1, h2, h3 {letter-spacing: 0 !important;}

.page-head {margin-bottom: 1.4rem; padding-bottom: 1rem; border-bottom: 1px solid rgba(128,128,128,.18);}
.page-head .eyebrow {font-size: .78rem; font-weight: 600; color: #3B82F6; text-transform: uppercase;
  letter-spacing: .08em; direction: ltr; text-align: right;}
.page-head h1 {font-size: 1.9rem; font-weight: 700; margin: .15rem 0 .35rem 0; padding: 0;}
.page-head p {opacity: .72; margin: 0; font-size: .98rem; max-width: 820px;}

.kpi-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: .8rem; margin: .4rem 0 1.2rem 0;}
.kpi {border: 1px solid rgba(128,128,128,.2); background: rgba(128,128,128,.045); border-radius: 12px;
  padding: .95rem 1.1rem; border-inline-start: 3px solid var(--kpi-accent, #3B82F6);}
.kpi .k-label {font-size: .82rem; opacity: .7; margin-bottom: .3rem;}
.kpi .k-value {font-size: 1.55rem; font-weight: 700; line-height: 1.2;}
.kpi .k-unit {font-size: .85rem; font-weight: 500; opacity: .65; margin-inline-start: .25rem;}
.kpi .k-sub {font-size: .8rem; margin-top: .3rem; opacity: .75;}
.k-up {color: #EF4444;} .k-down {color: #10B981;}

.insight {border: 1px solid rgba(128,128,128,.2); border-radius: 12px; padding: .9rem 1.1rem; height: 100%;
  background: rgba(59,130,246,.05);}
.insight .i-title {font-size: .8rem; opacity: .7; margin-bottom: .25rem;}
.insight .i-body {font-size: 1.02rem; font-weight: 600; line-height: 1.5;}

.result {border-radius: 16px; padding: 1.4rem 1.6rem; border: 1px solid rgba(59,130,246,.35);
  background: linear-gradient(135deg, rgba(59,130,246,.12), rgba(20,184,166,.08));}
.result .r-label {font-size: .9rem; opacity: .75;}
.result .r-value {font-size: 2.4rem; font-weight: 700; line-height: 1.15; margin: .2rem 0;}
.result .r-range {font-size: .95rem; opacity: .85;}

.badge {display: inline-block; padding: .3rem .8rem; border-radius: 999px; font-weight: 600; font-size: .95rem;}
.badge.good {background: rgba(16,185,129,.15); color: #10B981;}
.badge.bad {background: rgba(239,68,68,.15); color: #EF4444;}
.badge.fair {background: rgba(59,130,246,.15); color: #3B82F6;}

.section-title {font-size: 1.15rem; font-weight: 650; margin: 1.6rem 0 .2rem 0;}
.section-sub {font-size: .88rem; opacity: .68; margin-bottom: .6rem;}
.note {font-size: .85rem; opacity: .7;}
footer {visibility: hidden;}
@media (max-width: 640px) {
  .stMainBlockContainer {padding: 3rem .8rem 2rem;}
  .page-head h1 {font-size: 1.45rem;}
  .page-head p {font-size: .9rem;}
  .kpi-grid {grid-template-columns: repeat(2, 1fr); gap: .5rem;}
  .kpi {padding: .7rem .8rem;}
  .kpi .k-value {font-size: 1.2rem;}
  .result .r-value {font-size: 1.8rem;}
}
</style>
"""


def setup(eyebrow, title, desc):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        f"<div class='page-head'><div class='eyebrow'>{eyebrow}</div>"
        f"<h1>{title}</h1><p>{desc}</p></div>", unsafe_allow_html=True)


def section(title, sub=None):
    html = f"<div class='section-title'>{title}</div>"
    if sub:
        html += f"<div class='section-sub'>{sub}</div>"
    st.markdown(html, unsafe_allow_html=True)


def kpis(items):
    """items: list of dict(label, value, unit?, sub?, accent?, sub_class?)"""
    cards = []
    for it in items:
        unit = f"<span class='k-unit'>{it['unit']}</span>" if it.get("unit") else ""
        sub = f"<div class='k-sub {it.get('sub_class', '')}'>{it['sub']}</div>" if it.get("sub") else ""
        accent = f"style='--kpi-accent:{it['accent']}'" if it.get("accent") else ""
        cards.append(f"<div class='kpi' {accent}><div class='k-label'>{it['label']}</div>"
                     f"<div class='k-value'>{it['value']}{unit}</div>{sub}</div>")
    st.markdown(f"<div class='kpi-grid'>{''.join(cards)}</div>", unsafe_allow_html=True)


def insight(title, body):
    st.markdown(f"<div class='insight'><div class='i-title'>{title}</div>"
                f"<div class='i-body'>{body}</div></div>", unsafe_allow_html=True)


def style(fig, height=380, legend=True):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=30, b=10),
        font=dict(family="IBM Plex Sans Arabic, sans-serif", size=13),
        hoverlabel=dict(font_family="IBM Plex Sans Arabic, sans-serif"),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title_text=""),
        bargap=0.35,
    )
    fig.update_xaxes(showgrid=False, title_font_size=12)
    fig.update_yaxes(gridcolor="rgba(128,128,128,.15)", title_font_size=12)
    return fig


def chart(fig, **kw):
    st.plotly_chart(fig, use_container_width=True, theme="streamlit",
                    config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}, **kw)


# ---------------------------------------------------------------- prediction
@st.cache_data
def _coords():
    p = ROOT / "data" / "district_coords.csv"
    c = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["city", "district", "lat", "lon"])
    df = load_data()
    city_mean = df.groupby("city")[["lat", "lon"]].mean() if "lat" in df else pd.DataFrame()
    return {(r.city, r.district): (r.lat, r.lon) for r in c.itertuples()}, city_mean


def add_geo(rows: pd.DataFrame) -> pd.DataFrame:
    """fill lat/lon from the district centre (city centre for 'أخرى' or unknown districts)"""
    if "lat" not in info().get("features", []):
        return rows
    lookup, city_mean = _coords()
    rows = rows.copy()
    lat, lon = [], []
    for c, d in zip(rows["city"], rows["district"]):
        ll = lookup.get((c, d))
        if ll is None:
            ll = tuple(city_mean.loc[c]) if c in city_mean.index else (24.7, 46.7)
        lat.append(ll[0])
        lon.append(ll[1])
    rows["lat"], rows["lon"] = lat, lon
    return rows


def predict(rows: pd.DataFrame):
    """returns (pred, low, high) arrays in SAR; the range uses each city's own error band"""
    meta = info()
    rows = add_geo(rows)
    for c in meta["features"]:
        if c not in rows:
            rows[c] = 0
    log_pred = load_model().predict(rows[meta["features"]])
    band = meta.get("band_by_city", {})
    q10 = np.array([band.get(c, [meta["resid_q10"]])[0] for c in rows["city"]])
    q90 = np.array([band.get(c, [0, meta["resid_q90"]])[1] for c in rows["city"]])
    k = np.array([market_factor(c) for c in rows["city"]])
    return np.expm1(log_pred) * k, np.expm1(log_pred + q10) * k, np.expm1(log_pred + q90) * k


def villa_form(key, with_submit=True, submit_label="احسب الإيجار المتوقع", amen_cols=5, defaults=None):
    """Villa specification form. Returns dict of features or None."""
    df, meta = load_data(), info()
    saved = defaults or st.session_state.get("last_villa", {})

    def dflt(c, fallback):
        return saved.get(c, fallback)

    cities = sorted(df["city"].unique())
    c1, c2, c3 = st.columns(3)
    c0 = dflt("city", "الرياض")
    city = c1.selectbox("المدينة", cities, index=cities.index(c0) if c0 in cities else 0, key=f"{key}_city")
    dists = df[df["city"] == city]["district"].value_counts().index.tolist()
    d0 = dflt("district", dists[0])
    district = c2.selectbox("الحي", dists, index=dists.index(d0) if d0 in dists else 0, key=f"{key}_district",
                            help="الأحياء مرتبة حسب عدد الإعلانات")
    fronts = df["front"].value_counts().index.tolist()
    f0 = dflt("front", fronts[0])
    front = c3.selectbox("الواجهة", fronts, index=fronts.index(f0) if f0 in fronts else 0, key=f"{key}_front")

    c1, c2, c3, c4, c5 = st.columns(5)
    area = c1.number_input("المساحة (م²)", 100, 5000, int(dflt("area", 350)), 10, key=f"{key}_area")
    age = c2.number_input("عمر العقار (سنة)", 0, 40, int(dflt("age", 3)), 1, key=f"{key}_age")
    bedrooms = c3.number_input("غرف النوم", 1, 7, int(dflt("bedrooms", 5)), 1, key=f"{key}_bed")
    bathrooms = c4.number_input("دورات المياه", 1, 5, int(dflt("bathrooms", 4)), 1, key=f"{key}_bath")
    livingrooms = c5.number_input("الصالات", 0, 7, int(dflt("livingrooms", 2)), 1, key=f"{key}_liv")

    tf = set(meta.get("text_flags", []))
    flags = {}
    for title, group in (("المزايا المتوفرة", [a for a in amenities() if a not in tf]),
                         ("صفات الفلة (من وصف الإعلان)", [a for a in amenities() if a in tf])):
        if not group:
            continue
        st.markdown(f"<div class='note' style='margin:.4rem 0 .3rem'>{title}</div>", unsafe_allow_html=True)
        cols = st.columns(amen_cols)
        for i, a in enumerate(group):
            flags[a] = int(cols[i % amen_cols].checkbox(label(a), value=bool(dflt(a, 1 if a in ("kitchen", "ac") else 0)),
                                                 key=f"{key}_{a}"))

    villa = dict(city=city, district=district, front=front, area=area, age=age, bedrooms=bedrooms,
                 bathrooms=bathrooms, livingrooms=livingrooms, **flags)
    for c in meta["features"]:
        if c not in ("lat", "lon"):
            villa.setdefault(c, 0)
    if with_submit:
        if not st.button(submit_label, type="primary", key=f"{key}_go"):
            return None
        st.session_state["last_villa"] = villa
    return villa


def similar(villa, n=8):
    df = load_data()
    pool = df[df["city"] == villa["city"]].copy()
    dist = (abs(pool["area"] - villa["area"]) / 100
            + abs(pool["bedrooms"] - villa["bedrooms"]) * 0.5
            + abs(pool["age"] - villa["age"]) / 10
            + (pool["district"] != villa["district"]) * 1.5)
    pool["_d"] = dist
    out = pool.nsmallest(n, "_d").copy()
    k = market_factor(villa["city"])
    out["price"] = (out["price"] * k).round(-2)
    out["price_per_m2"] = (out["price_per_m2"] * k).round(0)
    return out


def premium_table(df, metric="price"):
    rows = []
    for a in amenities():
        if a in ("kitchen",):
            continue
        has, no = df[df[a] == 1][metric], df[df[a] == 0][metric]
        if len(has) < 10 or len(no) < 10:
            continue
        rows.append(dict(feature=a, name=label(a), with_=has.median(), without=no.median(),
                         share=len(has) / len(df), n_with=len(has)))
    t = pd.DataFrame(rows)
    if t.empty:
        return t
    t["premium"] = t["with_"] / t["without"] - 1
    return t.sort_values("premium", ascending=False)


def dumbbell(t, unit="ريال", height=None):
    t = t.iloc[::-1]
    fig = go.Figure()
    for _, r in t.iterrows():
        fig.add_trace(go.Scatter(x=[r["without"], r["with_"]], y=[r["name"]] * 2, mode="lines",
                                 line=dict(color="rgba(148,163,184,.55)", width=4), hoverinfo="skip",
                                 showlegend=False))
    fig.add_trace(go.Scatter(x=t["without"], y=t["name"], mode="markers", name="بدون الميزة",
                             marker=dict(size=13, color=MUTED),
                             hovertemplate="%{y}<br>بدون: %{x:,.0f} " + unit + "<extra></extra>"))
    fig.add_trace(go.Scatter(x=t["with_"], y=t["name"], mode="markers+text", name="مع الميزة",
                             marker=dict(size=15, color=ACCENT),
                             text=[f"  +{p:.0%}" if p >= 0 else f"  {p:.0%}" for p in t["premium"]],
                             textposition=["middle right" if p >= 0 else "middle left" for p in t["premium"]],
                             hovertemplate="%{y}<br>مع: %{x:,.0f} " + unit + "<extra></extra>"))
    style(fig, height or 60 + 42 * len(t))
    fig.update_xaxes(showgrid=True, gridcolor="rgba(128,128,128,.15)", tickformat=",.0f", title=unit)
    fig.update_yaxes(showgrid=False)
    return fig


# ---------------------------------------------------------------- explainability (SHAP)
def can_explain():
    return info().get("best_model") == "XGBoost"


def explain(rows: pd.DataFrame):
    """SHAP values (TreeSHAP built into XGBoost) grouped back to the original columns.
    Returns (base_log, DataFrame rows x features) in log-rent units."""
    import xgboost as xgb
    meta = info()
    model = load_model()
    pre, booster = model.named_steps["pre"], model.named_steps["model"].get_booster()
    rows = add_geo(rows)
    for c in meta["features"]:
        if c not in rows:
            rows[c] = 0
    Z = pre.transform(rows[meta["features"]])
    contrib = booster.predict(xgb.DMatrix(Z), pred_contribs=True)
    names = pre.get_feature_names_out()
    owner = []
    for n in names:
        kind, rest = n.split("__", 1)
        if kind == "num":
            owner.append("location" if rest in ("lat", "lon") else rest)
        else:
            owner.append(next(c for c in meta["categorical"] if rest.startswith(c + "_")))
    phi = pd.DataFrame(contrib[:, :-1], columns=owner).T.groupby(level=0).sum().T
    return float(contrib[0, -1]), phi


def waterfall_sar(villa, top=8):
    """Turn log-space SHAP into SAR steps that add up exactly to the prediction."""
    base, phi = explain(pd.DataFrame([villa]))
    s = phi.iloc[0]
    s = s.reindex(s.abs().sort_values(ascending=False).index)
    main, rest = s.iloc[:top], s.iloc[top:].sum()
    steps, cur = [], base
    for f, v in main.items():
        new = cur + v
        steps.append((f, np.expm1(new) - np.expm1(cur)))
        cur = new
    if abs(rest) > 1e-9:
        steps.append(("_rest", np.expm1(cur + rest) - np.expm1(cur)))
    k = market_factor(villa["city"])           # scale every step, so the steps still add up to the shown price
    return float(np.expm1(base)) * k, [(f, d * k) for f, d in steps]


def value_text(f, villa):
    v = villa.get(f)
    if f == "location":
        return str(villa.get("district", "")).replace("حي ", "")
    if f in ("city", "district", "front"):
        return str(v)
    if f in amenities():
        return "نعم" if v else "لا"
    return f"{v:,.0f}" if isinstance(v, (int, float)) else str(v)


# ---------------------------------------------------------------- verdict + PDF
def verdict(asked, pred, low, high):
    if asked > high:
        return "السعر مرتفع", "bad", f"المطلوب أعلى من النطاق المتوقع. يُنصح بالتفاوض نحو {sar(pred)} ريال."
    if asked < low:
        return "فرصة جيدة", "good", "المطلوب أقل من النطاق المتوقع. تأكد من حالة الفلة لأن السعر المنخفض أحياناً له سبب."
    return "سعر عادل", "fair", "المطلوب ضمن النطاق المتوقع للسوق."


def pdf_button(villa, pred, low, high, asked=None, verdict_label=None, key="pdf"):
    try:
        from report import build_report
    except ImportError:
        st.caption("لتصدير PDF ثبّت المكتبات: pip install fpdf2 uharfbuzz")
        return
    base, steps = waterfall_sar(villa) if can_explain() else (None, None)
    m = load_csv("models/metrics.csv")
    mape = m.iloc[0]["MAPE %"] if not m.empty else None
    data = build_report(villa, LABELS, pred, low, high, steps, base, similar(villa), asked, verdict_label,
                        info().get("best_model", ""), mape, price_note())
    st.download_button("تحميل تقرير التقييم (PDF)", data, f"valuation_{villa['district']}.pdf", "application/pdf",
                       icon=":material/picture_as_pdf:", key=key, type="secondary", on_click="ignore")


# ---------------------------------------------------------------- market adjustment (official REGA / Ejar index)
DATA_YEAR = 2020          # SA_Aqar listings were collected in 2020 (published on Kaggle in January 2021)


@st.cache_data
def rent_index():
    p = ROOT / "data" / "rent_index.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def latest_year():
    idx = rent_index()
    return int(idx["year"].max()) if not idx.empty else DATA_YEAR


def adjusting():
    return bool(st.session_state.get("adjust", True)) and not rent_index().empty


def market_factor(city):
    """official villa-rent growth for the city from DATA_YEAR to the latest year (1.0 when switched off)"""
    if not adjusting():
        return 1.0
    idx = rent_index()
    c = idx[idx["city"] == city].set_index("year")["avg_rent"]
    if DATA_YEAR not in c.index or c.empty:
        return 1.0
    return float(c.iloc[-1] / c.loc[DATA_YEAR])


def price_note():
    return f"بأسعار {latest_year()} (معدّلة بمؤشر إيجار الفلل الرسمي)" if adjusting() else f"بأسعار {DATA_YEAR} (سنة البيانات)"


# ---------------------------------------------------------------- listing trust score (suspicious-ad detection)
@st.cache_resource
def _iso():
    p = ROOT / "models" / "iso.pkl"
    return joblib.load(p) if p.exists() else None


def trust(villa, asked):
    """returns (score 0-100, level, css class, reasons) for a listing at the asked annual rent"""
    from anomaly import combine, level, rules, shape_frame
    iso, meta = _iso(), load_json("models/anomaly_info.json")
    if iso is None or not meta:
        return None
    pred = predict(pd.DataFrame([villa]))[0][0]
    sigma = meta["sigma_by_city"].get(villa["city"], 0.3)
    z = float(np.log(asked / pred) / sigma)
    row = {**villa, "price": asked / market_factor(villa["city"])}      # back to data-year prices
    isc = float(-iso.score_samples(shape_frame(pd.DataFrame([row])))[0])
    rl = rules(row)
    score = float(combine(np.array([z]), np.array([isc]), sum(w for _, w in rl))[0])
    reasons = [r for r, _ in rl]
    if abs(z) > 1.5:
        reasons.insert(0, f"السعر {'أعلى' if z > 0 else 'أقل'} من المتوقع بفرق كبير ({abs(z):.1f} انحراف معياري)")
    if isc > 0.6:
        reasons.append("تركيبة مواصفات نادرة مقارنة بفلل السوق")
    lv, cls = level(score)
    return score, lv, cls, reasons


def trust_card(villa, asked):
    t = trust(villa, asked)
    if t is None:
        return
    score, lv, cls, reasons = t
    items = "".join(f"<li>{r}</li>" for r in reasons) or "<li>ما فيه مؤشرات غريبة</li>"
    st.markdown(
        f"<div class='insight' style='margin-top:.8rem'><div class='i-title'>موثوقية الإعلان (كشف الشذوذ)</div>"
        f"<div class='i-body'><span class='badge {cls}'>{lv}</span> &nbsp; درجة الشذوذ {score:.0f} من 100</div>"
        f"<ul style='margin:.4rem 0 0;font-size:.85rem;opacity:.8'>{items}</ul></div>", unsafe_allow_html=True)


# ---------------------------------------------------------------- self-healing pipeline (for deployment)
MODEL_VERSION = "4"
PIPELINE = [["src/clean.py", "data/raw.csv"], ["src/train.py"], ["src/forecast.py"], ["src/detect.py"]]


def models_ready():
    v = ROOT / "models" / "model_version.txt"
    need = ["model.pkl", "info.json", "forecast.csv", "anomalies.csv", "iso.pkl"]
    if not v.exists() or v.read_text(encoding="utf-8").strip() != MODEL_VERSION:
        return False
    if not all((ROOT / "models" / f).exists() for f in need):
        return False
    try:
        joblib.load(ROOT / "models" / "model.pkl")
        return True
    except Exception:          # e.g. pickled with another scikit-learn / xgboost version
        return False


def ensure_models():
    """train everything on first start (or after a library upgrade) so the app never opens broken"""
    if st.session_state.get("_models_ok") or models_ready():
        st.session_state["_models_ok"] = True
        return
    import subprocess
    import sys
    with st.status("أول تشغيل: نجهّز البيانات وندرّب النماذج (2-4 دقائق)...", expanded=True) as box:
        for step in PIPELINE:
            st.write("تشغيل " + step[0])
            r = subprocess.run([sys.executable, *step], cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            if r.returncode != 0:
                box.update(label="فشل التدريب", state="error")
                st.code(r.stderr[-3000:])
                st.stop()
        box.update(label="اكتمل التدريب", state="complete")
    st.cache_data.clear()
    st.cache_resource.clear()
    st.session_state["_models_ok"] = True
    st.rerun()
