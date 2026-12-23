"""
Badanie edge v2 — testy hipotez z literatury i od innych traderów (NQ).
Każda hipoteza: liczba przypadków, trafność / średnia, z-score, stabilność w dwóch połowach historii.
ZALICZONA tylko gdy: |z| >= 3 (całość) i ten sam znak z |z| >= 1.5 w obu połowach.
Wynik: research2.json + research2.md (uruchamiane w GitHub Actions: research2.yml).
"""
import json, math, os, sys, datetime as dt
import numpy as np
import pandas as pd
from bias_engine import dl, NY

OUT = os.path.dirname(os.path.abspath(__file__))
R = []  # wyniki


def zp(k, n, p0=0.5):
    return (k / n - p0) / math.sqrt(p0 * (1 - p0) / n) if n and 0 < p0 < 1 else 0.0


def zm(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 and x.std() > 0 else 0.0


def add(group, name, hit, base=None, extra=None, mean=None):
    """hit: lista (data, 0/1) albo dla średnich: lista (data, wartość) z mean=True"""
    hit = [(d, v) for d, v in hit if v is not None and not (isinstance(v, float) and math.isnan(v))]
    n = len(hit)
    if n < 30:
        R.append({"g": group, "name": name, "n": n, "pass": False, "note": "za mało danych"}); return
    hit.sort(key=lambda x: x[0])
    v = np.array([x[1] for x in hit], float)
    h1, h2 = v[: n // 2], v[n // 2:]
    # AUDIT FIX: próbki z kolejnych dni bywają skorelowane (np. epizody VIX>VIX3M) → z liczone na efektywnym n
    rho = float(pd.Series(v).autocorr(1)) if n > 10 and np.std(v) > 0 else 0.0
    rho = 0.0 if math.isnan(rho) else max(0.0, rho)
    infl = math.sqrt((1 + rho) / (1 - rho)) if rho < 0.95 else 10.0
    if mean:
        z, z1, z2 = zm(v), zm(h1), zm(h2)
        res = {"mean": round(float(v.mean()), 4), "m1": round(float(h1.mean()), 4), "m2": round(float(h2.mean()), 4)}
    else:
        p0 = 0.5 if base is None else base
        z, z1, z2 = zp(v.sum(), n, p0), zp(h1.sum(), len(h1), p0), zp(h2.sum(), len(h2), p0)
        res = {"hit": round(float(v.mean()), 4), "h1": round(float(h1.mean()), 4), "h2": round(float(h2.mean()), 4), "base": round(p0, 4)}
    z, z1, z2 = z / infl, z1 / infl, z2 / infl
    ok = abs(z) >= 3 and np.sign(z1) == np.sign(z2) == np.sign(z) and min(abs(z1), abs(z2)) >= 1.5
    row = {"g": group, "name": name, "n": n, "n_eff": round(n / infl ** 2), "rho1": round(rho, 3),
           "z": round(z, 2), "z1": round(z1, 2), "z2": round(z2, 2), "pass": bool(ok),
           "from": str(hit[0][0])[:10], "to": str(hit[-1][0])[:10], **res}
    if extra: row.update(extra)
    R.append(row)


# ───────────────── A. dane dzienne, długa historia ─────────────────
def part_a():
    D = dl("^NDX", "max", "1d")
    if D.empty:
        return
    D = D[D.index >= "1990-01-01"].copy()
    D["r"] = D["Close"].pct_change() * 100
    D["up"] = (D["r"] > 0).astype(float)
    D = D.dropna(subset=["r"])
    idx = D.index
    base = float(D["up"].mean())
    dates = pd.Series(idx.date, index=idx)
    # dni do następnej sesji (pre-holiday = przerwa > 1 dzień roboczy)
    nxt = idx[1:].append(pd.DatetimeIndex([idx[-1] + pd.Timedelta(days=1)]))
    gap = np.asarray((nxt.values - idx.values) / np.timedelta64(1, "D"), dtype=float)
    wd = idx.weekday
    pre_h = ((gap > 1) & (wd != 4)) | ((gap > 3) & (wd == 4))
    add("kalendarz", "dzień przed świętem (sesja przed przerwą)", list(zip(idx[pre_h], D["up"][pre_h])), base)
    for k, nm in enumerate(["pon", "wt", "śr", "czw", "pt"]):
        m = wd == k
        add("kalendarz", f"dzień tygodnia: {nm}", list(zip(idx[m], D["up"][m])), base)
    # okno Santa: ostatnie 5 sesji grudnia + 2 pierwsze stycznia
    yr = idx.year; mo = idx.month
    santa = np.zeros(len(idx), bool)
    for y in sorted(set(yr)):
        dec = np.where((yr == y) & (mo == 12))[0]
        jan = np.where((yr == y + 1) & (mo == 1))[0]
        santa[dec[-5:]] = True; santa[jan[:2]] = True
    add("kalendarz", "okno Santa (5 ostatnich sesji XII + 2 pierwsze I)", list(zip(idx[santa], D["up"][santa])), base)
    for day in (22, 23, 24, 26):
        m = (mo == 12) & (idx.day == day)
        add("kalendarz", f"{day} grudnia", list(zip(idx[m], D["up"][m])), base)
    # przełom miesiąca: ostatnia sesja + 3 pierwsze
    ym = idx.year * 12 + idx.month
    pos = pd.Series(1, index=idx).groupby(ym).cumsum().values
    cnt = pd.Series(1, index=idx).groupby(ym).transform("sum").values
    tom = (pos <= 3) | (pos == cnt)
    add("kalendarz", "przełom miesiąca (ostatnia + 3 pierwsze sesje)", list(zip(idx[tom], D["up"][tom])), base)
    add("kalendarz", "środek miesiąca (pozostałe)", list(zip(idx[~tom], D["up"][~tom])), base)
    # OPEX: 3. piątek
    opex = (wd == 4) & (idx.day >= 15) & (idx.day <= 21)
    add("kalendarz", "dzień wygaśnięcia opcji (3. piątek)", list(zip(idx[opex], D["up"][opex])), base)
    wk_after = np.zeros(len(idx), bool)
    oi = np.where(opex)[0]
    for i in oi:
        wk_after[i + 1:i + 6] = True
    add("kalendarz", "tydzień po wygaśnięciu opcji", list(zip(idx[wk_after], D["up"][wk_after])), base)
    # reakcje na duże ruchy (mean reversion / momentum dzienne)
    r = D["r"].values
    big_dn = np.r_[False, r[:-1] < -2.5]; big_up = np.r_[False, r[:-1] > 2.5]
    add("po dużym ruchu", "dzień po spadku > 2.5%", list(zip(idx[big_dn], D["up"][big_dn])), base)
    add("po dużym ruchu", "dzień po wzroście > 2.5%", list(zip(idx[big_up], D["up"][big_up])), base)
    dn3 = np.r_[False, False, False, (r[2:-1] < 0) & (r[1:-2] < 0) & (r[:-3] < 0)]
    add("po dużym ruchu", "dzień po 3 spadkach z rzędu", list(zip(idx[dn3], D["up"][dn3])), base)
    # ── prognoza zasięgu dnia (HAR) ──
    rng = np.log(D["High"] / D["Low"]).replace(0, np.nan)
    df = pd.DataFrame({"y": rng})
    df["d1"] = rng.shift(1); df["w"] = rng.shift(1).rolling(5).mean(); df["m"] = rng.shift(1).rolling(22).mean()
    vix = dl("^VIX", "max", "1d")
    if not vix.empty:
        df["vix"] = (vix["Close"].reindex(df.index).ffill() / 100 / math.sqrt(252)).shift(1)
    df = df.dropna()
    df = df[df.index >= "2000-01-01"]
    k = int(len(df) * 0.6)
    tr, te = df.iloc[:k], df.iloc[k:]
    for cols, nm in ((["m"], "średnia 22 dni (naiwnie)"), (["d1", "w", "m"], "HAR (1/5/22 dni)"), ([c for c in ("d1", "w", "m", "vix") if c in df], "HAR + VIX")):
        X = np.c_[np.ones(len(tr)), tr[cols].values]; b = np.linalg.lstsq(X, tr["y"].values, rcond=None)[0]
        p = np.c_[np.ones(len(te)), te[cols].values] @ b
        err = te["y"].values - p
        r2 = 1 - (err ** 2).sum() / ((te["y"].values - tr["y"].mean()) ** 2).sum()
        med = tr["y"].median()
        acc_fixed = float(((p > med) == (te["y"].values > med)).mean())
        # AUDIT FIX: na żywo „duży/mały” = vs mediana z ostatnich 250 dni, więc trafność liczymy tak samo
        mroll = df["y"].rolling(250, min_periods=120).median().shift(1).iloc[k:].values
        okm = ~np.isnan(mroll)
        acc = float(((p[okm] > mroll[okm]) == (te["y"].values[okm] > mroll[okm])).mean())
        R.append({"g": "zasięg", "name": f"prognoza zasięgu dnia: {nm}", "n": len(te), "r2": round(float(r2), 3), "acc_big": round(acc, 3),
                  "mae_pct": round(float(np.abs(err).mean() * 100), 3), "acc_big_fixed_median": round(acc_fixed, 3), "coef": [round(float(x), 4) for x in b], "cols": cols, "pass": False,
                  "from": str(te.index[0])[:10], "to": str(te.index[-1])[:10]})


# ───────────────── B. dane godzinowe NQ (2 lata) ─────────────────
def part_b():
    h = dl("NQ=F", "730d", "1h")
    if h.empty:
        return
    h = h.tz_convert(NY) if h.index.tz is not None else h.tz_localize("UTC").tz_convert(NY)
    h = h[~h.index.duplicated()]
    # AUDIT FIX: tylko dni robocze — wcześniej dla poniedziałku „wczoraj” = niedziela (brak 16:00) → poniedziałki
    # wypadały z całej części B (2 z ~470 dni w research2_days.csv), a to właśnie dni z największymi lukami weekendowymi
    days = sorted(d_ for d_ in set(h.index.date) if d_.weekday() < 5)
    vix = dl("^VIX", "3y", "1d"); vx3 = dl("^VIX3M", "3y", "1d")
    rows = []
    for i in range(1, len(days)):
        d, pd_ = days[i], days[i - 1]
        if d.weekday() >= 5:
            continue
        t = lambda dd, hh, mm=0: pd.Timestamp(dt.datetime(dd.year, dd.month, dd.day, hh, mm), tz=NY)
        def px(ts):  # cena zamknięcia ostatniego baru kończącego się do ts
            x = h[(h.index < ts) & (h.index >= ts - pd.Timedelta(hours=3))]
            return float(x["Close"].iloc[-1]) if len(x) else None
        def seg(a, b):
            return h[(h.index >= a) & (h.index < b)]
        pc = px(t(pd_, 16))          # zamknięcie wczoraj 16:00
        p18 = px(t(pd_, 18) + pd.Timedelta(hours=1))
        p3 = px(t(d, 3)); p8 = px(t(d, 8)); p10 = px(t(d, 10)); p11 = px(t(d, 11)); p12 = px(t(d, 12))
        p13 = px(t(d, 13)); p14 = px(t(d, 14)); p15 = px(t(d, 15)); p16 = px(t(d, 16))
        p930 = None
        b9 = seg(t(d, 9), t(d, 10))
        if len(b9):
            p930 = float(b9["Open"].iloc[0])
        last_h_prev = None
        lp = seg(t(pd_, 15), t(pd_, 16))
        if len(lp):
            last_h_prev = float(lp["Close"].iloc[-1] / lp["Open"].iloc[0] - 1)
        ny = seg(t(d, 9), t(d, 16))
        if None in (pc, p10, p15, p16) or len(ny) < 5:
            continue
        rows.append(dict(d=d, pc=pc, p18=p18, p3=p3, p8=p8, p930=p930, p10=p10, p11=p11, p12=p12, p13=p13, p14=p14, p15=p15, p16=p16,
                         hi=float(ny["High"].max()), lo=float(ny["Low"].min()), lhp=last_h_prev,
                         hi_after10=float(seg(t(d, 10), t(d, 16))["High"].max()), lo_after10=float(seg(t(d, 10), t(d, 16))["Low"].min())))
    X = pd.DataFrame(rows)
    if X.empty:
        return
    X["d"] = pd.to_datetime(X["d"])
    sg = lambda a: np.sign(a)
    # B1 intraday momentum (Gao i in. 2018): ruch od wczorajszego zamknięcia do 10:00 → ostatnia godzina
    fh = X["p10"] / X["pc"] - 1; lh = X["p16"] / X["p15"] - 1; rest = X["p16"] / X["p10"] - 1
    add("intraday momentum", "ruch wczoraj 16:00→10:00 przewiduje kierunek ostatniej godziny (15–16)", list(zip(X["d"], (sg(fh) == sg(lh)).astype(float))))
    add("intraday momentum", "ruch wczoraj 16:00→10:00 przewiduje kierunek reszty dnia (10–16)", list(zip(X["d"], (sg(fh) == sg(rest)).astype(float))))
    m14 = X["p15"] / X["p14"] - 1
    add("intraday momentum", "godzina 14–15 przewiduje ostatnią godzinę 15–16", list(zip(X["d"], (sg(m14) == sg(lh)).astype(float))))
    big = fh.abs() > fh.abs().rolling(60, min_periods=20).quantile(0.7).shift(1)
    add("intraday momentum", "jak wyżej, tylko dni z dużym ruchem do 10:00 (górne 30%) → ostatnia godzina", list(zip(X["d"][big], (sg(fh) == sg(lh))[big].astype(float))))
    # B2 noise area (Zarattini/Aziz/Barbon): wyjście poza typowy ruch o danej godzinie → kontynuacja do 16:00
    for hh, col in ((11, "p11"), (12, "p12"), (13, "p13"), (14, "p14")):
        mv = X[col] / X["p10"] - 1
        band = mv.abs().rolling(14, min_periods=10).mean().shift(1)
        out = mv.abs() > band
        cont = sg(mv) == sg(X["p16"] / X[col] - 1)
        add("noise area", f"o {hh}:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00", list(zip(X["d"][out], cont[out].astype(float))))
        add("noise area", f"o {hh}:00 cena W typowym ruchu → kierunek reszty dnia (kontrola)", list(zip(X["d"][~out & band.notna()], cont[~out & band.notna()].astype(float))))
    # B3 overnight drift / odwrócenie zapasów dealerów (NY Fed): ostatnia godzina wczoraj ↓ → noc ↑
    if X["p8"].notna().any():
        night = X["p8"] / X["pc"] - 1
        ok = X["lhp"].notna() & X["p8"].notna()
        add("noc", "noc (16:00→8:00) rośnie", list(zip(X["d"][ok], (night[ok] > 0).astype(float))))
        dn = ok & (X["lhp"] < 0)
        add("noc", "po spadku w ostatniej godzinie wczoraj noc rośnie", list(zip(X["d"][dn], (night[dn] > 0).astype(float))))
        up = ok & (X["lhp"] > 0)
        add("noc", "po wzroście w ostatniej godzinie wczoraj noc rośnie", list(zip(X["d"][up], (night[up] > 0).astype(float))))
        ok3 = X["p3"].notna() & X["p8"].notna()
        add("noc", "otwarcie Europy 3:00→8:00 rośnie", list(zip(X["d"][ok3], (X["p8"][ok3] > X["p3"][ok3]).astype(float))))
        lon = X["p8"] / X["p3"] - 1; ny = X["p16"] / X["p10"] - 1
        add("noc", "kierunek 3:00→8:00 (Londyn) = kierunek NY 10:00→16:00", list(zip(X["d"][ok3], (sg(lon[ok3]) == sg(ny[ok3])).astype(float))))
    # B4 luka do wczorajszego zamknięcia: czy zostanie domknięta w NY (9:30–16:00)
    ok = X["p930"].notna()
    gp = (X["p930"] - X["pc"])
    atr = (X["hi"] - X["lo"]).rolling(14, min_periods=10).mean().shift(1)
    filled = ((gp > 0) & (X["lo"] <= X["pc"])) | ((gp < 0) & (X["hi"] >= X["pc"]))
    for lo_, hi_, nm in ((0, 0.15, "mała <0.15 ATR"), (0.15, 0.4, "średnia 0.15–0.4 ATR"), (0.4, 9, "duża >0.4 ATR")):
        m = ok & atr.notna() & (gp.abs() / atr >= lo_) & (gp.abs() / atr < hi_) & (gp != 0)
        sub = [(d_, float(f_)) for d_, f_ in zip(X["d"][m], filled[m])]
        if len(sub) >= 30:
            v = np.array([s[1] for s in sub])
            R.append({"g": "luka", "name": f"luka (wczoraj 16:00 → dziś 9:00) {nm} domknięta do 16:00", "n": len(sub), "hit": round(float(v.mean()), 3),
                      "h1": round(float(v[:len(v)//2].mean()), 3), "h2": round(float(v[len(v)//2:].mean()), 3), "pass": False, "stat": True})
    # B5 struktura terminowa VIX: backwardation (VIX > VIX3M) → większy zasięg i kierunek
    if not vix.empty and not vx3.empty:
        ts = (vix["Close"] / vx3["Close"]).reindex(pd.to_datetime([dd.date() for dd in X["d"]])).values
        ts = pd.Series(ts, index=X.index).shift(0)
        prev_ts = pd.Series((vix["Close"] / vx3["Close"]).shift(1).reindex(pd.to_datetime(X["d"].dt.date)).values, index=X.index)
        rng = (X["hi"] - X["lo"]) / X["pc"]
        med = rng.rolling(60, min_periods=20).median().shift(1)
        bw = prev_ts > 1.0
        base_big = float((rng > med)[med.notna()].mean())  # AUDIT FIX: baza empiryczna (≈0.49), nie 0.5
        add("VIX", "VIX > VIX3M (strach) wczoraj → dzisiejszy zasięg NY powyżej mediany", list(zip(X["d"][bw & med.notna()], (rng > med)[bw & med.notna()].astype(float))), base_big)
        ct = prev_ts < 0.85
        add("VIX", "VIX/VIX3M < 0.85 (spokój) wczoraj → zasięg NY poniżej mediany", list(zip(X["d"][ct & med.notna()], (rng <= med)[ct & med.notna()].astype(float))), 1 - base_big)
        add("VIX", "VIX > VIX3M wczoraj → NY rośnie (10→16)", list(zip(X["d"][bw], (X["p16"] > X["p10"])[bw].astype(float))))
    # B6 pierwsza godzina NY: zasięg 9:30–10:30 duży → dzień trendowy?
    if X["p930"].notna().any():
        mv1 = (X["p11"] / X["p930"] - 1)
        strong = mv1.abs() > mv1.abs().rolling(40, min_periods=20).quantile(0.75).shift(1)
        add("intraday momentum", "mocny ruch 9:00→11:00 (górne 25%) → reszta dnia w tę stronę", list(zip(X["d"][strong], (sg(mv1) == sg(X["p16"] / X["p11"] - 1))[strong].astype(float))))
        # zebranie high/low pierwszej godziny
    X.to_csv(os.path.join(OUT, "data", "research2_days.csv"), index=False) if os.path.isdir(os.path.join(OUT, "data")) else None


def main():
    for f in (part_a, part_b):
        try:
            f()
        except Exception as e:
            import traceback; traceback.print_exc()
            R.append({"g": "błąd", "name": f.__name__, "note": str(e), "pass": False, "n": 0})
    # AUDIT FIX: korekta Holma na całą rodzinę testów (~35) — „pass” wymaga też przejścia Holma przy alfa 0.05
    from statistics import NormalDist
    T = sorted([r for r in R if r.get("z") is not None], key=lambda r: abs(r["z"]), reverse=True)
    m = len(T); alive = True
    for i, r in enumerate(T):
        pv = 2 * (1 - NormalDist().cdf(abs(r["z"])))
        r["p"] = float(f"{pv:.3g}")
        alive = alive and pv < 0.05 / (m - i)
        r["holm"] = bool(alive)
        r["pass"] = bool(r["pass"] and alive)
    out = {"generated_utc": dt.datetime.utcnow().isoformat(timespec="seconds"), "n_tests": m, "results": R}
    json.dump(out, open(os.path.join(OUT, "research2.json"), "w"), ensure_ascii=False, indent=1)
    L = ["# Badanie edge v2 — hipotezy z literatury", "", f"_{out['generated_utc']} UTC_ · zaliczona = |z|≥3 i ten sam kierunek z |z|≥1.5 w obu połowach historii", ""]
    g0 = None
    for r in R:
        if r["g"] != g0:
            g0 = r["g"]; L += ["", f"## {g0}", "", "| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |", "|---|---|---|---|---|---|---|"]
        if "r2" in r:
            L.append(f"| {r['name']} | {r['n']} | R² {r['r2']} · trafność duży/mały {r['acc_big']} | | | | |")
        elif "hit" in r:
            L.append(f"| {r['name']} | {r['n']} | {r['hit']:.1%} (baza {r.get('base', 0.5):.1%}) | {r.get('h1', 0):.1%} | {r.get('h2', 0):.1%} | {r.get('z', '')} | {'✓' if r['pass'] else ''} |")
        elif "mean" in r:
            L.append(f"| {r['name']} | {r['n']} | {r['mean']} | {r['m1']} | {r['m2']} | {r['z']} | {'✓' if r['pass'] else ''} |")
        else:
            L.append(f"| {r['name']} | {r['n']} | {r.get('note', '')} | | | | |")
    open(os.path.join(OUT, "research2.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
