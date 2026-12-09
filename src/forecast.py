"""
Step 3 - Forecast villa rents for the next 8 quarters (2025-2026) / توقع الإيجارات للسنتين القادمتين
Data: quarterly average villa rent per city from Ejar contracts (REGA), 2019 Q1 - 2024 Q4.
Models compared on a hold-out year (train <= 2023, test = 2024):
  * Naive         : next quarters = last value
  * Drift         : random walk with the average historical growth
  * ETS (damped)  : exponential smoothing with a damped additive trend (on log rent)
  * ARIMA(1,1,0)  : with drift (on log rent)
The best model by average MAPE is refitted on all data and used for the forecast with 80% intervals.
Usage: python src/forecast.py  ->  models/forecast.csv, models/forecast_backtest.csv
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic output on any terminal

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

warnings.filterwarnings("ignore")
H, Z80 = 8, 1.2816                 # forecast horizon (quarters), z for an 80% interval

q = pd.read_csv("data/rent_index_quarterly.csv")
q["t"] = q["year"] + (q["quarter"] - 1) / 4


def fit_predict(name, y, h):
    """y: log rent series; returns (mean, lo, hi) arrays of length h in log space"""
    n = len(y)
    if name == "Naive":
        sd = np.std(np.diff(y), ddof=1)
        m = np.repeat(y[-1], h)
        s = sd * np.sqrt(np.arange(1, h + 1))
    elif name == "Drift":
        d = np.diff(y)
        m = y[-1] + d.mean() * np.arange(1, h + 1)
        s = d.std(ddof=1) * np.sqrt(np.arange(1, h + 1))
    elif name == "ETS (damped)":
        res = ETSModel(pd.Series(y), error="add", trend="add", damped_trend=True).fit(disp=False)
        f = res.get_prediction(start=n, end=n + h - 1).summary_frame(alpha=0.2)
        return f["mean"].values, f["pi_lower"].values, f["pi_upper"].values
    else:  # ARIMA(1,1,0) with drift
        res = ARIMA(y, order=(1, 1, 0), trend="t").fit()
        f = res.get_forecast(h)
        ci = f.conf_int(alpha=0.2)
        return f.predicted_mean, ci[:, 0], ci[:, 1]
    return m, m - Z80 * s, m + Z80 * s


MODELS = ["Naive", "Drift", "ETS (damped)", "ARIMA(1,1,0)"]

# ---------------- back-test on 2024
bt = []
for city, g in q.groupby("city"):
    g = g.sort_values("t")
    train, test = g[g["year"] <= 2023], g[g["year"] == 2024]
    y = np.log(train["avg_rent"].values)
    for m in MODELS:
        pred = np.exp(fit_predict(m, y, len(test))[0])
        mape = np.mean(np.abs(pred / test["avg_rent"].values - 1)) * 100
        bt.append({"city": city, "model": m, "MAPE %": round(mape, 1)})
bt = pd.DataFrame(bt)
summary = bt.groupby("model")["MAPE %"].mean().sort_values()
best = summary.index[0]
print(bt.pivot(index="city", columns="model", values="MAPE %"))
print("Average MAPE:", summary.round(1).to_dict(), "-> best:", best)

# ---------------- final forecast with the best model
rows = []
for city, g in q.groupby("city"):
    g = g.sort_values("t")
    for r in g.itertuples():
        rows.append({"city": city, "year": r.year, "quarter": r.quarter, "kind": "actual",
                     "value": r.avg_rent, "lo": np.nan, "hi": np.nan})
    m, lo, hi = fit_predict(best, np.log(g["avg_rent"].values), H)
    y0, q0 = int(g["year"].iloc[-1]), int(g["quarter"].iloc[-1])
    for i in range(H):
        k = q0 + i
        rows.append({"city": city, "year": y0 + k // 4, "quarter": k % 4 + 1, "kind": "forecast",
                     "value": round(float(np.exp(m[i]))), "lo": round(float(np.exp(lo[i]))),
                     "hi": round(float(np.exp(hi[i])))})
out = pd.DataFrame(rows)
out["model"] = best
out.to_csv("models/forecast.csv", index=False, encoding="utf-8-sig")
bt.to_csv("models/forecast_backtest.csv", index=False, encoding="utf-8-sig")
print(out[out["kind"] == "forecast"].groupby("city").tail(1).to_string(index=False))
