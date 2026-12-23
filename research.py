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

from bias_engine import dl, windows, NY
from features import SIDS, build_rows, design_cols, design

OUT = os.path.dirname(os.path.abspath(__file__))
NAMES = {"asia": "Azja", "lon": "Londyn", "nyam": "NY AM", "nypm": "NY PM", "all": "wszystkie"}
SPLIT = 0.7
AUX = {}
TARGETS = {  # cel: (etykieta, funkcja y lub None gdy brak)
    "up": "kierunek sesji (zamknięcie > otwarcie)",
    "first": "która strona poprzedniej sesji zebrana pierwsza",
    "exp": "duży zasięg sesji (powyżej mediany tej sesji)",
    "brk_hi": "sesja wybije high poprzedniej sesji",
    "brk_lo": "sesja wybije low poprzedniej sesji",
}


# ─────────────────────────── dane ───────────────────────────
def load():
    nq = dl("NQ=F", "730d", "1h")
    AUX["zn"] = dl("ZN=F", "730d", "1h")
    dx = dl("DX-Y.NYB", "730d", "1h")
    AUX["dx"] = dx if not dx.empty else dl("DX=F", "730d", "1h")
    D = dl("NQ=F", "5y", "1d")
    vix = dl("^VIX", "5y", "1d")
    return nq, D, vix


def build(nq, D, vix, engine):
    rows = build_rows(nq, D, vix, engine, windows, aux=AUX)
    # AUDIT FIX: próg „dużego zasięgu” = mediana z PRZESZŁYCH sesji (było: mediana całej próbki → przyszłe dane w etykiecie)
    past = {s: [] for s in SIDS}
    for r in sorted(rows, key=lambda x: x["d"]):
        v = r.get("rng_atr")
        hist = past[r["s"]]
        r["exp"] = None if v is None or len(hist) < 30 else v > float(np.median(hist[-250:]))
        if v is not None:
            hist.append(v)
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
CAL_EDGES = [0.0, 0.03, 0.06, 0.1, 1.0]


def calib_table(preds, y, sess, ok):
    out = {}
    for name in SIDS + ["all"]:
        m0 = ok & ((sess == name) if name != "all" else True)
        tab = []
        for lo, hi in zip(CAL_EDGES[:-1], CAL_EDGES[1:]):
            m = m0 & (np.abs(preds - 0.5) >= lo) & (np.abs(preds - 0.5) < hi)
            if m.sum():
                yb = float(np.mean(y[m]))
                # AUDIT FIX: 5. pole = baza (trafność „zawsze częstsza odpowiedź” w tym przedziale) — bez niej trafność 55% nic nie mówi
                tab.append([lo, hi, round(float(np.mean((preds[m] > 0.5) == (y[m] > 0.5))), 4), int(m.sum()), round(max(yb, 1 - yb), 4)])
        out[name] = tab
    return out


def prep(rows, target, fnames, use_eng):
    if target == "first":
        rows = [r for r in rows if r["first"] in ("hi", "lo") and r["p0"] is not None]
        y = np.array([float(r["first"] == "hi") for r in rows])
    else:
        rows = [r for r in rows if r.get(target) is not None]
        y = np.array([float(r[target]) for r in rows])
    sess = np.array([r["s"] for r in rows])
    cols = design_cols(rows, fnames)
    extra = []
    if use_eng:
        extra.append([0.0 if r["num"].get("eng") is None else r["num"]["eng"] for r in rows])
    p0 = np.array([r["p0"] if r["p0"] is not None else 0.5 for r in rows])
    if target == "first":
        extra.append(np.log(p0 / (1 - p0)))
    S1, K = design(rows, cols, sess, np.column_stack(extra) if extra else None)
    return rows, y, sess, cols, S1, K, p0


