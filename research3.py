"""
Badanie edge v3 — nowe hipotezy z literatury (patrz SURVEY.md), NQ / NDX.
Styl jak research2.py: dla każdej hipotezy n, trafność / średnia, baza, z-score całość + obie połowy historii.
ZALICZONA tylko gdy |z| >= 3 i ten sam znak z |z| >= 1.5 w obu połowach.
Wynik: research3.json + research3.md.

Grupy:
  A  dzienne, długa historia (^NDX od 1990, QQQ od 1999, VIX/VIX3M/VIX9D/VVIX, HYG, TLT, ZN, DXY)
     A1 IBS (Pagonidis 2014; Quantpedia OOS 2013-2026)          → kierunek jutro
     A2 Connors RSI(2) + SMA200                                   → kierunek jutro
     A3 premia za wariancję VRP = VIX² − RV²  (Bollerslev-Tauchen-Zhou) → kierunek jutro
     A4 struktura VIX (VIX/VIX3M), VIX9D/VIX, VVIX (Park 2015)  → kierunek jutro
     A5 HAR+VIX (rolling refit) — czy cecha X przewiduje znak RESZTY prognozy zasięgu (wartość dodana ponad model)
     A6 dzień FOMC (pre-FOMC drift; Lucca-Moench 2015; Kurov i in. 2021 — zanik po 2016)
     A7 rebalans funduszy emerytalnych na koniec miesiąca (Harvey, Mazzoleni, Melone 2025, NBER w33554)
     A8 noc vs dzień na QQQ (NY Fed overnight drift; Lou-Polk-Skouras; Akbas i in.) — długa historia
     A9 lead-lag międzyrynkowy (HYG, TLT, DXY, ES vs NQ) → QQQ open→close jutro (bez przecieku 16-17)
     A10 NR7 / inside day (Crabel) → wybicie high/low wczoraj (statystyka do modelu break)
  B  godzinowe NQ=F (730 dni)
     B1 periodyczność sesji (Heston-Korajczyk-Sadka 2010): znak sesji S wczoraj → znak S dziś
     B2 intraday momentum warunkowane gammą (Baltussen-Da-Lammers-Martens 2021): 16:00→15:00 → 15–16
        tylko w dni „ujemnej gammy” (VIX/VIX3M > 0.95 albo duży ruch wczoraj)
     B3 kompresja Azji → zasięg/wybicie w Londynie (praktycy)
     B4 dni makro (NFP / FOMC) → zasięg sesji NY AM / NY PM
     B5 mocny Londyn → kierunek NY AM
"""
import json, math, os, datetime as dt
import numpy as np
import pandas as pd
from bias_engine import dl, NY

OUT = os.path.dirname(os.path.abspath(__file__))
R = []  # wyniki


# ─────────────────────────── statystyka (jak research2) ───────────────────────────
def zp(k, n, p0=0.5):
    return (k / n - p0) / math.sqrt(p0 * (1 - p0) / n) if n and 0 < p0 < 1 else 0.0


