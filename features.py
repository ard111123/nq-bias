"""
Cechy sesji NQ — wspólne dla badania (research.py) i silnika (bias_engine.py).
Każda cecha liczona wyłącznie z danych sprzed startu sesji (tryb na żywo: z danych do teraz).
"""
import math
import datetime as dt

import numpy as np
import pandas as pd

SIDS = ["asia", "lon", "nyam", "nypm"]


def third_friday(y, m):
    d = dt.date(y, m, 15)
    while d.weekday() != 4:
        d += dt.timedelta(days=1)
    return d


def to_research_bars(nq5):
    """AUDIT FIX (train/serve parity): research.py uczy model na świecach 1h z Yahoo, wyrównanych do pełnej godziny
    (świeca 9:00 obejmuje 9:00–10:00). W tym układzie NY AM = 10:00–12:00, NY PM = 14:00–16:00.
    Na żywo trzeba liczyć cechy MODELU na tych samych świecach, inaczej model dostaje inne wejście niż przy nauce."""
    if nq5 is None or len(nq5) == 0:
        return nq5
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    if "Volume" in nq5.columns:
        agg["Volume"] = "sum"
    return nq5.resample("1h", label="left", closed="left").agg(agg).dropna(subset=["Close"])


def bars(nq, s, e):
    ix = nq.index
    return nq.iloc[ix.searchsorted(s):ix.searchsorted(e)]


def ohlc(x):
    if len(x) == 0:
        return None
    return {"o": float(x["Open"].iloc[0]), "h": float(x["High"].max()), "l": float(x["Low"].min()), "c": float(x["Close"].iloc[-1])}


def first_touch(x, hi, lo):
    """Która strona zakresu (hi/lo) została dotknięta jako pierwsza w sesji. None = niejednoznaczne."""
    if len(x) == 0:
        return None
    o = float(x["Open"].iloc[0])
    if o >= hi or o <= lo:
        return None
    for _, b in x.iterrows():
        th, tl = b["High"] >= hi, b["Low"] <= lo
        if th and tl:
            return None
        if th:
            return "hi"
        if tl:
            return "lo"
    return "none"


def bucket(v, cuts, labels):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    for c, l in zip(cuts, labels):
        if v < c:
            return l
    return labels[-1]