def walk_forward(rows, target, fnames, use_eng, kind):
    rows, y, sess, cols, S1, K, p0 = prep(rows, target, fnames, use_eng)
    if len(rows) < 300:
        return None
    X = S1[:, :K]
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
        te = (dates >= ud[k]) & (dates < ud[k + step] if k + step < len(ud) else np.ones(len(dates), bool))
        if te.sum() == 0:
            continue
        if kind == "logit":
            m = LogisticRegression(C=0.05, max_iter=2000)
            m.fit(S1[tr], y[tr])
            preds[te] = m.predict_proba(S1[te])[:, 1]
        else:
            m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=150, min_samples_leaf=40, l2_regularization=1.0)
            Xs = np.column_stack([X, np.array([SIDS.index(s) for s in sess])])
            m.fit(Xs[tr], y[tr])
            preds[te] = m.predict_proba(Xs[te])[:, 1]
    ok = ~np.isnan(preds)
    res = {"n_oos": int(ok.sum()), "from": str(ud[start]), "by_threshold": [], "by_session": {}, "calib": calib_table(preds, y, sess, ok)}
    # AUDIT FIX: kalibracja Platta na prognozach poza próbką → silnik pokazuje skalibrowane P zamiast surowego wyjścia modelu
    try:
        z_ = np.log(np.clip(preds[ok], 1e-4, 1 - 1e-4) / (1 - np.clip(preds[ok], 1e-4, 1 - 1e-4)))
        pl = LogisticRegression(C=1.0).fit(z_[:, None], y[ok])
        res["platt"] = [round(float(pl.coef_[0][0]), 4), round(float(pl.intercept_[0]), 4)]
        res["brier"] = round(float(np.mean((preds[ok] - y[ok]) ** 2)), 4)
        res["brier_base"] = round(float(np.mean((np.mean(y[ok]) - y[ok]) ** 2)), 4)
    except Exception:
        pass
    if target == "first":  # punkt odniesienia: zgadywanie bliższej strony
        res["baseline_hit"] = round(float(np.mean((p0[ok] > 0.5) == (y[ok] > 0.5))), 4)
    else:  # punkt odniesienia: zawsze częstsza odpowiedź (z danych nauki)
        res["baseline_hit"] = round(float(max(np.mean(y[ok]), 1 - np.mean(y[ok]))), 4)
    if target == "up":
        pts = np.array([r["pts"] for r in rows])
        res["expectancy"] = []
        for thr in (0.0, 0.05, 0.1, 0.15):
            m = ok & (np.abs(preds - 0.5) >= thr)
            if m.sum() >= 20:
                g = np.where(preds[m] > 0.5, pts[m], -pts[m])
                res["expectancy"].append({"thr": thr, "n": int(m.sum()), "avg_pts": round(float(g.mean()), 1),
                                          "win_avg": round(float(g[g > 0].mean()), 1), "loss_avg": round(float(g[g <= 0].mean()), 1)})
    for thr in (0.0, 0.03, 0.05, 0.08, 0.1, 0.15):
        m = ok & (np.abs(preds - 0.5) >= thr)
        if m.sum() < 20:
            continue
        hit = float(np.mean((preds[m] > 0.5) == (y[m] > 0.5)))
        row = {"thr": thr, "n": int(m.sum()), "share": round(float(m.sum() / ok.sum()), 3), "hit": round(hit, 4)}
        if target == "first":
            row["base"] = round(float(np.mean((p0[m] > 0.5) == (y[m] > 0.5))), 4)
        else:
            row["base"] = round(float(max(np.mean(y[m]), 1 - np.mean(y[m]))), 4)
        res["by_threshold"].append(row)
    for s in SIDS:
        m = ok & (sess == s) & (np.abs(preds - 0.5) >= 0.05)
        if m.sum() >= 20:
            res["by_session"][s] = {"n": int(m.sum()), "hit": round(float(np.mean((preds[m] > 0.5) == (y[m] > 0.5))), 4)}
    return res


