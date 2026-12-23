"""
Badanie edge'u NQ — szuka cech sesji, które historycznie przewidują:
  (1) kierunek sesji (zamknięcie > otwarcie),
  (2) którą stronę poprzedniej sesji (high / low) cena zbierze jako pierwszą.
Wszystkie cechy liczone wyłącznie z danych sprzed startu sesji.
Każdy wynik sprawdzany na dwóch częściach historii: 70% (nauka) i 30% (test, „poza próbką”).
Uruchamiane w GitHub Actions (research.yml). Wynik: research.json + research.md.
"""
import json
import math
import os
import sys
import datetime as dt

import numpy as np
import pandas as pd

from bias_engine import dl, windows, SIDS, NY

OUT = os.path.dirname(os.path.abspath(__file__))
NAMES = {"asia": "Azja", "lon": "Londyn", "nyam": "NY AM", "nypm": "NY PM", "all": "wszystkie"}
SPLIT = 0.7


# ─────────────────────────── dane ───────────────────────────
def load():
    nq = dl("NQ=F", "730d", "1h")
    D = dl("NQ=F", "5y", "1d")
    vix = dl("^VIX", "5y", "1d")
    return nq, D, vix


def third_friday(y, m):
    d = dt.date(y, m, 15)
    while d.weekday() != 4:
        d += dt.timedelta(days=1)
    return d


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


# ─────────────────────────── budowa zbioru ───────────────────────────
def build_rows(nq, D, vix, engine):
    days = sorted({t.date() for t in nq.index if t.weekday() < 5})
    S = {}
    for d in days:
        for sid, _, s, e in windows(d):
            S[(d, sid)] = (s, e, ohlc(bars(nq, s, e)))
    Dc = D.copy()
    Dc["rng"] = Dc["High"] - Dc["Low"]
    vixc = vix["Close"].astype(float) if not vix.empty else pd.Series(dtype=float)
    month_days = {}
    for d in days:
        month_days.setdefault((d.year, d.month), []).append(d)
    rows = []
    for i, d in enumerate(days[1:], 1):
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
        md = month_days[(d.year, d.month)]
        tf = third_friday(d.year, d.month)
        cal = {
            "dzień tygodnia": ["pon", "wt", "śr", "czw", "pt"][d.weekday()],
            "wygasanie opcji": "dzień OPEX" if d == tf else "tydzień OPEX" if 0 <= (tf - d).days <= 4 else "inny",
            "miesiąc": "pierwsze 2 dni" if d in md[:2] else "ostatnie 2 dni" if d in md[-2:] else "środek",
        }
        rth_prev = S.get((pdy, "nyam")), S.get((pdy, "nypm"))
        prth = None
        if rth_prev[0] and rth_prev[1] and rth_prev[0][2] and rth_prev[1][2]:
            a, b = rth_prev[0][2], rth_prev[1][2]
            prth = {"h": max(a["h"], b["h"]), "l": min(a["l"], b["l"]), "c": b["c"]}
        W = windows(d)
        for j, (sid, _, s, e) in enumerate(W):
            cur = S.get((d, sid))
            if not cur or not cur[2]:
                continue
            P = S.get((d, SIDS[j - 1])) if j else S.get((pdy, "nypm"))
            PP = (S.get((d, SIDS[j - 2])) if j >= 2 else S.get((pdy, SIDS[j - 2 + 4])))
            if not P or not P[2] or not PP or not PP[2]:
                continue
            P, PP, X = P[2], PP[2], cur[2]
            # ── cechy płynności
            th, tl = P["h"] > PP["h"], P["l"] < PP["l"]
            if th and tl:
                sweep = "P wyszła z obu stron"
            elif th:
                sweep = "P wybiła high i utrzymała" if P["c"] > PP["h"] else "P zebrała high i wróciła"
            elif tl:
                sweep = "P wybiła low i utrzymała" if P["c"] < PP["l"] else "P zebrała low i wróciła"
            else:
                sweep = "P w zakresie poprzedniej"
            p_ret = (P["c"] / P["o"] - 1) * 100
            p_clv = (P["c"] - P["l"]) / (P["h"] - P["l"]) if P["h"] > P["l"] else 0.5
            ctx = bars(nq, W[0][2], s)
            loc_on = None
            if len(ctx) >= 2 and sid != "asia":
                h_, l_ = float(ctx["High"].max()), float(ctx["Low"].min())
                loc_on = (X["o"] - l_) / (h_ - l_) if h_ > l_ else None
            loc_rth = gap = None
            if prth and prth["h"] > prth["l"]:
                loc_rth = (X["o"] - prth["l"]) / (prth["h"] - prth["l"])
                gap = (X["o"] - prth["c"]) / atr if atr else None
            on_move = (X["o"] / float(ctx["Open"].iloc[0]) - 1) * 100 / (atr / X["o"] * 100) if len(ctx) and sid != "asia" else None
            f = {
                "sweep poprzedniej sesji": sweep,
                "kierunek poprzedniej sesji": "w górę" if p_ret > 0 else "w dół",
                "zamknięcie poprzedniej w zakresie": bucket(p_clv, [0.25, 0.75], ["przy low", "środek", "przy high"]),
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
            }
            num = {"p_ret": p_ret, "p_clv": p_clv, "loc_on": loc_on, "loc_rth": loc_rth, "gap": gap, "on_move": on_move,
                   "clv": clv, "rng_ratio": rng_ratio, "r5": r5, "r20z": r20z, "vix_pct": vix_pct,
                   "eng": engine.get((d.isoformat(), sid))}
            ft = first_touch(bars(nq, s, e), P["h"], P["l"])
            # oczekiwanie z samej odległości (błądzenie losowe): P(high pierwszy) = (open - low) / (high - low)
            p0 = (X["o"] - P["l"]) / (P["h"] - P["l"]) if P["h"] > P["l"] else 0.5
            f["otwarcie w zakresie poprzedniej sesji"] = bucket(p0, [0, 0.33, 0.67, 1, 1e9], ["pod low", "dolna 1/3", "środek", "górna 1/3", "nad high"])
            rows.append({"d": d.isoformat(), "s": sid, "f": f, "num": num, "up": X["c"] > X["o"],
                         "ret": (X["c"] / X["o"] - 1) * 100, "first": ft, "p0": min(max(p0, 0.02), 0.98)})
    return rows