def build_rows(nq, D, vix, engine, windows, only=None, now=None, aux=None):
    """Zbiór sesji z cechami. only=data → tylko ten dzień; now=czas → tryb na żywo (nie patrzy dalej niż now)."""
    aux = aux or {}
    if now is not None:
        nq = nq[nq.index < now]
        aux = {k: v[v.index < now] for k, v in aux.items() if v is not None and len(v)}
    if nq.empty:
        return []
    days = sorted({t.date() for t in nq.index if t.weekday() < 5} | ({only} if only else set()))
    need = days if only is None else [x for x in days if x <= only][-3:]
    S = {}
    for d in need:
        for sid, _, s, e in windows(d):
            S[(d, sid)] = (s, e, ohlc(bars(nq, s, e)))
    Dc = D.copy()
    Dc["rng"] = Dc["High"] - Dc["Low"]
    vixc = vix["Close"].astype(float) if not vix.empty else pd.Series(dtype=float, index=pd.DatetimeIndex([]))  # AUDIT FIX: pusty VIX wywracał cały model
    rows = []
    for i, d in enumerate(days):
        if i == 0 or (only is not None and d != only):
            continue
        pdy = days[i - 1]
        hist = Dc[Dc.index < pd.Timestamp(d)]
        if len(hist) < 30:
            continue
        atr = float(hist["rng"].iloc[-20:].mean())
        prev = hist.iloc[-1]
        clv = (prev["Close"] - prev["Low"]) / (prev["High"] - prev["Low"]) if prev["High"] > prev["Low"] else 0.5
        rng_ratio = float(prev["rng"]) / atr if atr else 1
        c = hist["Close"].astype(float)
        r5 = (c.iloc[-1] / c.iloc[-6] - 1) * 100
        lr = np.log(c).diff().dropna()
        r20z = math.log(c.iloc[-1] / c.iloc[-21]) / (float(lr.iloc[-20:].std()) * math.sqrt(20) or 1)
        vh = vixc[vixc.index < pd.Timestamp(d)]
        vix_pct = float((vh.iloc[-250:] < vh.iloc[-1]).mean()) if len(vh) > 50 else None
        vix_chg = float(vh.iloc[-1] - vh.iloc[-2]) if len(vh) > 2 else None
        bd = pd.bdate_range(dt.date(d.year, d.month, 1), (pd.Timestamp(d.year, d.month, 1) + pd.offsets.MonthEnd(0)).date())
        bd = [x.date() for x in bd]
        tf = third_friday(d.year, d.month)
        cal = {
            "dzień tygodnia": ["pon", "wt", "śr", "czw", "pt"][d.weekday()],
            "wygasanie opcji": "dzień OPEX" if d == tf else "tydzień OPEX" if 0 <= (tf - d).days <= 4 else "inny",
            "miesiąc": "pierwsze 2 dni" if d in bd[:2] else "ostatnie 2 dni" if d in bd[-2:] else "środek",
        }
        rp = S.get((pdy, "nyam")), S.get((pdy, "nypm"))
        prth = None
        if rp[0] and rp[1] and rp[0][2] and rp[1][2]:
            a, b = rp[0][2], rp[1][2]
            prth = {"h": max(a["h"], b["h"]), "l": min(a["l"], b["l"]), "c": b["c"]}
        W = windows(d)
        last_px = float(nq["Close"].iloc[-1])
        for j, (sid, _, s, e) in enumerate(W):
            cur = S.get((d, sid))
            X = cur[2] if cur else None
            if X is None:
                if now is None or s < nq.index[-1]:
                    continue
                X = {"o": last_px, "h": last_px, "l": last_px, "c": last_px}  # sesja jeszcze nie ruszyła: otwarcie ≈ cena teraz
            P = S.get((d, SIDS[j - 1])) if j else S.get((pdy, "nypm"))
            PP = S.get((d, SIDS[j - 2])) if j >= 2 else S.get((pdy, SIDS[j - 2 + 4]))
            P = P[2] if P else None
            PP = PP[2] if PP else None
            if (P is None or PP is None) and now is None:
                continue
            sweep = p_dir = p_cl = p0b = None
            p0 = None
            if P and PP:
                th, tl = P["h"] > PP["h"], P["l"] < PP["l"]
                if th and tl:
                    sweep = "P wyszła z obu stron"
                elif th:
                    sweep = "P wybiła high i utrzymała" if P["c"] > PP["h"] else "P zebrała high i wróciła"
                elif tl:
                    sweep = "P wybiła low i utrzymała" if P["c"] < PP["l"] else "P zebrała low i wróciła"
                else:
                    sweep = "P w zakresie poprzedniej"
            if P:
                p_dir = "w górę" if P["c"] > P["o"] else "w dół"
                p_clv = (P["c"] - P["l"]) / (P["h"] - P["l"]) if P["h"] > P["l"] else 0.5
                p_cl = bucket(p_clv, [0.25, 0.75], ["przy low", "środek", "przy high"])
                p0 = (X["o"] - P["l"]) / (P["h"] - P["l"]) if P["h"] > P["l"] else 0.5
                p0b = bucket(p0, [0, 0.33, 0.67, 1, 1e9], ["pod low", "dolna 1/3", "środek", "górna 1/3", "nad high"])
            ctx = bars(nq, W[0][2], s)
            loc_on = None
            if len(ctx) >= 2 and sid != "asia":
                h_, l_ = float(ctx["High"].max()), float(ctx["Low"].min())
                loc_on = (X["o"] - l_) / (h_ - l_) if h_ > l_ else None
            loc_rth = gap = None
            if prth and prth["h"] > prth["l"]:
                loc_rth = (X["o"] - prth["l"]) / (prth["h"] - prth["l"])
                gap = (X["o"] - prth["c"]) / atr if atr else None
            def ovn(df):  # zmiana % instrumentu od 18:00 NY do startu sesji
                if df is None or len(df) < 3 or sid == "asia":
                    return None
                a = df[(df.index >= W[0][2]) & (df.index < s)]
                return (float(a["Close"].iloc[-1]) / float(a["Open"].iloc[0]) - 1) * 100 if len(a) >= 2 else None
            zn_on, dx_on = ovn(aux.get("zn")), ovn(aux.get("dx"))
            p_rng = (P["h"] - P["l"]) / atr if P and atr else None
            on_move = (X["o"] / float(ctx["Open"].iloc[0]) - 1) * 100 / (atr / X["o"] * 100) if len(ctx) and sid != "asia" else None
            f = {
                "sweep poprzedniej sesji": sweep,
                "kierunek poprzedniej sesji": p_dir,
                "zamknięcie poprzedniej w zakresie": p_cl,
                "otwarcie vs zakres nocy": bucket(loc_on, [0.2, 0.8, 1e9], ["dół nocy", "środek nocy", "góra nocy"]),
                "otwarcie vs wczorajszy RTH": bucket(loc_rth, [0, 0.33, 0.67, 1, 1e9], ["pod RTH", "dolna 1/3", "środek", "górna 1/3", "nad RTH"]),
                "luka do wczorajszego zamknięcia (ATR)": bucket(gap, [-0.3, -0.1, 0.1, 0.3], ["duża w dół", "mała w dół", "brak", "mała w górę", "duża w górę"]),
                "ruch od 18:00 do otwarcia (ATR)": bucket(on_move, [-0.4, -0.15, 0.15, 0.4], ["mocno w dół", "w dół", "płasko", "w górę", "mocno w górę"]),
                "wczorajsze zamknięcie w zakresie dnia": bucket(clv, [0.25, 0.75], ["przy low", "środek", "przy high"]),
                "wczorajszy zakres vs ATR20": bucket(rng_ratio, [0.7, 1.3], ["kompresja", "normalny", "ekspansja"]),
                "ostatnie 5 dni": bucket(r5, [-2, 0, 2], ["mocno w dół", "lekko w dół", "lekko w górę", "mocno w górę"]),
                "trend 20 dni (σ)": bucket(r20z, [-1, 0, 1], ["silny spadek", "słaby spadek", "słaby wzrost", "silny wzrost"]),
                "VIX (percentyl 1 rok)": bucket(vix_pct, [0.33, 0.67], ["niski", "średni", "wysoki"]),
                "VIX wczoraj": None if vix_chg is None else ("wzrósł" if vix_chg > 0 else "spadł"),
                **cal,
                "otwarcie w zakresie poprzedniej sesji": p0b,
                "zakres poprzedniej sesji (ATR)": bucket(p_rng, [0.25, 0.5, 0.8], ["bardzo mały", "mały", "średni", "duży"]),
                "obligacje 10Y od 18:00": bucket(zn_on, [-0.15, -0.05, 0.05, 0.15], ["mocno w dół", "w dół", "płasko", "w górę", "mocno w górę"]),
                "dolar od 18:00": bucket(dx_on, [-0.2, -0.07, 0.07, 0.2], ["mocno w dół", "w dół", "płasko", "w górę", "mocno w górę"]),
            }
            row = {"d": d.isoformat(), "s": sid, "f": f, "num": {"eng": (engine or {}).get((d.isoformat(), sid))},
                   "inside": bool(P and P["l"] < X["o"] < P["h"]),
                   "p0": None if p0 is None else min(max(p0, 0.02), 0.98), "P": P}
            if now is None:
                if e > nq.index[-1]:  # AUDIT FIX: sesja jeszcze trwa → etykieta (up/brk/first) byłaby z niepełnych danych
                    continue
                inside = P["l"] < X["o"] < P["h"]
                row.update({"up": X["c"] > X["o"], "ret": (X["c"] / X["o"] - 1) * 100, "pts": X["c"] - X["o"],
                            "rng_atr": (X["h"] - X["l"]) / atr if atr else None,
                            "brk_hi": (X["h"] > P["h"]) if inside else None, "brk_lo": (X["l"] < P["l"]) if inside else None,
                            "first": first_touch(bars(nq, s, e), P["h"], P["l"])})
            rows.append(row)
    return rows


