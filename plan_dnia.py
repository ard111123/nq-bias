"""plan_dnia.py — karta „Plan dnia”: pierwszy cel, czy high/low dnia już jest, wielkość ruchu w każdej sesji.

Nie mówi o kierunku dnia. Kontrola z 24.12.2026 (NAS100 od 05.2025 + NQ): pierwszy cel trafiony w 79% dni, gdy coś padło (to głównie
odległość); high/low już jest: błąd o 24–34% mniejszy niż sama częstość; wielkość ruchu w NY PM potwierdzona także na NQ,
w pozostałych sesjach „test”. Parametry: plan_params.json (nauka do 05.2025, wielkość ruchu do 12.2026).
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd

import dodatki as DOD
import kalendarz as KAL
import plan_cechy as PC

NY = "America/New_York"
T = {"18:00": 0, "00:00": 360, "02:00": 480, "05:00": 660, "08:30": 870, "09:30": 930, "10:00": 960, "10:30": 990, "12:00": 1080}
SES = {"asia": "Azja", "lon": "Londyn", "nyam": "NY AM", "nypm": "NY PM"}
DOPEL = {"asia": "Azji", "lon": "Londynu", "nyam": "NY AM", "nypm": "NY PM"}
EPS = 0.02
sgm = lambda x: 1 / (1 + math.exp(-x))
lin = lambda p, x: sgm(p[0] + float(np.dot(p[1:], x)))
phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))


def roluj(d, ndxD=None):
    """Yahoo zmienia kontrakt w poniedziałek tygodnia wygasania (III, VI, IX, XII) o 11:30 NY, w środku sesji.
    Starsze świece przesuwamy o różnicę kontraktów, a świecę 11:30 pomijamy, bo miesza oba.
    Różnica = zmiana (NQ − indeks NDX) między zamknięciem piątku i poniedziałku; zanim jest zamknięcie, sam skok ceny."""
    ny = d.index.tz_convert(NY)
    nx = {} if ndxD is None or not len(ndxD) else {pd.Timestamp(k).date(): float(v) for k, v in ndxD["Close"].items()}
    for x in sorted(set(ny[(ny.dayofweek == 0) & ny.month.isin([3, 6, 9, 12]) & (ny.day >= 11) & (ny.day <= 17)].normalize())):
        h = lambda dz, g, m: d["Close"].get(dz + pd.Timedelta(hours=g, minutes=m))
        t0, pt = x + pd.Timedelta(hours=11, minutes=30), x - pd.Timedelta(days=3)
        if h(x, 11, 25) is None or h(x, 11, 30) is None or h(x, 11, 35) is None:
            continue
        a, b = h(pt, 15, 55), h(x, 15, 55)
        skok = float((b - nx[x.date()]) - (a - nx[pt.date()])) if a is not None and b is not None and x.date() in nx and pt.date() in nx else float(d["Open"].loc[x + pd.Timedelta(hours=11, minutes=35)] - h(x, 11, 25))
        if not 100 < skok < 500:                  # kontrakt już zmieniony wcześniej albo dane bez skoku
            continue
        k = d.index.tz_convert(NY)
        d = d[k != t0].copy()
        d.loc[d.index < t0, ["Open", "High", "Low", "Close"]] += round(skok * 4) / 4
        print(f"[info] rolowanie {x.date()}: +{skok:.0f} pkt do starszych świec", file=sys.stderr)
    return d


def _naiwne(d):
    x = d[["Open", "High", "Low", "Close"]].copy()
    x.columns = ["open", "high", "low", "close"]
    x.index = x.index.tz_convert(NY).tz_localize(None)
    return x[~x.index.duplicated()].sort_index()


def _doby(s):
    g = s.groupby((s.index + pd.Timedelta(hours=6)).normalize())
    a = g.agg(H=("high", "max"), L=("low", "min"), n=("close", "size"))
    m = s.index.hour * 60 + s.index.minute
    r = s[(m >= 570) & (m < 960)]
    a["r"] = r.close.groupby(r.index.normalize()).size().reindex(a.index)
    return a[(a.index.dayofweek < 5) & a.r.notna() | (a.index == a.index[-1])]


def cele(s, teraz, P):
    """s: zamknięte świece (naiwny czas NY). Szanse między godzinami kontrolnymi łączymy liniowo."""
    dz = (teraz + pd.Timedelta(hours=6)).normalize()
    t0 = dz - pd.Timedelta(hours=6)
    m = (teraz - t0).total_seconds() / 60
    W = _doby(s)
    W = W[W.index < dz]
    if len(W) < 15:
        return None
    x = s[s.index >= t0]
    px = float(s.close.iloc[-1])
    hi, lo = (float(x.high.max()), float(x.low.min())) if len(x) else (px, px)
    A = float((W.H - W.L).tail(14).mean())
    wt = dz.to_period("W")
    pw = W[W.index.to_period("W") == wt - 1]
    nazw = {"H": ("high wczoraj", "high zeszłego tygodnia", "high z 5 dni", "high z 20 dni"), "L": ("low wczoraj", "low zeszłego tygodnia", "low z 5 dni", "low z 20 dni")}
    def kand(k, f):
        v = [W[k].iloc[-1], f(pw[k]) if len(pw) else None, f(W[k].tail(5)), f(W[k].tail(20))]
        return [(n, float(a)) for n, a in zip(nazw[k], v) if a is not None]
    U = [z for z in kand("H", max) if z[1] > max(hi, px)]
    D = [z for z in kand("L", min) if z[1] < min(lo, px)]
    up = (U[0] if U and U[0][0] == "high wczoraj" else min(U, key=lambda z: z[1])) if U else ("high dnia", max(hi, px))
    dn = (D[0] if D and D[0][0] == "low wczoraj" else max(D, key=lambda z: z[1])) if D else ("low dnia", min(lo, px))
    du, dd = max(up[1] - px, 0) / A, max(px - dn[1], 0) / A
    kl = list(T)
    i = max(j for j, k in enumerate(kl) if T[k] <= max(m, 0))
    w = [(kl[i], 1.0)] if i == len(kl) - 1 else [(kl[i], 1 - (m - T[kl[i]]) / (T[kl[i + 1]] - T[kl[i]])), (kl[i + 1], (m - T[kl[i]]) / (T[kl[i + 1]] - T[kl[i]]))]
    mix = lambda f: sum(q * f(P[k]) for k, q in w)
    pu = mix(lambda p: lin(p["race"], [math.log((dd + EPS) / (du + EPS))]))
    pa = mix(lambda p: lin(p["any"], [math.log(min(du, dd) + EPS), math.log(max(du, dd) + EPS)]))
    out = {"px": px, "atr": round(A), "gora": {"nazwa": up[0], "lvl": round(up[1], 2), "pkt": round(up[1] - px), "p": round(pa * pu, 3)},
           "dol": {"nazwa": dn[0], "lvl": round(dn[1], 2), "pkt": round(px - dn[1]), "p": round(pa * (1 - pu), 3)}, "zaden": round(1 - pa, 3),
           "zebrane": [n for n, z in (("high wczoraj", hi >= W.H.iloc[-1]), ("low wczoraj", lo <= W.L.iloc[-1])) if z and len(x)]}
    if m >= 360 and len(x):
        w = [(k, q) for k, q in w if "hod" in P[k]]
        g = lambda z, d: sum(q * lin(P[k][z], [math.log(d + EPS), d]) for k, q in w) / sum(q for _, q in w)
        cz = lambda t: t.tz_localize(NY).tz_convert("UTC").isoformat()
        out["hod"] = {"lvl": hi, "t": cz(x.high.idxmax()), "p": round(g("hod", max(hi - px, 0) / A), 3)}
        out["lod"] = {"lvl": lo, "t": cz(x.low.idxmin()), "p": round(g("lod", max(px - lo, 0) / A), 3)}
    return out


def _licz(p, f):
    v = np.array([float(f[c]) for c in p["F"]] + [f.q30, f.q70], float)
    if not np.isfinite(v).all():
        return None
    z = (v - np.array(p["m"])) / np.array(p["sd"])
    k = len(p["F"])
    mu = p["y0"] + float(z[:k] @ np.array(p["b"]))
    cd = lambda t: float(np.mean([phi((t - mu - r) / 0.12) for r in p["r"]]))
    lg = lambda c: sgm(c[0] + float(z @ np.array(c[1:])))
    return (cd(f.q30) + lg(p["k"])) / 2, (1 - cd(f.q70) + lg(p["d"])) / 2


def _powody(f, s, P, kons):
    j = PC.ORD.index(s)
    pn = PC.ORD[j - 1]
    pn = SES[pn] + ("" if j else " wczoraj")
    W = [("p_waska", f.p1_pr <= .3, f"{pn} była wąska"), ("p_szeroka", f.p1_pr >= .7, f"{pn} była szeroka"),
         ("pre_cicho", f.pre_pr <= .3, "ostatnie godziny przed sesją były ciche"), ("pre_zywo", f.pre_pr >= .7, "ostatnie godziny przed sesją były żywe"),
         ("w_waski", f.w_pr <= .3, "wczorajszy dzień był wąski"), ("w_szeroki", f.w_pr >= .7, "wczorajszy dzień był szeroki"),
         ("vix_n", f.vixpr <= .3, "VIX jest nisko"), ("vix_w", f.vixpr >= .7, "VIX jest wysoko"),
         ("noc_malo", f.zuz_pr <= .3, "od północy rynek mało się ruszał"), ("noc_duzo", f.zuz_pr >= .7, "od północy rynek dużo się ruszał")]
    if s == "asia":
        W += [("pon", f.pon, "to otwarcie tygodnia"), ("fomc_w", f.FOMC_wczoraj, "to noc po decyzji Fed")]
    if s == "lon":
        W += [("dane", f.wazne_dzis, "dziś są ważne dane z USA"), ("pdh", bool(f.noc_pdh), "noc zebrała high wczoraj"), ("pdl", bool(f.noc_pdl), "noc zebrała low wczoraj")]
    if s in ("nyam", "nypm"):
        W += [("fomc", f.FOMC_dzis, "dziś jest decyzja Fed")]
    a, b = (0, 2) if kons else (1, 3)
    C = [(k, t, P[k]) for k, w, t in W if bool(w) and k in P]
    C = sorted((x for x in C if x[2][a] > x[2][b]), key=lambda x: x[2][b] - x[2][a])[:2]
    return [{"txt": t, "p": round(v[a], 2), "baza": round(v[b], 2), "n": int(v[4])} for _, t, v in C]


def wielkosc(s, teraz, vix, v9, v3, ev, P, start):
    """Szansa na konsolidację (dolne 30% z 60 takich sesji) i duży ruch (górne 30%) przed startem każdej sesji."""
    dz = (teraz + pd.Timedelta(hours=6)).normalize()
    c = lambda z: z[z.index < dz].astype(float)
    rel = pd.DataFrame([{"date": pd.Timestamp(e["t"]).tz_convert(NY).date(), "event": DOD.typ(e.get("title"))} for e in ev if DOD.typ(e.get("title"))], columns=["date", "event"])
    T_ = PC.tabela(s, c(vix), c(v9), c(v3), rel, stub=dz).loc[[dz]]
    out = {}
    for sid in PC.ORD:
        f = T_[T_.ses == sid].iloc[0]
        if f.skrocony or f.swieto:
            continue
        z, w = None, None
        for w in (["start"] if teraz >= start[sid] - pd.Timedelta(minutes=10) else []) + ["wczesny"]:
            z = _licz(P["model"][sid][w], f)
            if z:
                break
        if not z:
            continue
        k, d = z
        txt = ("konsolidacja" if k >= .7 else "duży ruch" if d >= .6 else "raczej spokojna" if k >= .5 else "raczej duża" if d >= .45 else "bez wskazówki")
        out[sid] = {"kons": round(k, 2), "duzy": round(d, 2), "txt": txt, "wczesny": w == "wczesny", "test": sid != "nypm",
                    "powody": _powody(f, sid, P["powody"][sid], k >= d) if w == "start" and txt != "bez wskazówki" else []}
    return out


def plan(out, d, now, vixD, vix9D, vix3D, poprzedni=None, params="plan_params.json"):
    """d: zamknięte świece 5m z archiwum i Yahoo (z rolowaniem już naprawionym). poprzedni: plan z ostatniego data.json."""
    now = pd.Timestamp(now)
    teraz = now.tz_convert(NY).tz_localize(None)
    P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), params), encoding="utf-8"))
    dzien = pd.Timestamp(out["date"]).date()
    r = {"date": out["date"], "asof": now.isoformat(), "krotki": KAL.krotki(dzien), "cel": None, "ses": {}, "fomc": DOD.fomc(out.get("events"))}
    if r["krotki"] or KAL.zamkniete(dzien):
        return r
    s = _naiwne(d)
    m = teraz.hour * 60 + teraz.minute
    if (teraz + pd.Timedelta(hours=6)).date() == dzien and (m >= 1080 or m < 780):
        r["cel"] = cele(s, teraz, P["cel"])
    st = {x["id"]: pd.Timestamp(x["start"]).tz_convert(NY).tz_localize(None) for x in out["sessions"]}
    W = wielkosc(s, max(teraz, pd.Timestamp(dzien) - pd.Timedelta(hours=6)), vixD["Close"], vix9D["Close"], vix3D["Close"], out.get("events") or [], P, st)
    stare = (poprzedni or {}).get("ses") or {} if (poprzedni or {}).get("date") == out["date"] else {}
    for x in out["sessions"]:                     # po starcie sesji zostaje prognoza sprzed startu
        i = x["id"]
        v = W.get(i) if x["status"] == "next" else stare.get(i)
        if v:
            r["ses"][i] = v
    return r


def tropy(y, now):
    """Cichy dziennik tropów kierunku: dziś i 3 poprzednie dni (dopisuje wyniki). Świece bez poprawki rolowania, moduł sam je pomija."""
    import dziennik as DZ
    n = pd.Timestamp(now).tz_convert(NY)
    y = y[y.index + pd.Timedelta(minutes=5) <= pd.Timestamp(now)]
    y = y[y.index >= pd.Timestamp(now) - pd.Timedelta(days=130)]
    dz = (n + pd.Timedelta(hours=6)).normalize().tz_localize(None)
    return [w for d in pd.bdate_range(end=dz, periods=4) if not KAL.krotki(d.date()) and not KAL.zamkniete(d.date()) for w in DZ.dziennik(y, d)]


def swieca(out, d, now):
    """Mocna świeca 9:00–10:00 NY (klasa A). Kontrola 24.12.2026, lata bez wybierania (2005–15 i od 05.2025, n=945): 55% wobec 50%."""
    w = next((x for x in out.get("tropy") or [] if x["id"] == "swieca9A" and x["dzien"] == out["date"]), None)
    m = (pd.Timestamp(now).tz_convert(NY) - pd.Timestamp(out["date"]).tz_localize(NY)) / pd.Timedelta(minutes=1)
    if w is None or DOD.fomc(out.get("events")) or not 600 <= m < 960:
        return None
    up = w["kierunek"] > 0
    t = pd.Timestamp(w["zapis"]).tz_localize(NY)
    return {"up": up, "cena": w["cena"], "t": t.tz_convert("UTC").isoformat(), "wazne_do": (t + pd.Timedelta(minutes=30)).tz_convert("UTC").isoformat(),
            "p": 0.58 if up else 0.53, "baza": 0.55 if up else 0.45, "teraz": round(float(d["Close"].iloc[-1]) - w["cena"])}


def zapisz_tropy(state, wpisy):
    """Raz zapisany wpis zostaje; dopisujemy tylko wynik."""
    S = state.setdefault("tropy", {})
    for w in wpisy or []:
        s = S.setdefault(f"{w['dzien']}|{w['id']}", w)
        if s["wynik"] is None and w["wynik"] is not None and w["kierunek"] == s["kierunek"]:
            s["wynik"], s["ruch"] = w["wynik"], w["ruch"]


def attach(out, data, now, poprzedni=None, arch=None):
    """Dokłada out["plan"]. Dłuższa historia: własne archiwum 5m + świeże świece Yahoo."""
    try:
        import predict_levels as pl
        y = data["nq5"]
        if y is None or not len(y):
            return
        if arch and os.path.exists(arch):
            a = pd.read_csv(arch)
            a.index = pd.DatetimeIndex(pd.to_datetime(a.pop(a.columns[0]), utc=True))
            a = a[["Open", "High", "Low", "Close", "Volume"]]
            y = pd.concat([a[a.index < y.index[0]], y.set_axis(y.index.tz_convert("UTC"))[["Open", "High", "Low", "Close", "Volume"]]])
        d, _ = pl.clean_bars(roluj(y.sort_index(), data.get("ndxD")), now, 40000)
        p = plan(out, d, now, data["vixD"], data["vix9D"], data["vix3D"], (poprzedni or {}).get("plan"))
        if (out.get("dane") or {}).get("stan") not in (None, "ok"):
            p["cel"] = None                      # bez świeżych świec nie ma celu ani szans
        out["plan"] = p
        out["tropy"] = tropy(y.sort_index(), now)
        p["swieca"] = swieca(out, d, now)
    except Exception as ex:
        print(f"[warn] plan dnia: {ex!r}", file=sys.stderr)