def fit_final(rows, target, fnames):
    """Model końcowy na całej historii — zapisywany do model.json i używany przez silnik."""
    from sklearn.linear_model import LogisticRegression
    rows, y, sess, cols, S1, K, p0 = prep(rows, target, fnames, False)
    m = LogisticRegression(C=0.05, max_iter=2000)
    m.fit(S1, y)
    return {"cols": cols, "coef": [round(float(x), 6) for x in m.coef_[0]], "intercept": round(float(m.intercept_[0]), 6),
            "p0_col": target == "first", "n": len(rows)}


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
    rows = build(nq, D, vix, engine)
    print(f"[info] {len(rows)} sesji, {rows[0]['d']} → {rows[-1]['d']}", file=sys.stderr)
    fnames = list(rows[0]["f"].keys())
    up, cut = scan(rows, "up")
    first, _ = scan(rows, "first")
    models = {}
    for target in TARGETS:
        for kind in ("logit", "gbm"):
            for use_eng in (False, True):
                if target != "up" and use_eng:
                    continue
                k = f"{target}|{kind}|{'z silnikiem' if use_eng else 'same cechy'}"
                try:
                    models[k] = walk_forward(rows, target, fnames, use_eng, kind)
                except Exception as e:
                    models[k] = {"error": str(e)}
    model = {"version": 1, "generated": dt.datetime.now(dt.timezone.utc).isoformat(), "from": rows[0]["d"], "to": rows[-1]["d"]}
    try:
        for target in TARGETS:
            wf = models.get(f"{target}|logit|same cechy") or {}
            model[{"up": "dir"}.get(target, target)] = {**fit_final(rows, target, fnames), "calib": wf.get("calib"),
                                                            "oos": wf.get("by_threshold"), "baseline_hit": wf.get("baseline_hit"),
                                                            "platt": wf.get("platt"), "brier": wf.get("brier"), "brier_base": wf.get("brier_base"),
                                                            "by_session": wf.get("by_session"),
                                                            # AUDIT FIX: znacznik, czy model w ogóle bije bazę poza próbką
                                                            "beats_base": bool(wf.get("brier") is not None and wf.get("brier_base") is not None
                                                                               and wf["brier"] < wf["brier_base"] - 0.002)}
        json.dump(model, open(os.path.join(OUT, "model.json"), "w"), ensure_ascii=False)
    except Exception as e:
        print(f"[warn] model.json: {e}", file=sys.stderr)
    base_first = {}
    for s in SIDS:
        R = [r for r in rows if r["s"] == s and r["first"] in ("hi", "lo", "none")]
        if R:
            base_first[s] = {"hi": round(sum(r["first"] == "hi" for r in R) / len(R), 3),
                             "lo": round(sum(r["first"] == "lo" for r in R) / len(R), 3),
                             "none": round(sum(r["first"] == "none" for r in R) / len(R), 3), "n": len(R)}
    rep = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(), "n": len(rows), "from": rows[0]["d"], "to": rows[-1]["d"],
           "test_from": cut, "base_first": base_first, "engine_only": engine_only(rows), "models": models,
           "model_saved": "dir" in model,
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
            L.append(f"- **{k}** — {TARGETS[k.split('|')[0]]}" + (f" (punkt odniesienia: {v['baseline_hit']:.1%})" if v.get("baseline_hit") else "") + ": " + ", ".join(f"pewność ≥{t['thr']:.2f}: {t['hit']:.1%}" + (f" vs {t['base']:.1%}" if "base" in t else "") + f" (n={t['n']})" for t in v["by_threshold"]))
    ex = (models.get("up|logit|same cechy") or {}).get("expectancy")
    if ex:
        L.append("- **średni wynik grania z biasem (punkty NQ na sesję, bez kosztów)**: " + ", ".join(f"pewność ≥{e['thr']:.2f}: {e['avg_pts']:+} pkt (wygrana śr. {e['win_avg']}, strata śr. {e['loss_avg']}, n={e['n']})" for e in ex))
    if rep["engine_only"]:
        L.append("- **obecny silnik**: " + ", ".join(f"pewność ≥{t['thr']:.2f}: {t['hit']:.1%} (n={t['n']})" for t in rep["engine_only"]))
    open(os.path.join(OUT, "research.md"), "w").write("\n".join(L) + "\n")
    print("OK research", len(rows), file=sys.stderr)


if __name__ == "__main__":
    main()