# ─────────────────────────── model (wspólny zapis) ───────────────────────────
def design_cols(rows, fnames):
    cats = {fn: sorted({r["f"][fn] for r in rows if r["f"].get(fn) is not None}) for fn in fnames}
    return [[fn, c] for fn in fnames for c in cats[fn]]


def design(rows, cols, sess, extra=None):
    """Macierz: one-hot cech (+ opcjonalna kolumna extra), potem kopie z interakcją z każdą sesją."""
    X = np.zeros((len(rows), len(cols)))
    idx = {(fn, c): k for k, (fn, c) in enumerate(cols)}
    for i, r in enumerate(rows):
        for fn, v in r["f"].items():
            k = idx.get((fn, v))
            if k is not None:
                X[i, k] = 1.0
    if extra is not None:
        X = np.column_stack([X, extra])
    sess = np.asarray(sess)
    return np.column_stack([X] + [(sess == s).astype(float)[:, None] * X for s in SIDS]), X.shape[1]


def apply_model(m, row):
    """Prawdopodobieństwo z zapisanego modelu + wkład każdej aktywnej cechy (dla wyjaśnień)."""
    cols = m["cols"]
    extra = None
    if m.get("p0_col"):
        if row.get("p0") is None:
            return None, []
        extra = np.array([math.log(row["p0"] / (1 - row["p0"]))])
    S1, K = design([row], cols, [row["s"]], None if extra is None else extra[None, :])
    w = np.array(m["coef"])
    z = float(S1[0] @ w + m["intercept"])
    si = SIDS.index(row["s"])
    contrib = []
    for k, (fn, c) in enumerate(cols):
        if S1[0, k]:
            contrib.append((fn, c, float(w[k] + w[k + K * (1 + si)])))
    return 1 / (1 + math.exp(-z)), sorted(contrib, key=lambda x: -abs(x[2]))


def wilson(hit, n, z=1.96):
    if not n:
        return None, None
    c = hit
    d = 1 + z * z / n
    m = (c + z * z / (2 * n)) / d
    h = z * math.sqrt(c * (1 - c) / n + z * z / (4 * n * n)) / d
    return round(m - h, 3), round(m + h, 3)


def calib_lookup(cal, sid, p, min_n=60):
    """Historyczna trafność (poza próbką) dla podobnej pewności w tej sesji.
    AUDIT FIX: min. 60 przypadków (było 25), zwraca też 95% przedział (Wilson) i bazę (zawsze częstsza odpowiedź),
    żeby strona nie pokazywała szumu jako „trafności”."""
    if not cal:
        return None
    conf = abs(p - 0.5)
    for tab in (cal.get(sid), cal.get("all")):
        for row in tab or []:
            lo, hi, hit, n = row[:4]
            base = row[4] if len(row) > 4 else None
            if lo <= conf < hi and n >= min_n:
                ci_lo, ci_hi = wilson(hit, n)
                return {"hit": hit, "n": n, "lo": ci_lo, "hi": ci_hi, "base": base,
                        "edge": bool(base is not None and ci_lo is not None and ci_lo > base)}
    return None
