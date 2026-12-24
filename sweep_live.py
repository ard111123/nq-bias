"""Stan plynnosci NQ: ktore poziomy przebite, czy to zebranie czy akceptacja, i skalibrowana szansa powrotu.
Tylko numpy + pandas. Badanie: zaden stan/poziom/cecha nie bije losowego poziomu w tej samej odleglosci,
wiec "przewaga" jest zawsze False, a p_powrot wynika z odleglosci, czasu do konca sesji i zmiennosci.
p_powrot = szansa, ze na koncu okna ("do") cena zamknie sie z powrotem po stronie sprzed przebicia."""
import math
import numpy as np
import pandas as pd

NB = 276  # swiece 5m od 18:00 do 17:00 NY
NY = "America/New_York"


def _i(h, m=0):
    return ((h - 18) % 24) * 12 + m // 5


BLK = [(0, _i(0), "Azja"), (_i(0), _i(5), "Londyn"), (_i(5), _i(9, 30), "przed NY"), (_i(9, 30), _i(12), "NY AM"), (_i(12), _i(16), "NY PM")]
E16 = _i(16)
HL = [("dnia wczoraj", 0, NB, 0, 1), ("RTH wczoraj", _i(9, 30), E16, 0, 1), ("Azji", 0, _i(0), _i(0), 0),
      ("Londynu", _i(2), _i(5), _i(5), 0), ("nocy", 0, _i(9, 30), _i(9, 30), 0), ("OR15", _i(9, 30), _i(9, 45), _i(9, 45), 0),
      ("OR30", _i(9, 30), _i(10), _i(10), 0), ("NY AM", _i(9, 30), _i(12), _i(12), 0)]


def _empty(note=None):
    return {"events": [], "glowne": None, "zakres": None, "nietkniete": {"nad": [], "pod": []}, "uwaga": note}