# ─────────────────────────── analiza pojedynczych cech ───────────────────────────
def zscore(k, n, p0):
    return (k / n - p0) / math.sqrt(p0 * (1 - p0) / n) if n and 0 < p0 < 1 else 0.0


def scan(rows, target):
    dates = sorted({r["d"] for r in rows})
    cut = dates[int(len(dates) * SPLIT)]
    out = []
    for sess in SIDS + ["all"]:
        R = [r for r in rows if sess == "all" or r["s"] == sess]
        if target == "up":
            R = [(r, r["up"]) for r in R]
        else:
            # cel: high zebrany pierwszy; punkt odniesienia = oczekiwanie z odległości (p0), nie średnia
            R = [(r, r["first"] == "hi") for r in R if r["first"] in ("hi", "lo")]
        tr = [(r, y) for r, y in R if r["d"] < cut]
        te = [(r, y) for r, y in R if r["d"] >= cut]
        if len(tr) < 60:
            continue
        b_tr = sum(y for _, y in tr) / len(tr)
        b_te = sum(y for _, y in te) / len(te) if te else 0.5
        feats = rows[0]["f"].keys()
        for fn in feats:
            cats = {r["f"][fn] for r, _ in R if r["f"].get(fn) is not None}
            for cat in cats:
                a = [y for r, y in tr if r["f"].get(fn) == cat]
                b = [y for r, y in te if r["f"].get(fn) == cat]
                if len(a) < 25 or len(b) < 8:
                    continue
                p_tr, p_te = sum(a) / len(a), sum(b) / len(b)
                if target == "up":
                    z_tr, z_te = zscore(sum(a), len(a), b_tr), zscore(sum(b), len(b), b_te)
                    e_tr, e_te = b_tr, b_te
                else:
                    pa = [r["p0"] for r, _ in tr if r["f"].get(fn) == cat]
                    pb = [r["p0"] for r, _ in te if r["f"].get(fn) == cat]
                    e_tr, e_te = sum(pa) / len(pa), sum(pb) / len(pb)
                    z_tr = (sum(a) - sum(pa)) / math.sqrt(sum(p * (1 - p) for p in pa) or 1)
                    z_te = (sum(b) - sum(pb)) / math.sqrt(sum(p * (1 - p) for p in pb) or 1)
                b_tr_, b_te_ = b_tr, b_te
                b_tr, b_te = e_tr, e_te
                same = (p_tr - b_tr) * (p_te - b_te) > 0
                out.append({"session": sess, "feature": fn, "value": cat, "n_train": len(a), "n_test": len(b),
                            "p_train": round(p_tr, 3), "p_test": round(p_te, 3), "base_train": round(b_tr, 3), "base_test": round(b_te, 3),
                            "z_train": round(z_tr, 2), "z_test": round(z_te, 2), "stable": bool(same and abs(z_tr) >= 2.5 and abs(z_te) >= 1.5),
                            "score": round(min(abs(z_tr), abs(z_te)) * (1 if same else -1), 2)})
                b_tr, b_te = b_tr_, b_te_
    out.sort(key=lambda x: -x["score"])
    return out, cut


