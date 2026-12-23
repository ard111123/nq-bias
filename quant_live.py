"""
quant_live.py — prognoza rozkładu ruchu sesji NQ (agent „quant matematyk”, quantbias.json → live_params.json["quant"]).
σ sesji z modelu HAR na log RV (Garman-Klass z barów 1h) + RV dwóch poprzednich sesji + log VIX + log VIX9D.
Na wyjściu: σ w punktach, przedziały ruchu ze skośnością (kwantyle empiryczne), zasięg (mediana, 10–90%),
oczekiwane wychylenie w górę/dół i stałe do wzoru na dotknięcie poziomu.
Definicje sesji (bary 1h, etykieta = godzina startu, czas NY) identyczne jak w treningu.
"""
import math
import numpy as np
import pandas as pd

SESS = {"asia": [18, 19, 20, 21, 22, 23], "lon": [2, 3, 4], "nyam": [9, 10, 11], "nypm": [13, 14, 15]}
ORDER = ["asia", "lon", "nyam", "nypm"]


def hourly(nq5: pd.DataFrame) -> pd.DataFrame:
    """5m (indeks tz NY) → bary 1h jak w treningu + Garman-Klass na bar."""
    x = nq5[["Open", "High", "Low", "Close"]].copy()
    x.index = x.index.floor("h")
    h = x.groupby(level=0).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"})
    h["hour"] = h.index.hour
    td = h.index.tz_localize(None).normalize() + pd.to_timedelta((h["hour"] >= 18).astype(int), unit="D")
    h["tdate"] = td
    h = h[h["tdate"].dt.weekday < 5]
    gk = 0.5 * np.log(h.High / h.Low) ** 2 - (2 * math.log(2) - 1) * np.log(h.Close / h.Open) ** 2
    cont = pd.Series(h.index, index=h.index).diff() <= pd.Timedelta("1h")
    h["gk"] = gk.clip(lower=0) + (np.log(h.Open / h.Close.shift(1)).fillna(0)) ** 2 * cont
    return h


def session_lrv(h: pd.DataFrame) -> dict:
    """sesja → DataFrame(index=tdate): lrv, O (tylko pełne sesje)."""
    out = {}
    for s, hrs in SESS.items():
        x = h[h.hour.isin(hrs)]
        g = x.groupby("tdate").agg(O=("Open", "first"), rv=("gk", "sum"), n=("hour", "nunique"))
        g = g[g.n == len(hrs)]
        g["lrv"] = np.log((1e8 * g.rv).clip(lower=1e-2))
        out[s] = g
    return out


def _prev_close(series: pd.Series, d) -> float | None:
    if series is None or len(series) == 0:
        return None
    x = series[series.index < pd.Timestamp(d)]
    return float(x.iloc[-1]) if len(x) else None


def features(T: dict, s: str, d, vix: pd.Series, vix9: pd.Series) -> dict | None:
    """Cechy sesji s dnia handlowego d (pd.Timestamp naive, data) — tylko informacje sprzed startu sesji."""
    d = pd.Timestamp(d).normalize()
    own = T[s]["lrv"]
    hist = own[own.index < d]
    if len(hist) < 10:
        return None
    j = ORDER.index(s)
    p1s = ORDER[j - 1] if j > 0 else "nypm"
    p2s = ORDER[j - 2]
    def get(ss, lagd):
        ser = T[ss]["lrv"]
        if lagd == 0:
            v = ser[ser.index == d]
        else:
            v = ser[ser.index < d]
        return float(v.iloc[-1]) if len(v) else None
    p1 = get(p1s, 0 if j > 0 else 1)
    p2 = get(p2s, 0 if j > 1 else 1)
    lv, lv9 = _prev_close(vix, d), _prev_close(vix9, d)
    if None in (p1, p2, lv, lv9):
        return None
    return {"h1": float(hist.iloc[-1]), "h5": float(hist.iloc[-5:].mean()), "h22": float(hist.iloc[-22:].mean()),
            "p1": p1, "p2": p2, "lvix": math.log(lv), "lvix9": math.log(lv9)}


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def forecast(p: dict, x: dict, O: float) -> dict:
    v = np.r_[1.0, [x[c] for c in p["features"]]]
    ls = 0.5 * float(np.dot(p["har_logrv_coef"], v))
    sig = O * math.exp(ls) * p["eps_scale_sd"] / 1e4
    q = {k: round(sig * e) for k, e in p["eps_emp_quantiles"].items()}
    lr = float(np.dot(p["range_logrng_coef"], v))
    rq = {k: round(O * math.exp(lr + e) / 1e4) for k, e in p["range_resid_quantiles"].items()}
    return {"sigma_pts": round(sig, 1), "q_pts": q, "range_pts": rq,
            "up_pts": round(sig * p["E_max_up_sigma"]), "dn_pts": round(sig * p["E_max_dn_sigma"]),
            "p_up_base": p.get("p_up_shrunk"), "touch_up": p.get("touch_a_b_up"), "touch_dn": p.get("touch_a_b_down")}


def p_touch(F: dict, dist: float, up: bool, r_left: float) -> float | None:
    """P(dotknięcia poziomu w odległości dist do końca sesji) — wzór agenta quant (Brier −5% vs stary)."""
    if not F or dist is None or dist <= 0 or r_left <= 0:
        return None
    a, b = F["touch_up"] if up else F["touch_dn"]
    return a * 2 * (1 - _phi(dist / (b * F["sigma_pts"] * math.sqrt(r_left))))


def all_forecasts(nq5: pd.DataFrame, d, vixD: pd.DataFrame, vix9D: pd.DataFrame, params: dict, opens: dict, now=None) -> dict:
    """opens: sesja → cena otwarcia (albo bieżąca, jeśli sesja jeszcze nie ruszyła)."""
    if nq5 is None or len(nq5) == 0 or not params:
        return {}
    h = hourly(nq5 if now is None else nq5[nq5.index < pd.Timestamp(now).floor("h")])
    T = session_lrv(h)
    vix = vixD["Close"] if vixD is not None and len(vixD) else None
    vix9 = vix9D["Close"] if vix9D is not None and len(vix9D) else None
    out = {}
    for s in ORDER:
        try:
            x = features(T, s, d, vix, vix9)
            if x and opens.get(s) and s in params:
                out[s] = forecast(params[s], x, float(opens[s]))
        except Exception:
            continue
    return out