def _grid(df):
    loc = df.index.tz_convert(NY).tz_localize(None) - pd.Timedelta(hours=18)
    day = loc.normalize()
    k = ((loc - day).total_seconds() // 300).astype(int).values if hasattr((loc - day), "total_seconds") else None
    ok = k < NB
    days = pd.DatetimeIndex(sorted(set(day[ok])))
    r = days.get_indexer(day)
    A = np.full((4, len(days), NB), np.nan)
    for j, c in enumerate(["Open", "High", "Low", "Close"]):
        A[j, r[ok], k[ok]] = df[c].values[ok].astype(float)
    return days + pd.Timedelta(days=1), A


def _p(b, z):
    z = max(-4.0, min(4.0, z))
    return 1 / (1 + math.exp(-(b[0] + b[1] * z + b[2] * z * abs(z))))


def _nn(v):
    return v is not None and np.isfinite(v)


def sweep_state(nq5, now=None, params=None):
    try:
        return _state(nq5, now, params)
    except Exception as e:  # produkcja nie moze pasc przez dane
        return _empty(f"blad: {type(e).__name__}")


def _state(nq5, now, P):
    if nq5 is None or len(nq5) == 0 or not P:
        return _empty("brak danych")
    x = nq5[["Open", "High", "Low", "Close"]].dropna()
    if x.index.tz is None:
        x = x.tz_localize("UTC")
    x = x[~x.index.duplicated(keep="last")].sort_index()
    if now is not None:
        now = pd.Timestamp(now)
        now = now.tz_localize("UTC") if now.tzinfo is None else now
        x = x[x.index + pd.Timedelta(minutes=5) <= now]
    med = x.Close.rolling(25, min_periods=5).median().bfill()  # wstecz, bez zagladania w przod
    x = x[((x.High / med - 1).abs() < .025) & ((x.Low / med - 1).abs() < .025)]
    if len(x) < 500:
        return _empty("za malo danych")
    days, A = _grid(x)
    if len(days) < 9:
        return _empty("za malo dni")
    D = len(days) - 1
    with np.errstate(all="ignore"):
        rng = np.array([np.nanmax(A[1, d]) - np.nanmin(A[2, d]) for d in range(max(0, D - 20), D)])
    atr = float(np.nanmean(rng))
    real = ~np.isnan(A[3, D])
    i = int(np.where(real)[0].max())            # ostatnia zamknieta swieca
    O, H, L, C = (A[j, D].copy() for j in range(4))
    last = O[int(np.argmax(real))]
    for q in range(i + 1):
        if real[q]:
            last = C[q]
        else:
            O[q] = H[q] = L[q] = C[q] = last
    t0 = pd.Timestamp(days[D]) - pd.Timedelta(days=1) + pd.Timedelta(hours=18)
    iso = lambda q: (t0 + pd.Timedelta(minutes=5 * q)).tz_localize(NY).tz_convert("UTC").isoformat()
    px = float(C[i])
    uw = None
    pc = A[3, D - 1][~np.isnan(A[3, D - 1])]
    if len(pc) and abs(O[0] - pc[-1]) > .5 * atr:
        uw = "duza luka od wczoraj (weekend albo zmiana kontraktu), wczorajsze poziomy moga byc przesuniete"

    # poziomy
    LV = []
    for n, s, e, act, prev in HL:
        if i < act:
            continue
        a = A[:, D - 1] if prev else np.array([O, H, L, C])
        seg = a[1, s:e]
        if np.all(np.isnan(seg)):
            continue
        LV.append(("High " + n, float(np.nanmax(seg)), 1, act))
        LV.append(("Low " + n, float(np.nanmin(a[2, s:e])), -1, act))
    opens = [("Otwarcie 18:00", float(O[0]), 0)] + ([("Otwarcie 0:00", float(O[_i(0)]), _i(0))] if i >= _i(0) else [])

    lim = min(i + 1, E16)
    hit, left = [], []
    for n, lev, s, act in LV:
        ref = C[act - 1] if act > 0 else O[0]
        if (ref - lev) * s >= 0:
            continue
        b = next((q for q in range(act, lim) if (H[q] > lev if s == 1 else L[q] < lev)), None)
        if b is None:
            left.append((n, lev))
        else:
            hit.append((n, lev, s, b))
    for n, lev, act in opens:
        arm, b = 0, None
        for q in range(act, lim):
            if arm and (H[q] > lev if arm == 1 else L[q] < lev):
                b = q
                break
            if not arm and abs(C[q] - lev) >= .1 * atr:
                arm = 1 if C[q] < lev else -1
        if b is None:
            left.append((n, lev))
        else:
            hit.append((n, lev, arm, b))

    # zmiennosc dzis wzgledem typowej i okna
    w = np.array(P["w"])
    cw = np.cumsum(w)
    a2 = atr * atr
    rv, ex = float(np.sum(np.diff(C[:i + 1]) ** 2)), float(np.sum(w[1:i + 1])) * a2
    kk = (rv + .1 * cw[-1] * a2) / (ex + .1 * cw[-1] * a2)
    he, hn = next(((e, nm) for _, e, nm in BLK if i < e - 6), (E16, "NY PM"))
    live = i < E16 - 7
    sg = lambda e: math.sqrt(max(kk * (cw[e - 1] - cw[i]), 1e-12)) * atr

    ev = []
    for n, lev, s, b in hit:
        run = 0
        for q in range(i, b - 1, -1):
            if (C[q] - lev) * s > 0:
                run += 1
            else:
                break
        fr = next((q - b for q in range(b, i + 1) if (C[q] - lev) * s <= 0), None)
        st = "akceptacja" if run >= 6 else ("świeże" if run > 0 else "zebranie")
        chg = i + 1 - run if run else max(q for q in range(b, i + 1) if (C[q] - lev) * s <= 0 and (q == b or (C[q - 1] - lev) * s > 0))
        dep = max(float((H[q] - lev) if s == 1 else (lev - L[q])) for q in range(b, i + 1))
        e = {"poziom": n, "cena": round(lev * 4) / 4, "kierunek": "góra" if s == 1 else "dół", "czas": iso(b), "stan": st,
             "glebokosc": round(dep, 2), "min_od": int((i + 1 - b) * 5), "min_stanu": int((i + 1 - chg) * 5),
             "pozny_powrot": bool(st == "zebranie" and fr is not None and fr > 12),
             "p_powrot": None, "baza": None, "p_dzien": None, "n": 0, "przewaga": False, "do": None, "okno": None}
        if live:
            d = -(px - lev) * s
            e["p_powrot"] = round(_p(P["real"]["y"], d / sg(he)), 3)
            e["baza"] = round(_p(P["los"]["y"], d / sg(he)), 3)
            e["p_dzien"] = round(_p(P["real"]["yd"], d / sg(E16)), 3)
            e["n"] = int(P["n"][st][min(int(e["p_powrot"] * 10), 9)])
            e["do"], e["okno"] = iso(he), hn
        t = P["wraca"].get(n)
        if t:
            e["wraca15"], e["wraca60"], e["wraca15_los"], e["wraca60_los"], e["n_wraca"] = t
        same = next((g for g in ev if g["cena"] == e["cena"] and g["kierunek"] == e["kierunek"] and g["czas"] == e["czas"]), None)
        if same:
            same.setdefault("razem", []).append(n)
        else:
            ev.append(e)
    ev.sort(key=lambda e: e["min_od"])
    g = None
    if ev and live:
        sc = [abs(px - e["cena"]) / atr * 2 + e["min_stanu"] / 120 - (.1 if e["poziom"].startswith(("High", "Low")) else 0) for e in ev]
        j = int(np.argmin(sc))
        g = j if sc[j] < 1.5 else None

    # zakres odniesienia: ostatnia zamknieta sesja
    if i >= _i(12):
        zn, zs, ze, src = "NY AM", _i(9, 30), _i(12), (H, L)
    elif i >= _i(9, 30):
        zn, zs, ze, src = "noc", 0, _i(9, 30), (H, L)
    elif i >= _i(0):
        zn, zs, ze, src = "Azja", 0, _i(0), (H, L)
    else:
        zn, zs, ze, src = "wczoraj", 0, NB, (A[1, D - 1], A[2, D - 1])
    hi, lo = float(np.nanmax(src[0][zs:ze])), float(np.nanmin(src[1][zs:ze]))
    k = 0 if zn == "wczoraj" else ze
    out = np.any((H[k:i + 1] > hi) | (L[k:i + 1] < lo))
    fz = "rozszerzenie" if (px > hi or px < lo) else ("powrót do zakresu" if out else "konsolidacja")
    zak = {"faza": fz, "hi": round(hi * 4) / 4, "lo": round(lo * 4) / 4, "poz": round((px - lo) / max(hi - lo, .25), 3), "nazwa": zn}

    un = {"nad": [], "pod": []}
    seen = {}
    for n, lev in left:
        c = round(lev * 4) / 4
        if c in seen:
            seen[c].setdefault("razem", []).append(n)
            continue
        seen[c] = {"poziom": n, "cena": c, "odl": round(abs(c - px), 2)}
        un["nad" if c > px else "pod"].append(seen[c])
    for v in un.values():
        v.sort(key=lambda e: e["odl"])
    return {"events": ev, "glowne": g, "zakres": zak, "nietkniete": un, "cena": px, "atr": round(atr, 1),
            "swieca": iso(i), "uwaga": uw, "miara": P["miara"]}