# ─────────────────────────── modele walk-forward ───────────────────────────
def design(rows, fnames, use_eng):
    cats = {fn: sorted({r["f"][fn] for r in rows if r["f"].get(fn) is not None}) for fn in fnames}
    cols = [(fn, c) for fn in fnames for c in cats[fn]]
    X = np.zeros((len(rows), len(cols) + (1 if use_eng else 0)))
    for i, r in enumerate(rows):
        for k, (fn, c) in enumerate(cols):
            X[i, k] = 1.0 if r["f"].get(fn) == c else 0.0
        if use_eng:
            v = r["num"].get("eng")
            X[i, -1] = 0.0 if v is None else v
    return X


def walk_forward(rows, target, fnames, use_eng, kind):
    rows = [r for r in rows if target == "up" or r["first"] in ("hi", "lo")]
    if len(rows) < 300:
        return None
    y = np.array([float(r["up"]) if target == "up" else float(r["first"] == "hi") for r in rows])
    sess = np.array([r["s"] for r in rows])
    X = design(rows, fnames, use_eng)
    p0 = np.array([r.get("p0", 0.5) for r in rows])
    if target == "first":
        X = np.column_stack([X, np.log(p0 / (1 - p0))])
    S1 = np.column_stack([X] + [(sess == s).astype(float)[:, None] * X for s in SIDS])  # interakcje z sesją
    dates = np.array([r["d"] for r in rows])
    ud = sorted(set(dates))
    start = int(len(ud) * 0.4)
    preds = np.full(len(rows), np.nan)
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.ensemble import HistGradientBoostingClassifier
    except Exception:
        return None
    step = 20
    for k in range(start, len(ud), step):
        tr = dates < ud[k]
        te = (dates >= ud[k]) & (dates < ud[min(k + step, len(ud) - 1)] if k + step < len(ud) else np.ones(len(dates), bool))
        if te.sum() == 0:
            continue
        if kind == "logit":
            m = LogisticRegression(C=0.05, max_iter=2000)
            m.fit(S1[tr], y[tr])
            preds[te] = m.predict_proba(S1[te])[:, 1]
        else:
            m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=150, min_samples_leaf=40,
                                               l2_regularization=1.0, categorical_features=None)
            Xs = np.column_stack([X, np.array([SIDS.index(s) for s in sess])])
            m.fit(Xs[tr], y[tr])
            preds[te] = m.predict_proba(Xs[te])[:, 1]
    ok = ~np.isnan(preds)
    res = {"n_oos": int(ok.sum()), "from": str(ud[start]), "by_threshold": [], "by_session": {}}
    if target == "first":  # punkt odniesienia: zgadywanie bliższej strony
        res["baseline_hit"] = round(float(np.mean((p0[ok] > 0.5) == (y[ok] > 0.5))), 4)
    for thr in (0.0, 0.03, 0.05, 0.08, 0.1, 0.15):
        m = ok & (np.abs(preds - 0.5) >= thr)
        if m.sum() < 20:
            continue
        hit = float(np.mean((preds[m] > 0.5) == (y[m] > 0.5)))
        row = {"thr": thr, "n": int(m.sum()), "share": round(float(m.sum() / ok.sum()), 3), "hit": round(hit, 4)}
        if target == "first":
            row["base"] = round(float(np.mean((p0[m] > 0.5) == (y[m] > 0.5))), 4)
        res["by_threshold"].append(row)
    for s in SIDS:
        m = ok & (sess == s) & (np.abs(preds - 0.5) >= 0.05)
        if m.sum() >= 20:
            res["by_session"][s] = {"n": int(m.sum()), "hit": round(float(np.mean((preds[m] > 0.5) == (y[m] > 0.5))), 4)}
    return res


def engine_only(rows):
    R = [r for r in rows if r["num"].get("eng") is not None]
    if len(R) < 100:
        return None
    sc = np.array([r["num"]["eng"] for r in R])
    y = np.array([r["up"] for r in R])
    p = 1 / (1 + np.exp(-sc))
    out = []
    for thr in (0.0, 0.03, 0.05, 0.08, 0.1, 0.15):
        m = np.abs(p - 0.5) >= thr
        if m.sum() >= 20:
            out.append({"thr": thr, "n": int(m.sum()), "hit": round(float(np.mean((p[m] > 0.5) == y[m])), 4)})
    return out