def zm(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 and x.std() > 0 else 0.0


def znw(v, mu0, L=5):
    """z z wariancją Newey-West (Bartlett, L lagów) — odporny na skupiska sygnału (np. VRP w top 20% przez tygodnie).
    Informacyjnie: jeśli |z_nw| << |z|, wynik opiera się na kilku epizodach."""
    v = np.asarray(v, float); n = len(v)
    if n < 10:
        return 0.0
    e = v - v.mean()
    var = (e @ e) / n
    for l in range(1, min(L, n - 1) + 1):
        var += 2 * (1 - l / (L + 1)) * (e[l:] @ e[:-l]) / n
    return float((v.mean() - mu0) / math.sqrt(var / n)) if var > 0 else 0.0


def zdiff(v, b):
    """z dla różnicy średnich: v (warunek) vs b (reszta / wszystkie) — Welch."""
    v = np.asarray(v, float); b = np.asarray(b, float)
    v = v[~np.isnan(v)]; b = b[~np.isnan(b)]
    if len(v) < 3 or len(b) < 3:
        return 0.0
    se = math.sqrt(v.var(ddof=1) / len(v) + b.var(ddof=1) / len(b))
    return float((v.mean() - b.mean()) / se) if se > 0 else 0.0


def add(group, name, hit, base=None, extra=None, mean=None, ref=None):
    """hit: lista (data, 0/1); base = trafność bazowa (domyślnie 0.5).
    mean=True: lista (data, wartość) — test średniej vs 0 albo (gdy ref podane) vs średnia ref [(data, wartość)]."""
    hit = [(d, v) for d, v in hit if v is not None and not (isinstance(v, float) and math.isnan(v))]
    n = len(hit)
    if n < 30:
        R.append({"g": group, "name": name, "n": n, "pass": False, "note": "za mało danych"}); return
    hit.sort(key=lambda x: x[0])
    v = np.array([x[1] for x in hit], float)
    h1, h2 = v[: n // 2], v[n // 2:]
    if mean:
        if ref is not None:
            ref = sorted([(d, x) for d, x in ref if x is not None and not (isinstance(x, float) and math.isnan(x))], key=lambda x: x[0])
            split = hit[n // 2][0]
            rv = np.array([x[1] for x in ref], float)
            r1 = np.array([x[1] for x in ref if x[0] < split], float); r2 = np.array([x[1] for x in ref if x[0] >= split], float)
            z, z1, z2 = zdiff(v, rv), zdiff(h1, r1), zdiff(h2, r2)
            res = {"mean": round(float(v.mean()), 4), "m1": round(float(h1.mean()), 4), "m2": round(float(h2.mean()), 4),
                   "ref_mean": round(float(rv.mean()), 4) if len(rv) else None}
        else:
            z, z1, z2 = zm(v), zm(h1), zm(h2)
            res = {"mean": round(float(v.mean()), 4), "m1": round(float(h1.mean()), 4), "m2": round(float(h2.mean()), 4), "z_nw": round(znw(v, 0.0), 2)}
    else:
        p0 = 0.5 if base is None else float(base)
        z, z1, z2 = zp(v.sum(), n, p0), zp(h1.sum(), len(h1), p0), zp(h2.sum(), len(h2), p0)
        res = {"hit": round(float(v.mean()), 4), "h1": round(float(h1.mean()), 4), "h2": round(float(h2.mean()), 4), "base": round(p0, 4),
               "z_nw": round(znw(v, p0), 2)}
    ok = abs(z) >= 3 and np.sign(z1) == np.sign(z2) == np.sign(z) and min(abs(z1), abs(z2)) >= 1.5
    row = {"g": group, "name": name, "n": n, "z": round(z, 2), "z1": round(z1, 2), "z2": round(z2, 2), "pass": bool(ok),
           "from": str(hit[0][0])[:10], "to": str(hit[-1][0])[:10], **res}
    if extra: row.update(extra)
    R.append(row)


def stat(group, name, vals, extra=None, base=None, minn=30):
    """tylko statystyka opisowa (bez testu PASS) — np. częstość wybicia (efekt mechaniczny), do kalibracji modeli.
    base: opcjonalnie stopa bazowa do porównania (raportowana z z-score, ale bez PASS)."""
    vals = [(d, v) for d, v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if len(vals) < minn:
        R.append({"g": group, "name": name, "n": len(vals), "pass": False, "note": "za mało danych"}); return
    vals.sort(key=lambda x: x[0]); v = np.array([x[1] for x in vals], float)
    row = {"g": group, "name": name, "n": len(v), "hit": round(float(v.mean()), 4), "h1": round(float(v[:len(v)//2].mean()), 4),
           "h2": round(float(v[len(v)//2:].mean()), 4), "pass": False, "stat": True, "from": str(vals[0][0])[:10], "to": str(vals[-1][0])[:10]}
    if base is not None:
        row["base"] = round(float(base), 4); row["zs"] = round(zp(v.sum(), len(v), base), 2)
    if extra: row.update(extra)
    R.append(row)


def pairs(idx, vals, mask=None):
    idx = list(idx); vals = np.asarray(vals, float)
    if mask is None:
        mask = np.ones(len(vals), bool)
    mask = np.asarray(mask, bool) & ~np.isnan(vals)
    return [(idx[i], float(vals[i])) for i in np.where(mask)[0]]


def rank_roll(s, win=252, minp=120):
    """percentyl bieżącej wartości względem ostatnich `win` obserwacji (bez patrzenia w przyszłość)."""
    return s.rolling(win, min_periods=minp).apply(lambda a: (a[:-1] < a[-1]).mean() if len(a) > 1 else np.nan, raw=True)


def daily(sym, start=None):
    d = dl(sym, "max", "1d")
    if d is None or d.empty:
        return pd.DataFrame()
    d = d[~d.index.duplicated()].sort_index()
    if start:
        d = d[d.index >= start]
    return d


# ─────────────────────────── kalendarz makro ───────────────────────────
FOMC = """
2010-01-27 2010-03-16 2010-04-28 2010-06-23 2010-08-10 2010-09-21 2010-11-03 2010-12-14
2011-01-26 2011-03-15 2011-04-27 2011-06-22 2011-08-09 2011-09-21 2011-11-02 2011-12-13
2012-01-25 2012-03-13 2012-04-25 2012-06-20 2012-08-01 2012-09-13 2012-10-24 2012-12-12
2013-01-30 2013-03-20 2013-05-01 2013-06-19 2013-07-31 2013-09-18 2013-10-30 2013-12-18
2014-01-29 2014-03-19 2014-04-30 2014-06-18 2014-07-30 2014-09-17 2014-10-29 2014-12-17
2015-01-28 2015-03-18 2015-04-29 2015-06-17 2015-07-29 2015-09-17 2015-10-28 2015-12-16
2016-01-27 2016-03-16 2016-04-27 2016-06-15 2016-07-27 2016-09-21 2016-11-02 2016-12-14
2017-02-01 2017-03-15 2017-05-03 2017-06-14 2017-07-26 2017-09-20 2017-11-01 2017-12-13
2018-01-31 2018-03-21 2018-05-02 2018-06-13 2018-08-01 2018-09-26 2018-11-08 2018-12-19
2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11
2020-01-29 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16
2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09
"""
FOMC_D = sorted(dt.date.fromisoformat(x) for x in FOMC.split())


def nfp_dates(y0=1994, y1=2027):
    """przybliżenie BLS: 3. piątek po sobocie tygodnia referencyjnego (tydzień z 12. dniem miesiąca).
    Nie uwzględnia wyjątków (grudzień/styczeń, shutdowny 2013 i 2025) — szum, nie przeciek."""
    out = []
    for y in range(y0, y1 + 1):
        for m in range(1, 13):
            d12 = dt.date(y, m, 12)
            sat = d12 + dt.timedelta(days=(5 - d12.weekday()) % 7)
            out.append(sat + dt.timedelta(days=6 + 14))
    return sorted(out)


NFP_D = nfp_dates()


def opex_mask(idx):
    return (idx.weekday == 4) & (idx.day >= 15) & (idx.day <= 21)


# ═══════════════════════════ A. DZIENNE ═══════════════════════════
def part_a():
    D = daily("^NDX", "1990-01-01")
    if D.empty:
        return
    D["r"] = D["Close"].pct_change() * 100
    D["fwd"] = D["r"].shift(-1)                      # zwrot JUTRO (close→close)
    D["up1"] = (D["fwd"] > 0).astype(float).where(D["fwd"].notna())
    D = D.dropna(subset=["r"])
    idx = D.index
    base = float(D["up1"].mean())

    # A1 IBS
    hl = (D["High"] - D["Low"])
    ibs = ((D["Close"] - D["Low"]) / hl).where(hl > 0)
    for lo, hi, nm in ((0, 0.1, "IBS < 0.10"), (0, 0.2, "IBS < 0.20"), (0.8, 1.01, "IBS > 0.80"), (0.9, 1.01, "IBS > 0.90")):
        m = (ibs >= lo) & (ibs < hi)
        add("A1 IBS (Pagonidis)", f"{nm} dziś → NDX rośnie jutro", pairs(idx, D["up1"], m), base)
    sma200 = D["Close"].rolling(200).mean()
    m = (ibs < 0.2) & (D["Close"] > sma200)
    add("A1 IBS (Pagonidis)", "IBS < 0.20 i close > SMA200 → rośnie jutro", pairs(idx, D["up1"], m), base)

    # A2 RSI(2)
    d = D["Close"].diff()
    up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi2 = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    add("A2 RSI(2) (Connors)", "RSI2 < 10 i close > SMA200 → rośnie jutro", pairs(idx, D["up1"], (rsi2 < 10) & (D["Close"] > sma200)), base)
    add("A2 RSI(2) (Connors)", "RSI2 < 10 i close < SMA200 → rośnie jutro", pairs(idx, D["up1"], (rsi2 < 10) & (D["Close"] < sma200)), base)
    add("A2 RSI(2) (Connors)", "RSI2 > 90 i close < SMA200 → rośnie jutro (oczek. mniej)", pairs(idx, D["up1"], (rsi2 > 90) & (D["Close"] < sma200)), base)
    add("A2 RSI(2) (Connors)", "RSI2 < 10 → średni zwrot jutro % vs pozostałe dni", pairs(idx, D["fwd"], rsi2 < 10), mean=True,
        ref=pairs(idx, D["fwd"], rsi2 >= 10))

    # dane zmienności
    def al(sym, start=None):
        x = daily(sym, start)
        return x["Close"].reindex(idx).ffill(limit=3) if not x.empty else pd.Series(np.nan, index=idx)
    vix, vix3m, vix9d, vvix = al("^VIX"), al("^VIX3M"), al("^VIX9D"), al("^VVIX")

    # A3 VRP (BTZ): VIX² − RV21² (annualizowane, w pkt²)
    rv21 = (np.log(D["Close"]).diff().rolling(21).std() * math.sqrt(252) * 100)
    vrp = vix ** 2 - rv21 ** 2
    vrk = rank_roll(vrp)
    add("A3 VRP", "VRP (VIX²−RV²) w górnych 20% roku → NDX rośnie jutro", pairs(idx, D["up1"], vrk > 0.8), base)
    add("A3 VRP", "VRP w dolnych 20% (RV > implikowana) → NDX rośnie jutro", pairs(idx, D["up1"], vrk < 0.2), base)
    add("A3 VRP", "VRP < 0 → średni zwrot jutro % vs reszta", pairs(idx, D["fwd"], vrp < 0), mean=True, ref=pairs(idx, D["fwd"], vrp >= 0))

    # A4 struktura terminowa VIX, VIX9D, VVIX → kierunek
    ts = vix / vix3m
    add("A4 VIX struktura", "VIX/VIX3M > 1 (backwardation) → NDX rośnie jutro", pairs(idx, D["up1"], ts > 1), base)
    add("A4 VIX struktura", "VIX/VIX3M < 0.80 (głębokie contango) → NDX rośnie jutro", pairs(idx, D["up1"], ts < 0.8), base)
    tsch = ts.diff()
    tk = rank_roll(tsch)
    add("A4 VIX struktura", "skok VIX/VIX3M w górnych 10% (nagły strach) → rośnie jutro", pairs(idx, D["up1"], tk > 0.9), base)
    s9 = vix9d / vix
    add("A4 VIX struktura", "VIX9D/VIX > 1.1 → NDX rośnie jutro", pairs(idx, D["up1"], s9 > 1.1), base)
    add("A4 VIX struktura", "VIX9D/VIX < 0.85 → NDX rośnie jutro", pairs(idx, D["up1"], s9 < 0.85), base)
    vk = rank_roll(vvix / vix)
    add("A4 VVIX (Park)", "VVIX/VIX w górnych 20% → NDX rośnie jutro", pairs(idx, D["up1"], vk > 0.8), base)
    vch = rank_roll(vvix.pct_change())
    add("A4 VVIX (Park)", "skok VVIX w górnych 10% → NDX rośnie jutro", pairs(idx, D["up1"], vch > 0.9), base)
    # VVIX → 5 dni (nienakładające się okna: co 5. sesja)
    f5 = (D["Close"].shift(-5) / D["Close"] - 1) * 100
    every5 = np.arange(len(idx)) % 5 == 0
    add("A4 VVIX (Park)", "VVIX/VIX górne 20% → zwrot 5 dni % vs reszta (co 5. sesja)", pairs(idx, f5, every5 & (vk > 0.8)), mean=True,
        ref=pairs(idx, f5, every5 & (vk <= 0.8)))

    # A5 wartość dodana ponad HAR+VIX: reszta prognozy log(H/L)
    rng = np.log(D["High"] / D["Low"]).where(D["High"] > D["Low"])
    F = pd.DataFrame({"y": rng, "d1": rng.shift(1), "w": rng.shift(1).rolling(5).mean(), "m": rng.shift(1).rolling(22).mean(),
                      "v": (vix / 100 / math.sqrt(252)).shift(1)}, index=idx)
    F = F[F.index >= "1995-01-01"]
    ok = F.notna().all(axis=1).values
    Fo = F[ok]
    pred = pd.Series(np.nan, index=Fo.index)
    step, first = 63, 750
    for k in range(first, len(Fo), step):
        tr = Fo.iloc[:k]; te = Fo.iloc[k:k + step]
        X = np.c_[np.ones(len(tr)), tr[["d1", "w", "m", "v"]].values]
        b = np.linalg.lstsq(X, tr["y"].values, rcond=None)[0]
        pred.iloc[k:k + step] = np.c_[np.ones(len(te)), te[["d1", "w", "m", "v"]].values] @ b
    res = (Fo["y"] - pred).reindex(idx)
    pos = (res > 0).astype(float).where(res.notna())
    rbase = float(pos.mean()) if pos.notna().any() else 0.5
    R.append({"g": "A5 zasięg ponad HAR+VIX", "name": "baza: odsetek dni z zasięgiem powyżej prognozy HAR+VIX (rolling refit)",
              "n": int(pos.notna().sum()), "hit": round(rbase, 4), "pass": False, "stat": True})
    lag = lambda s: s.shift(1)  # cechy znane przed sesją
    nr7 = (rng <= rng.rolling(7).min())
    inside = (D["High"] < D["High"].shift(1)) & (D["Low"] > D["Low"].shift(1))
    fomc = pd.Series([x in set(FOMC_D) for x in idx.date], index=idx)
    nfp = pd.Series([x in set(NFP_D) for x in idx.date], index=idx)
    feats = {
        "VIX9D/VIX > 1 wczoraj": lag(s9 > 1),
        "VIX9D/VIX < 0.85 wczoraj": lag(s9 < 0.85),
        "VIX/VIX3M > 1 wczoraj": lag(ts > 1),
        "VVIX/VIX w górnych 20% wczoraj": lag(vk > 0.8),
        "VRP < 0 wczoraj (RV > IV)": lag(vrp < 0),
        "VRP w górnych 20% wczoraj": lag(vrk > 0.8),
        "NR7 wczoraj (Crabel)": lag(nr7),
        "inside day wczoraj": lag(inside),
        "dzień FOMC": fomc,
        "dzień po FOMC": fomc.shift(1),
        "dzień NFP (przybl.)": nfp,
        "OPEX (3. piątek)": pd.Series(opex_mask(idx), index=idx),
        "poniedziałek": pd.Series(idx.weekday == 0, index=idx),
        "|zwrot wczoraj| > 2% (szok)": lag(D["r"].abs() > 2),
    }
    for nm, m in feats.items():
        m = m.fillna(False).astype(bool)
        add("A5 zasięg ponad HAR+VIX", f"{nm} → zasięg dnia powyżej prognozy HAR+VIX", pairs(idx, pos, m), rbase)
    add("A5 zasięg ponad HAR+VIX", "dzień FOMC → średnia reszta log-zasięgu vs pozostałe", pairs(idx, res, fomc), mean=True,
        ref=pairs(idx, res, ~fomc))
    add("A5 zasięg ponad HAR+VIX", "dzień NFP → średnia reszta log-zasięgu vs pozostałe", pairs(idx, res, nfp), mean=True,
        ref=pairs(idx, res, ~nfp))

    # A6 FOMC — kierunek
    up0 = (D["r"] > 0).astype(float)
    base0 = float(up0.mean())
    add("A6 FOMC", "dzień FOMC → NDX rośnie (close→close)", pairs(idx, up0, fomc), base0)
    pre = fomc.shift(-1).fillna(False).astype(bool)
    add("A6 FOMC", "dzień przed FOMC → NDX rośnie", pairs(idx, up0, pre), base0)
    add("A6 FOMC", "dzień FOMC → średni zwrot % vs inne dni", pairs(idx, D["r"], fomc), mean=True, ref=pairs(idx, D["r"], ~fomc))
    add("A6 FOMC", "dzień NFP → NDX rośnie", pairs(idx, up0, nfp), base0)

    # A10 NR7 / inside day → wybicie high/low wczoraj (statystyki do modelu break)
    brk = ((D["High"] > D["High"].shift(1)) | (D["Low"] < D["Low"].shift(1))).astype(float)
    both = ((D["High"] > D["High"].shift(1)) & (D["Low"] < D["Low"].shift(1))).astype(float)
    bb = float(brk.mean()); b2 = float(both.mean())
    stat("A10 NR7/inside (Crabel)", "baza: dzień wybija high LUB low wczoraj", pairs(idx, brk))
    # efekt mechaniczny (wąski zakres łatwiej wybić) — tylko statystyka do modelu break, bez PASS
    stat("A10 NR7/inside (Crabel)", "[mech.] po NR7 → wybicie high lub low wczoraj", pairs(idx, brk, lag(nr7).fillna(False)), base=bb)
    stat("A10 NR7/inside (Crabel)", "[mech.] po NR7 → wybicie OBU stron (outside day)", pairs(idx, both, lag(nr7).fillna(False)), base=b2)
    stat("A10 NR7/inside (Crabel)", "[mech.] po inside day → wybicie OBU stron", pairs(idx, both, lag(inside).fillna(False)), base=b2)
    add("A10 NR7/inside (Crabel)", "po NR7 → NDX rośnie (kierunek)", pairs(idx, up0, lag(nr7).fillna(False)), base0)
    rngA = (D["High"] / D["Low"] - 1)
    big = (rngA > rngA.rolling(20).median().shift(1)).astype(float).where(rngA.rolling(20).median().shift(1).notna())
    bbig = float(big.mean())
    add("A10 NR7/inside (Crabel)", "po NR7 → zasięg > mediany 20 dni", pairs(idx, big, lag(nr7).fillna(False)), bbig)

    # A7 rebalans emerytalny (Harvey i in.): MTD akcje − obligacje do 4. sesji przed końcem → 3 ostatnie sesje miesiąca
    tlt = daily("TLT")
    if not tlt.empty:
        tl = tlt["Close"].reindex(idx).ffill(limit=3)
        ym = idx.year * 12 + idx.month
        rows, rows_nx = [], []
        for g in sorted(set(ym)):
            ii = np.where(ym == g)[0]
            if len(ii) < 12 or ii[0] == 0:
                continue
            s0 = ii[0] - 1                       # zamknięcie poprzedniego miesiąca
            sig_i = ii[-4]                        # 4. sesja od końca
            e_i = ii[-1]
            if np.isnan(tl.iloc[s0]) or np.isnan(tl.iloc[sig_i]):
                continue
            eq = D["Close"].iloc[sig_i] / D["Close"].iloc[s0] - 1
            bd = tl.iloc[sig_i] / tl.iloc[s0] - 1
            tgt = (D["Close"].iloc[e_i] / D["Close"].iloc[sig_i] - 1) * 100
            rows.append((idx[e_i], eq - bd, tgt))
            if e_i + 3 < len(idx):
                rows_nx.append((idx[e_i], eq - bd, (D["Close"].iloc[e_i + 3] / D["Close"].iloc[e_i] - 1) * 100))
        if rows:
            sp = np.array([r[1] for r in rows]); thr = np.nanmedian(np.abs(sp))
            sel = [(r[0], float(np.sign(r[2]) == -np.sign(r[1]))) for r in rows if abs(r[1]) > thr]
            add("A7 rebalans miesięczny", "duża różnica akcje−obligacje MTD → 3 ostatnie sesje odwrotnie (trafność)", sel)
            add("A7 rebalans miesięczny", "sygnał × zwrot (−sign(MTD spread)·zwrot 3 ost. sesji, %)",
                [(r[0], -np.sign(r[1]) * r[2]) for r in rows], mean=True)
            add("A7 rebalans miesięczny", "odbicie: −sign(spread)·zwrot 3 pierwszych sesji nowego miesiąca (oczek. <0)",
                [(r[0], -np.sign(r[1]) * r[2]) for r in rows_nx], mean=True)

    # A8 noc vs dzień (QQQ od 1999: close→open i open→close)
    Q = daily("QQQ", "1999-04-01")
    if not Q.empty:
        Q = Q[(Q["Open"] > 0)]
        on = (Q["Open"] / Q["Close"].shift(1) - 1) * 100
        ic = (Q["Close"] / Q["Open"] - 1) * 100
        cc = (Q["Close"] / Q["Close"].shift(1) - 1) * 100
        qi = Q.index
        on_up = (on > 0).astype(float).where(on.notna())
        bon = float(on_up.mean())
        stat("A8 noc/dzień (QQQ)", "baza: noc (close→open) rośnie", pairs(qi, on_up))
        add("A8 noc/dzień (QQQ)", "po spadku dnia (close→close) noc rośnie", pairs(qi, on_up, (cc.shift(1) < 0)), bon)
        add("A8 noc/dzień (QQQ)", "po spadku > 1% noc rośnie", pairs(qi, on_up, (cc.shift(1) < -1)), bon)
        add("A8 noc/dzień (QQQ)", "po spadku dnia → średni zwrot nocy % vs po wzroście", pairs(qi, on, cc.shift(1) < 0), mean=True,
            ref=pairs(qi, on, cc.shift(1) >= 0))
        rev = (np.sign(ic) == -np.sign(on)).astype(float).where((on != 0) & (ic != 0) & on.notna())
        add("A8 noc/dzień (QQQ)", "luka > +0.5% → sesja open→close spada (odwrócenie)", pairs(qi, (ic < 0).astype(float), on > 0.5),
            float((ic < 0).mean()))
        add("A8 noc/dzień (QQQ)", "luka < −0.5% → sesja open→close rośnie (odwrócenie)", pairs(qi, (ic > 0).astype(float), on < -0.5),
            float((ic > 0).mean()))
        add("A8 noc/dzień (QQQ)", "wszystkie dni: znak dnia przeciwny do znaku nocy", pairs(qi, rev))
        # Lou-Polk-Skouras na poziomie indeksu: noc wczoraj → noc dziś (persistencja), dzień wczoraj → dzień dziś
        add("A8 noc/dzień (QQQ)", "znak nocy wczoraj = znak nocy dziś", pairs(qi, (np.sign(on) == np.sign(on.shift(1))).astype(float).where(on.shift(1).notna())))
        add("A8 noc/dzień (QQQ)", "znak sesji dziennej wczoraj = znak sesji dziś", pairs(qi, (np.sign(ic) == np.sign(ic.shift(1))).astype(float).where(ic.shift(1).notna())))
        # A9 lead-lag → QQQ open→close jutro (sygnał z dnia t, cel w całości po nim)
        icn = ic.shift(-1); upn = (icn > 0).astype(float).where(icn.notna()); bq = float(upn.mean())
        for sym, nm in (("HYG", "HYG (kredyt HY)"), ("TLT", "TLT (obligacje)"), ("DX-Y.NYB", "DXY (dolar)"), ("^VIX", "VIX")):
            x = daily(sym)
            if x.empty:
                continue
            xr = x["Close"].pct_change().reindex(qi)
            # reszta względem QQQ (beta rolling 60 d)
            cov = xr.rolling(60).cov(cc / 100); var = (cc / 100).rolling(60).var()
            resid = xr - (cov / var).shift(1) * cc / 100
            rk = rank_roll(resid)
            add("A9 lead-lag → QQQ jutro open→close", f"{nm}: reszta wzgl. QQQ w górnych 20% dziś → QQQ rośnie jutro", pairs(qi, upn, rk > 0.8), bq)
            add("A9 lead-lag → QQQ jutro open→close", f"{nm}: reszta wzgl. QQQ w dolnych 20% dziś → QQQ rośnie jutro", pairs(qi, upn, rk < 0.2), bq)
        es = daily("ES=F"); nq = daily("NQ=F")
        if not es.empty and not nq.empty:
            rel = (nq["Close"].pct_change() - es["Close"].pct_change()).reindex(qi)
            rk = rank_roll(rel)
            add("A9 lead-lag → QQQ jutro open→close", "NQ silniejszy od ES (górne 20%) dziś → QQQ rośnie jutro", pairs(qi, upn, rk > 0.8), bq)
            add("A9 lead-lag → QQQ jutro open→close", "NQ słabszy od ES (dolne 20%) dziś → QQQ rośnie jutro", pairs(qi, upn, rk < 0.2), bq)


# ═══════════════════════════ B. GODZINOWE NQ ═══════════════════════════
SESS = {"asia": (18, 24), "london": (2, 5), "nyam": (9, 12), "nypm": (13, 16)}  # godziny startu barów 1h (NY)


def session_table(h):
    """dla każdego dnia handlowego: open/close/high/low każdej sesji (bary 1h, etykieta = start baru)."""
    h = h[~h.index.duplicated()].sort_index()
    hr = h.index.hour
    td = pd.Series(h.index.date, index=h.index)
    nxt = pd.to_datetime(td) + pd.Timedelta(days=1)
    tday = np.where(hr >= 18, nxt.dt.date.values, td.values)
    lab = np.full(len(h), "", dtype=object)
    for s, (a, b) in SESS.items():
        lab[(hr >= a) & (hr < b)] = s
    x = h.assign(td=tday, s=lab)
    x = x[x["s"] != ""]
    g = x.groupby(["td", "s"])
    T = pd.DataFrame({"o": g["Open"].first(), "c": g["Close"].last(), "hi": g["High"].max(), "lo": g["Low"].min(), "nb": g["Open"].size()})
    T = T.unstack("s")
    T.index = pd.to_datetime(T.index)
    T = T[T.index.weekday < 5]
    return T


def part_b():
    h = dl("NQ=F", "730d", "1h")
    if h is None or h.empty:
        return
    h = h.tz_convert(NY) if h.index.tz is not None else h.tz_localize("UTC").tz_convert(NY)
    T = session_table(h)
    if T.empty:
        return
    need = {"asia": 4, "london": 2, "nyam": 2, "nypm": 2}
    ret, rng, ok = {}, {}, {}
    for s in SESS:
        if ("o", s) not in T:
            return
        ok[s] = (T[("nb", s)] >= need[s]).values
        ret[s] = np.where(ok[s], (T[("c", s)] / T[("o", s)] - 1).values, np.nan)
        rng[s] = np.where(ok[s], ((T[("hi", s)] - T[("lo", s)]) / T[("o", s)]).values, np.nan)
    di = T.index
    sg = np.sign

    # B1 periodyczność sesji
    for s, nm in (("asia", "Azja"), ("london", "Londyn"), ("nyam", "NY AM"), ("nypm", "NY PM")):
        r = pd.Series(ret[s], index=di)
        same = (sg(r) == sg(r.shift(1))).astype(float).where(r.notna() & r.shift(1).notna() & (r != 0))
        add("B1 periodyczność sesji (HKS 2010)", f"{nm}: znak wczoraj = znak dziś", pairs(di, same))
        m5 = r.shift(1).rolling(5, min_periods=4).sum()
        same5 = (sg(r) == sg(m5)).astype(float).where(r.notna() & m5.notna() & (r != 0))
        add("B1 periodyczność sesji (HKS 2010)", f"{nm}: znak sumy 5 poprzednich dni = znak dziś", pairs(di, same5))

    # B2 intraday momentum warunkowane gammą: wczoraj 16:00 → 15:00 przewiduje 15:00–16:00
    hh = h[~h.index.duplicated()]
    o15 = {}; c16 = {}
    for ts, row in hh[hh.index.hour == 15].iterrows():
        o15[ts.date()] = float(row["Open"]); c16[ts.date()] = float(row["Close"])
    days = sorted(o15)
    rows = []
    for i in range(1, len(days)):
        d, p = days[i], days[i - 1]
        if (d - p).days > 4:
            continue
        pre = (o15[d] / c16[p] - 1); last = (c16[d] / o15[d] - 1)
        rows.append((pd.Timestamp(d), pre, last))
    if rows:
        Z = pd.DataFrame(rows, columns=["d", "pre", "last"]).set_index("d")
        hit = (sg(Z["pre"]) == sg(Z["last"])).astype(float).where((Z["pre"] != 0) & (Z["last"] != 0))
        vix = dl("^VIX", "3y", "1d"); v3 = dl("^VIX3M", "3y", "1d")
        add("B2 momentum × gamma (Baltussen 2021)", "wszystkie dni: 16:00→15:00 przewiduje 15–16", pairs(Z.index, hit))
        if not vix.empty and not v3.empty:
            tsr = (vix["Close"] / v3["Close"]).shift(1).reindex(Z.index)  # znane przed sesją
            neg = tsr > 0.95
            add("B2 momentum × gamma (Baltussen 2021)", "„ujemna gamma” (VIX/VIX3M wczoraj > 0.95) → kontynuacja w 15–16", pairs(Z.index, hit, neg))
            add("B2 momentum × gamma (Baltussen 2021)", "„dodatnia gamma” (VIX/VIX3M wczoraj < 0.85) → kontynuacja w 15–16", pairs(Z.index, hit, tsr < 0.85))
        bigm = Z["pre"].abs() > Z["pre"].abs().rolling(60, min_periods=30).quantile(0.75).shift(1)
        add("B2 momentum × gamma (Baltussen 2021)", "duży ruch do 15:00 (górne 25%) → kontynuacja 15–16 (LETF rebalans)", pairs(Z.index, hit, bigm))

    # B3 kompresja Azji → Londyn
    ra = pd.Series(rng["asia"], index=di); rl = pd.Series(rng["london"], index=di)
    qa = ra.rolling(40, min_periods=20).quantile(0.3).shift(1)
    ml = rl.rolling(40, min_periods=20).median().shift(1)
    lbig = (rl > ml).astype(float).where(rl.notna() & ml.notna())
    add("B3 Azja → Londyn", "wąska Azja (dolne 30%) → zasięg Londynu > mediany", pairs(di, lbig, ra < qa), float(lbig.mean()))
    br = ((T[("hi", "london")] > T[("hi", "asia")]) | (T[("lo", "london")] < T[("lo", "asia")])).astype(float).where(pd.Series(ok["london"] & ok["asia"], index=di))
    stat("B3 Azja → Londyn", "baza: Londyn wybija high lub low Azji", pairs(di, br))
    stat("B3 Azja → Londyn", "[mech.] wąska Azja → Londyn wybija high/low Azji", pairs(di, br, ra < qa), base=float(br.mean()))
    # kierunek wybicia: Azja up → Londyn wybija high?
    bh = (T[("hi", "london")] > T[("hi", "asia")]).astype(float).where(pd.Series(ok["london"] & ok["asia"], index=di))
    # mechaniczne (Azja w górę = zamknięcie bliżej high) — statystyka do modelu break
    stat("B3 Azja → Londyn", "[mech.] Azja rosła → Londyn wybija high Azji", pairs(di, bh, pd.Series(ret["asia"], index=di) > 0), base=float(bh.mean()))
    # niemechaniczne: Azja rosła i zamknęła w dolnej połowie zakresu (oddała) → Londyn wybija high?
    pos_a = ((T[("c", "asia")] - T[("lo", "asia")]) / (T[("hi", "asia")] - T[("lo", "asia")])).values
    add("B3 Azja → Londyn", "kierunek Londynu = kierunek Azji", pairs(di, (sg(ret["london"]) == sg(ret["asia"])).astype(float),
        ~np.isnan(ret["london"]) & ~np.isnan(ret["asia"]) & (ret["london"] != 0)))
    add("B3 Azja → Londyn", "Azja zamknięta w górnych 20% zakresu → Londyn rośnie", pairs(di, (ret["london"] > 0).astype(float),
        (pos_a > 0.8) & ~np.isnan(ret["london"])))

    # B4 dni makro → zasięg sesji NY
    fset, nset = set(FOMC_D), set(NFP_D)
    for s, nm in (("nyam", "NY AM"), ("nypm", "NY PM")):
        rr = pd.Series(rng[s], index=di)
        md = rr.rolling(40, min_periods=20).median().shift(1)
        big = (rr > md).astype(float).where(rr.notna() & md.notna())
        b0 = float(big.mean())
        fm = np.array([x.date() in fset for x in di]); nm_ = np.array([x.date() in nset for x in di])
        # tylko ~16 FOMC i ~24 NFP w 730 dniach → statystyka (n<30 nie może być testem); test dzienny w A5
        stat("B4 dni makro → zasięg sesji", f"dzień FOMC → zasięg {nm} > mediany 40 dni", pairs(di, big, fm), base=b0, minn=10)
        stat("B4 dni makro → zasięg sesji", f"dzień NFP → zasięg {nm} > mediany 40 dni", pairs(di, big, nm_), base=b0, minn=10)
        rel = rr / md
        stat("B4 dni makro → zasięg sesji", f"dzień NFP → średni zasięg {nm} / mediana (×)", pairs(di, rel, nm_), minn=10)
        stat("B4 dni makro → zasięg sesji", f"dzień FOMC → średni zasięg {nm} / mediana (×)", pairs(di, rel, fm), minn=10)

    # B5 mocny Londyn → kierunek NY AM
    rlo = pd.Series(ret["london"], index=di); rny = pd.Series(ret["nyam"], index=di)
    strong = rlo.abs() > rlo.abs().rolling(40, min_periods=20).quantile(0.7).shift(1)
    cont = (sg(rlo) == sg(rny)).astype(float).where(rlo.notna() & rny.notna() & (rny != 0))
    add("B5 Londyn → NY AM", "mocny Londyn (górne 30%) → NY AM w tę samą stronę", pairs(di, cont, strong))
    add("B5 Londyn → NY AM", "wszystkie dni: Londyn → NY AM w tę samą stronę", pairs(di, cont))


def write(out):
    json.dump(out, open(os.path.join(OUT, "research3.json"), "w"), ensure_ascii=False, indent=1, default=str)
    L = ["# Badanie edge v3 — nowe hipotezy (patrz SURVEY.md)", "",
         f"_{out['generated_utc']} UTC_ · zaliczona = |z|≥3 i ten sam kierunek z |z|≥1.5 w obu połowach historii · "
         f"testów: {out['n_tests']} · zaliczonych: {out['n_pass']} · oczekiwane fałszywe przy H0 ≈ {out['expected_false']}", ""]
    g0 = None
    for r in R:
        if r["g"] != g0:
            g0 = r["g"]; L += ["", f"## {g0}", "", "| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |", "|---|---|---|---|---|---|---|"]
        zz = f"{r.get('z', '')} ({r.get('z1', '')}/{r.get('z2', '')})" + (f" [{r['z_nw']}]" if "z_nw" in r else "") if "z" in r else (f"stat, z={r['zs']}" if "zs" in r else "stat")
        if "hit" in r:
            L.append(f"| {r['name']} | {r['n']} | {r['hit']:.1%}" + (f" (baza {r['base']:.1%})" if "base" in r else "") +
                     f" | {r.get('h1', 0):.1%} | {r.get('h2', 0):.1%} | {zz} | {'✓' if r['pass'] else ''} |")
        elif "mean" in r:
            ref = f" (ref {r['ref_mean']})" if r.get("ref_mean") is not None else ""
            L.append(f"| {r['name']} | {r['n']} | {r['mean']}{ref} | {r['m1']} | {r['m2']} | {zz} | {'✓' if r['pass'] else ''} |")
        else:
            L.append(f"| {r['name']} | {r['n']} | {r.get('note', '')} | | | | |")
    open(os.path.join(OUT, "research3.md"), "w").write("\n".join(L) + "\n")
    return L


def main():
    R.clear()
    for f in (part_a, part_b):
        try:
            f()
        except Exception as e:
            import traceback; traceback.print_exc()
            R.append({"g": "błąd", "name": f.__name__, "note": str(e), "pass": False, "n": 0})
    tests = [r for r in R if "z" in r]
    out = {"generated_utc": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds"),
           "n_tests": len(tests), "n_pass": sum(r["pass"] for r in tests),
           "expected_false": round(len(tests) * 0.002, 2), "results": R}
    L = write(out)
    print("\n".join(L))
    return out


if __name__ == "__main__":
    main()