# ─────────────────────────── main ───────────────────────────
def main():
    nq, D, vix = load()
    if nq.empty or D.empty:
        print("brak danych", file=sys.stderr)
        sys.exit(1)
    engine = {}
    try:
        bt = json.load(open(os.path.join(OUT, "backtest.json")))
        for x in bt.get("samples", []):
            engine[(x["d"], x["s"])] = sum(x["f"].values())
    except Exception as e:
        print(f"[warn] backtest.json: {e}", file=sys.stderr)
    rows = build_rows(nq, D, vix, engine)
    print(f"[info] {len(rows)} sesji, {rows[0]['d']} → {rows[-1]['d']}", file=sys.stderr)
    fnames = list(rows[0]["f"].keys())
    up, cut = scan(rows, "up")
    first, _ = scan(rows, "first")
    models = {}
    for target in ("up", "first"):
        for kind in ("logit", "gbm"):
            for use_eng in (False, True):
                if target == "first" and use_eng:
                    continue
                k = f"{target}|{kind}|{'z silnikiem' if use_eng else 'same cechy'}"
                try:
                    models[k] = walk_forward(rows, target, fnames, use_eng, kind)
                except Exception as e:
                    models[k] = {"error": str(e)}
    base_first = {}
    for s in SIDS:
        R = [r for r in rows if r["s"] == s and r["first"] in ("hi", "lo", "none")]
        if R:
            base_first[s] = {"hi": round(sum(r["first"] == "hi" for r in R) / len(R), 3),
                             "lo": round(sum(r["first"] == "lo" for r in R) / len(R), 3),
                             "none": round(sum(r["first"] == "none" for r in R) / len(R), 3), "n": len(R)}
    rep = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(), "n": len(rows), "from": rows[0]["d"], "to": rows[-1]["d"],
           "test_from": cut, "base_first": base_first, "engine_only": engine_only(rows), "models": models,
           "edges_up": [x for x in up if x["score"] > 0][:60], "edges_first": [x for x in first if x["score"] > 0][:60],
           "n_tested_up": len(up), "n_tested_first": len(first)}
    json.dump(rep, open(os.path.join(OUT, "research.json"), "w"), ensure_ascii=False, indent=1)
    L = [f"# Badanie edge NQ — {rep['generated'][:16]} UTC", "",
         f"{rep['n']} sesji, {rep['from']} → {rep['to']}. Test poza próbką od {cut}.", "",
         "## Najmocniejsze stabilne cechy — kierunek sesji", "",
         "| sesja | cecha | wartość | P(wzrost) nauka | P(wzrost) test | baza | n nauka/test | z nauka/test |", "|---|---|---|---|---|---|---|---|"]
    for x in [x for x in up if x["stable"]][:25]:
        L.append(f"| {NAMES[x['session']]} | {x['feature']} | {x['value']} | {x['p_train']:.0%} | {x['p_test']:.0%} | {x['base_train']:.0%} | {x['n_train']}/{x['n_test']} | {x['z_train']}/{x['z_test']} |")
    L += ["", "## Najmocniejsze stabilne cechy — która strona zebrana pierwsza (P = high)", "",
          "| sesja | cecha | wartość | P(high) nauka | P(high) test | oczekiwane z odległości | n nauka/test | z nauka/test |", "|---|---|---|---|---|---|---|---|"]
    for x in [x for x in first if x["stable"]][:25]:
        L.append(f"| {NAMES[x['session']]} | {x['feature']} | {x['value']} | {x['p_train']:.0%} | {x['p_test']:.0%} | {x['base_train']:.0%} | {x['n_train']}/{x['n_test']} | {x['z_train']}/{x['z_test']} |")
    L += ["", "## Modele walk-forward (trafność poza próbką)", ""]
    for k, v in models.items():
        if v and "by_threshold" in v:
            L.append(f"- **{k}**" + (f" (punkt odniesienia — bliższa strona: {v['baseline_hit']:.1%})" if v.get("baseline_hit") else "") + ": " + ", ".join(f"pewność ≥{t['thr']:.2f}: {t['hit']:.1%}" + (f" vs {t['base']:.1%}" if "base" in t else "") + f" (n={t['n']})" for t in v["by_threshold"]))
    if rep["engine_only"]:
        L.append("- **obecny silnik**: " + ", ".join(f"pewność ≥{t['thr']:.2f}: {t['hit']:.1%} (n={t['n']})" for t in rep["engine_only"]))
    open(os.path.join(OUT, "research.md"), "w").write("\n".join(L) + "\n")
    print("OK research", len(rows), file=sys.stderr)


if __name__ == "__main__":
    main()
