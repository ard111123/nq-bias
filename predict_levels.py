"""NQ Predict w Pythonie: port 1:1 silnika z NQ_Predict.pine + skalibrowane szanse. Tylko numpy/pandas.
Świece etykietowane czasem startu; liczą się wyłącznie świece zamknięte do chwili `now`."""
import json, math, os
import numpy as np
import pandas as pd

NY = "America/New_York"
BIN = 5.0
A = [0.0999, 0.0764, 0.07029, 0.06308, 0.05747, 0.04756, 0.0408, 0.03517, 0.03014, 0.02594, 0.02255, 0.01926, 0.01637, 0.01208, 0.00892, 0.00447, 0.0]
L = [0.14799, 0.14187, 0.13608, 0.12294, 0.1144, 0.1033, 0.09594, 0.08943, 0.08376, 0.07552, 0.0684, 0.05819, 0.049, 0.03867, 0.01308, 0.0]
N = [0.47956, 0.39541, 0.3235, 0.2758, 0.23683, 0.20467, 0.17923, 0.15588, 0.12775, 0.1043, 0.07974, 0.05555, 0.03365, 0.0]
DEF = {"minP": 0.60, "K": 3, "maxD": 120.0, "nearD": 40.0, "minS": 2.0, "bars": 3000, "keep": 38, "cal": None}
nan = float("nan")
isna = lambda x: x is None or x != x


def load_params(path=None):
    p = dict(DEF)
    try:
        with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "params.json"), encoding="utf-8") as f:
            p.update(json.load(f))
    except Exception:
        pass
    return p


def _interp(r, e):
    x = e / 30.0
    i = int(min(len(r) - 2, math.floor(x)))
    return r[i] + (x - i) * (r[i + 1] - r[i])


def remaining(m):
    if m >= 1080 or m < 120:
        v = _interp(A, m - 1080 if m >= 1080 else m + 360) + L[0] + N[0]
    elif m < 570:
        v = _interp(L, m - 120) + N[0]
    elif m < 960:
        v = _interp(N, m - 570)
    else:
        v = 0.0
    return max(1e-6, v / (A[0] + L[0] + N[0]))


def _erfc(dist, em, rem):
    x = max(0.0, dist) / (em * math.sqrt(rem)) / math.sqrt(2)
    t = 1 / (1 + 0.3275911 * x)
    e = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * math.exp(-x * x)
    return min(0.997, max(0.003, e))


def reach(dist, em, rem):
    p = _erfc(dist, em, rem)
    return 1 / (1 + math.exp(0.811 - 1.068 * math.log(p / (1 - p))))


SH = ["High NY (sesja dzienna)", "High Azji", "High Londynu"]
SL = ["Low NY (sesja dzienna)", "Low Azji", "Low Londynu"]


class Engine:
    """Stan `var` z Pine. step() = jedno wywołanie engine() dla zamkniętej świecy 5m."""

    def __init__(s, prm, gamma=None, hook=None):
        s.prm, s.gam, s.hook = prm, [float(g) for g in (gamma or []) if not isna(g)], hook
        s.h, s.l, s.v, s.prof, s.nodes = [], [], [], {}, []
        s.ph, s.pl, s.ih, s.il, s.fu, s.fd = [], [], [], [], [], []   # (cena, n5)
        s.sesH, s.sesL = [nan] * 3, [nan] * 3
        s.zM, s.zH, s.zS, s.zP, s.zI, s.zZ = [nan] * 6, [nan] * 6, [0.0] * 6, [nan] * 6, [0] * 6, [None] * 6
        s.tM, s.tI = [nan, nan], [-999, -999]
        s.prU, s.prD, s.o = [], [], []
        s.sh = s.sl = s.lastC = s.atr = s.pdc = s.em = s.vix = s.vAvg = s.o18 = s.o0 = nan
        s.ps, s.n5, s.nAll, s.nHit, s.m, s.sess = -1, 0, 0, 0, 0, -1

    def _prof(s, hi, lo, vol):
        a, b = math.floor(lo / BIN), math.floor(hi / BIN)
        w = vol / (b - a + 1)
        for q in range(a, b + 1):
            s.prof[q] = s.prof.get(q, 0.0) + w

    def step(s, t, m, o, h, l, c, v, vixD):
        P_ = s.prm
        v = 0.0 if isna(v) else float(v)
        se = 0 if (m >= 1080 or m < 120) else 1 if m < 570 else 2 if m < 960 else 3
        s.n5 += 1
        n5 = s.n5
        if se != s.ps:
            if 0 <= s.ps < 3:
                k = 0 if s.ps == 2 else s.ps + 1
                s.sesH[k], s.sesL[k] = s.sh, s.sl
            if s.ps == 2:
                s.pdc = s.lastC
            if se == 3 or (se == 0 and s.ps == 2):
                s.nAll += len(s.prU) + len(s.prD)
                s.prU, s.prD = [], []
                s.zM = [nan] * 6
            if se == 0:
                s.sesH[1] = s.sesH[2] = s.sesL[1] = s.sesL[2] = nan
                s.o18, s.o0 = o, nan
            if (se == 0 or isna(s.em)) and not isna(s.pdc) and not isna(vixD):
                s.vix = vixD
                s.em = s.pdc * vixD * 1.25 / 100 / math.sqrt(252)
            s.sh = s.sl = nan
            s.ps = se
        if isna(s.o0) and m < 120:
            s.o0 = o
        if s.prU:
            r = [x for x in s.prU if not h >= x]
            d = len(s.prU) - len(r); s.nAll += d; s.nHit += d; s.prU = r
        if s.prD:
            r = [x for x in s.prD if not l <= x]
            d = len(s.prD) - len(r); s.nAll += d; s.nHit += d; s.prD = r
        for a in range(6):
            mid = s.zM[a]
            if mid == mid:
                k = 0 if a < 3 else 1
                edge = mid + (-1 if k == 0 else 1) * s.zH[a] / 2
                if (h > edge) if k == 0 else (l < edge):
                    s.o.append((t, mid, "up" if k == 0 else "dn", v / s.vAvg if s.vAvg > 0 else 1.0,
                                ((c - l) - (h - c)) / (h - l) if h > l else 0.0, s.zH[a], s.zS[a], s.zZ[a]))
                    if len(s.o) > P_["keep"]:
                        s.o.pop(0)
                    s.tM[k], s.tI[k] = mid, n5
                    s.zM[a] = nan
        s.vAvg = v if isna(s.vAvg) else s.vAvg + (v - s.vAvg) / 20
        s.sh = h if isna(s.sh) else max(s.sh, h)
        s.sl = l if isna(s.sl) else min(s.sl, l)
        up = lambda x, age: [y for y in x if not (y[0] < h or n5 - y[1] > age)]
        dn = lambda x, age: [y for y in x if not (y[0] > l or n5 - y[1] > age)]
        s.ph, s.pl, s.ih, s.il = up(s.ph, 552), dn(s.pl, 552), up(s.ih, 552), dn(s.il, 552)
        s.fu, s.fd = dn(s.fu, 276), up(s.fd, 276)
        s._prof(h, l, v)
        tr = h - l if isna(s.lastC) else max(h, s.lastC) - min(l, s.lastC)
        s.atr = tr if isna(s.atr) else s.atr + (tr - s.atr) / 14
        s.lastC = c
        H, W_, V = s.h, s.l, s.v
        H.append(h); W_.append(l); V.append(v)
        if len(H) > 288:
            s._prof(H.pop(0), W_.pop(0), -V.pop(0))
        n, atr = len(H), s.atr
        if n >= 49:
            if H[-25] == max(H[-49:]): s.ph.append((H[-25], n5))
            if W_[-25] == min(W_[-49:]): s.pl.append((W_[-25], n5))
            if H[-7] == max(H[-13:]): s.ih.append((H[-7], n5))
            if W_[-7] == min(W_[-13:]): s.il.append((W_[-7], n5))
            gu, gd = W_[-1] - H[-3], W_[-3] - H[-1]
            if gu > 0.3 * atr: s.fu.append((H[-3] + gu / 2, n5))
            if gd > 0.3 * atr: s.fd.append((H[-1] + gd / 2, n5))
        s.zP = [nan] * 6
        s.m, s.sess = m, se
        if not (n >= 288 and s.em == s.em and se < 3):
            return
        em, pdc = s.em, s.pdc
        rem = remaining(m + 4)
        hgt = min(8.0, max(4.0, 0.4 * atr))
        dMin, dMax = max(hgt, 0.75 * atr), min(em, P_["maxD"])
        if n5 % 12 == 0 or not s.nodes:
            s.nodes = []
            q0, rr = math.floor(c / BIN), math.floor(em / BIN)
            vals = [s.prof.get(j, 0.0) for j in range(q0 - rr - 4, q0 + rr + 5)]
            lim = 1.3 * (sum(vals) / len(vals))
            for j in range(4, len(vals) - 4):   # lim>0: bez wolumenu nie ma węzłów (jedyne odstępstwo od Pine)
                if lim > 1e-6 and vals[j] >= lim and vals[j] == max(vals[j - 4:j + 5]):
                    s.nodes.append((q0 - rr - 4 + j + 0.5) * BIN)
        for k in (0, 1):
            q, k0 = (1, 0) if k == 0 else (-1, 3)
            for a in range(k0, k0 + 3):
                if not P_.get("regula") and s.zM[a] == s.zM[a] and (n5 - s.zI[a] > 48 or abs(s.zM[a] - c) > 1.5 * dMax):
                    s.zM[a] = nan
            if (P_.get("regula") or {}).get("zdejm"):          # box bez realnych szans nie blokuje miejsca
                for a in range(k0, k0 + 3):
                    if s.zM[a] == s.zM[a] and chances(P_["cal"], q * (s.zM[a] - c) - s.zH[a] / 2, None, em, m, atr)[0] < P_["regula"]["zdejm"]:
                        s.zM[a] = nan
            if se != 2 or m < 945:
                s._place(k, q, k0, c, m, hgt, atr, em, pdc, rem, dMin, dMax, n5, t)
            for a in range(k0, k0 + 3):
                if s.zM[a] == s.zM[a]:
                    s.zP[a] = reach(q * (s.zM[a] - c) - s.zH[a] / 2, em, rem)

    def _place(s, k, q, k0, c, m, hgt, atr, em, pdc, rem, dMin, dMax, n5, t):
        P_, K, lim = s.prm, int(s.prm["K"]), dMax + hgt
        R = P_.get("regula")                      # mniej boxów: opis w wiedza.md (25.12.2026)
        if R and m >= R["koniec"] and m < 960:
            return
        P = []   # (cena po przesunięciu, waga, rodzina, nazwa, cena źródła)

        def add(src, shift, w, f, names):
            for j, y in enumerate(src):
                x = y + shift
                if 0 < q * (x - c) <= lim:
                    P.append((x, w, f, names[j] if isinstance(names, list) else names, y))
        off = -q * 0.5 * atr
        g = lambda z: [y[0] for y in z]
        U = k == 0
        add(s.sesH if U else s.sesL, off, 2.0, 0, SH if U else SL)
        add(g(s.ph if U else s.pl), off, 2.0, 0, "Duży szczyt" if U else "Duży dołek")
        add(g(s.ih if U else s.il), off, 1.0, 1, "Mały szczyt" if U else "Mały dołek")
        add(g(s.fd if U else s.fu), 0.0, 1.0, 2, "FVG")
        add(s.nodes, 0.0, 1.0, 4, "Węzeł wolumenu")
        sg = "+" if U else "-"
        add([pdc + q * 0.5 * em, pdc + q * em, pdc + q * 1.5 * em], 0.0, 1.5, 3, ["Expected move " + sg + z for z in ("0.5", "1", "1.5")])
        add([s.o18, s.o0], 0.0, 1.0, 6, ["Open 18:00 NY", "Open 0:00 NY"])
        u = (math.ceil(c / 50) if U else math.floor(c / 50)) * 50
        add([u, u + q * 50, u + q * 100, u + q * 150], 0.0, 1.0, 7, "Okrągły poziom")
        add(s.gam, 0.0, 1.5, 5, "Gamma")
        cand = []
        for x, *_ in P:
            d = q * (x - c)
            near = n5 - s.tI[k] < 12 and abs(x - s.tM[k]) < 1.5 * hgt
            if dMin <= d <= dMax and not near:
                fam = {}
                for y in P:
                    if abs(y[0] - x) <= hgt:
                        fam[y[2]] = max(fam.get(y[2], 0.0), y[1])
                S = sum(fam.values())
                if R:
                    kr = d - hgt / 2
                    dobry = kr >= R["min_atr"] * atr and chances(P_["cal"], kr, None, em, m, atr)[0] >= (R["p_ny"] if 570 <= m < 960 else R["p"])
                else:
                    dobry = reach(d - hgt / 2, em, rem) >= P_["minP"]
                if S >= (1.0 if d <= P_["nearD"] else P_["minS"]) and dobry:
                    cand.append((x, S))
        if not cand:
            return
        for _ in range(K):
            free, farI, farD = -1, -1, -1.0
            for a in range(k0, k0 + K):
                if isna(s.zM[a]):
                    free = a                      # jak w Pine: zostaje ostatni wolny slot
                elif abs(s.zM[a] - c) > farD:
                    farD, farI = abs(s.zM[a] - c), a
            if R and free < 0:
                break
            bd, b = (1e6 if free >= 0 else farD - 0.001), -1
            for i, (x, S) in enumerate(cand):
                d = q * (x - c)
                if d < bd and not any(abs(s.zM[a] - x) < max(2 * hgt, (R["odstep_atr"] if R else 1) * atr) for a in range(k0, k0 + K)):
                    bd, b = d, i
            if b < 0:
                break
            a = free if free >= 0 else farI
            x, S = cand[b]
            seen, src = set(), []
            for y in sorted((y for y in P if abs(y[0] - x) <= hgt), key=lambda y: (-y[1], abs(y[0] - x))):
                if y[3] not in seen:
                    seen.add(y[3]); src.append((y[3], y[4], y[2]))
            s.zM[a], s.zH[a], s.zS[a], s.zI[a], s.zZ[a] = x, hgt, S, n5, src
            (s.prU if U else s.prD).append(x - q * hgt / 2)
            if s.hook:
                s.hook(s, t, m, k, x, hgt, S, src, c, em, rem, atr)


# ---------- skalibrowane szanse ----------
def _lg(p):
    p = min(1 - 1e-6, max(1e-6, p))
    return math.log(p / (1 - p))


def vol_ratio(atr, em, m):
    """log(ATR teraz / typowy zakres 5m o tej porze przy tym EM), ucięty do +-1.2"""
    td = (m - 1080) % 1440
    sh = max(1e-4, _rem_td(max(0, td - 15)) - _rem_td(td + 15)) / 6 if td < 1320 else 1e-3
    return min(1.2, max(-1.2, math.log(max(atr, 0.01) / (em * math.sqrt(sh)))))


def _rem_td(td):
    return 0.0 if td >= 1320 else remaining((td + 1080) % 1440)


def rem_1h(m):
    td = (m + 5 - 1080) % 1440
    return max(1e-6, _rem_td(td) - _rem_td(td + 60))


def feats(d, em, rem, lv, g):
    """d = odległość do bliższej krawędzi boxa; g = ile bieżącej zmienności wchodzi do skali"""
    return _lg(_erfc(d, em * math.exp(g * lv), rem))


def _lin(co, x):
    return 1 / (1 + math.exp(-max(-30, min(30, co[0] + sum(a * b for a, b in zip(co[1:], x))))))


def chances(cal, d, dopp, em, m, atr):
    """(p do 16:00, p w 1h, p jako pierwszy)"""
    if not cal:
        return None, None, None
    lv, se = vol_ratio(atr, em, m), 0 if (m >= 1080 or m < 120) else 1 if m < 570 else 2
    ds = [float(se == 0), float(se == 2)]
    f = feats(d, em, remaining(m + 4), lv, cal["g"])
    p = _lin(cal["p"], [f] + ds)
    p1 = min(p, _lin(cal["p1h"], [feats(d, em, rem_1h(m), lv, cal["g1h"])] + ds))
    pf = None
    if dopp is not None:
        dd, do = max(d, 0.5), max(dopp, 0.5)
        pf = min(p, _lin(cal["pf"], [math.log(do / dd), f] + ds))
    return p, p1, pf


# ---------- dane ----------
def clean_bars(nq5, now=None, bars=3000):
    """Zamknięte świece do `now`, czas NY, bez złych ticków (filtr patrzy tylko wstecz)."""
    if nq5 is None or len(nq5) == 0:
        return None, None
    d = nq5[["Open", "High", "Low", "Close", "Volume"]].copy()
    ix = pd.DatetimeIndex(d.index)
    d.index = (ix.tz_localize("UTC") if ix.tz is None else ix).tz_convert(NY)
    d = d[~d.index.duplicated(keep="last")].sort_index()
    if now is not None:
        now = pd.Timestamp(now)
        now = (now.tz_localize("UTC") if now.tzinfo is None else now).tz_convert(NY)
        d = d[d.index + pd.Timedelta(minutes=5) <= now]
    d = d.dropna(subset=["Open", "High", "Low", "Close"]).tail(int(bars) + 40)
    med = d["Close"].rolling(7, min_periods=1).median()
    ok = ((d[["Open", "High", "Low", "Close"]].div(med, axis=0) - 1).abs() <= 0.025).all(axis=1)
    return d[ok].tail(int(bars)), now


def vix_for(idx, vixD):
    """VIX D bez look-ahead: dzień D znany, gdy zamyka się świeca 5m, na której liczy Pine (start+10 min >= 16:15)."""
    out = np.full(len(idx), np.nan)
    if vixD is None or len(vixD) == 0:
        return out
    c = vixD["Close"].dropna()
    vi = pd.DatetimeIndex(c.index)
    vi = vi.tz_localize(None).normalize() if vi.tz is None else vi.tz_convert(NY).tz_localize(None).normalize()
    o = np.argsort(vi.values, kind="stable")
    av = (vi.values[o] + np.timedelta64(16 * 60 + 15, "m")).astype("datetime64[ns]").astype("int64")
    t = (idx.tz_localize(None).values + np.timedelta64(10, "m")).astype("datetime64[ns]").astype("int64")
    j = np.searchsorted(av, t, side="right") - 1
    val = c.values.astype(float)[o]
    out[j >= 0] = val[j[j >= 0]]
    return out


def run(d, vixD, prm, gamma=None, hook=None, each=None):
    e = Engine(prm, gamma, hook)
    ms = (d.index.hour * 60 + d.index.minute).tolist()
    vx = vix_for(d.index, vixD).tolist()
    for i, (t, m, o, h, l, c, v, x) in enumerate(zip(d.index, ms, *(d[k].tolist() for k in ("Open", "High", "Low", "Close", "Volume")), vx)):
        e.step(t, m, o, h, l, c, v, x)
        if each:
            each(i, e)
    return e


def _r(x, n=2):
    return None if isna(x) else round(float(x), n)


class Historia:
    """Cykl życia boxów do cofania w czasie. Tylko podgląda silnik, niczego w nim nie zmienia."""

    def __init__(s, cal, krotki=None):
        s.krotki = krotki
        s.cal, s.akt, s.w, s.ost, s.emT = cal, [None] * 6, [], None, None

    def __call__(s, i, e):
        nowe = []
        for x in reversed(e.o):                       # boxy, w które weszła ta świeca
            if x is s.ost:
                break
            nowe.append(x)
        if e.o:
            s.ost = e.o[-1]
        dist = [((1 if a < 3 else -1) * (e.zM[a] - e.lastC) - e.zH[a] / 2) if e.zP[a] == e.zP[a] else None for a in range(6)]
        for a in range(6):
            z, jest = s.akt[a], e.zM[a] == e.zM[a]
            if z and not (jest and z["mid"] == e.zM[a] and z["n"] == e.zI[a]):
                for x in nowe:
                    if x[1] == z["mid"] and (x[2] == "up") == (z["s"] > 0):
                        z.update(d=i, v=round(float(x[3]), 1), x=round(float(x[4]), 2))
                s.w.append(z); s.akt[a] = z = None
            k = a < 3
            nb = min((q for q in dist[3 if k else 0:6 if k else 3] if q is not None), default=None)
            p = chances(s.cal, dist[a], nb, e.em, e.m, e.atr)[0] if jest and dist[a] is not None else None
            if jest and not z:
                s.akt[a] = dict(a=i, b=i, s=1 if k else -1, mid=e.zM[a], n=e.zI[a], h=e.zH[a], p=p, sila=e.zS[a],
                                z=", ".join(y[0] for y in (e.zZ[a] or [])[:3]), d=None, v=None, x=None, pp=[p])
            elif z:
                z["b"] = i; z["pp"].append(p)

    def wynik(s, d, dni=3):
        """(świece zapisane przyrostami w ćwierćpunktach, boxy z indeksami tych świec)"""
        H, L_ = d["High"].values, d["Low"].values
        td = (d.index.tz_localize(None) + pd.Timedelta(hours=6)).normalize()
        st = int(np.searchsorted(td.values, np.sort(td.unique())[-dni:][0]))
        q = np.rint(d[["Open", "High", "Low", "Close"]].values[st:] * 4).astype(int)
        t = d.index[st:].tz_convert("UTC")
        r, pc, pt = [], int(q[0][0]), t[0]
        for (o, h, l, c), x in zip(q.tolist(), t):
            r.append([int((x - pt).total_seconds() // 300), o - pc, c - o, h - max(o, c), min(o, c) - l]); pc, pt = c, x
        kh = {"t0": t[0].strftime("%Y-%m-%dT%H:%M:%SZ"), "c0": int(q[0][0]), "r": r}
        doba = (d.index.hour * 60 + d.index.minute).values
        out, gotowe = [], []
        for z in s.w + [z for z in s.akt if z]:
            j = z["a"] + 1
            kr, do = z["mid"] - z["s"] * z["h"] / 2, None
            while j < len(d) and td[j] == td[z["a"]] and (doba[j] >= 1080 or doba[j] < 960):
                if (H[j] >= kr) if z["s"] > 0 else (L_[j] <= kr):
                    do = j; break
                j += 1
            kon = do is not None or d.index[-1] + pd.Timedelta(minutes=5) >= (td[z["a"]] + pd.Timedelta(hours=16)).tz_localize(NY)
            if s.krotki and s.krotki(td[z["a"]].date()):     # szanse sprawdzone tylko dla pełnych dni
                z["p"], z["pp"] = None, []
            if z["p"] is not None and d.index[-1] + pd.Timedelta(minutes=5) >= (td[z["a"]] + pd.Timedelta(hours=16)).tz_localize(NY):
                gotowe.append((z["p"], do is not None))
            if z["b"] < st and (z["d"] is None or z["d"] < st):
                continue
            pp = z["pp"][max(0, st - 1 - z["a"]):]
            out.append({"pp": [None if p is None else int(100 * p + 0.5) for p in pp], "e": j - st, "a": max(-1, z["a"] - st), "b": z["b"] - st, "s": z["s"], "mid": round(z["mid"] * 4) / 4, "h": round(z["h"], 1),
                        "p": _r(z["p"], 2), "sila": z["sila"], "z": z["z"], "d": None if z["d"] is None else z["d"] - st,
                        "do16": None if do is None else do - st, "v": z["v"], "x": z["x"], "koniec": bool(kon)})
        out.sort(key=lambda z: (z["a"], z["b"]))
        hit = {"n": len(gotowe), "doszla": sum(x for _, x in gotowe), "prog": round(sum(p for p, _ in gotowe) / len(gotowe), 3)} if gotowe else None
        return kh, out, hit


def skraje(d):
    """High i low wczoraj (giełda i cała doba), Azji i Londynu: [(strona, cena, opis)]. Tylko nieprzebite albo przebite najwyżej 30 min temu."""
    m = np.asarray(d.index.hour * 60 + d.index.minute)
    td = np.asarray((d.index.tz_localize(None) + pd.Timedelta(hours=6)).normalize())
    H, L_, dni = d["High"].values, d["Low"].values, np.unique(td)
    dz, noc, n = dni[-1], (m >= 1080) | (m < 120), len(d)
    okna = []
    for w in dni[-2:-7:-1]:                               # ostatni pełny dzień
        x = td == w
        if x.sum() > 200:
            okna = [(x & (m >= 570) & (m < 960), "wczoraj", None), (x & ((m >= 1080) | (m < 1020)), "wczoraj", None)]
            break
    okna += [((td == dz) & noc, "Azji", 120), ((td == dz) & (m >= 120) & (m < 570), "Londynu", 570)]
    out, teraz = [], int(m[-1])
    for x, nazwa, kon in okna:
        ix = np.flatnonzero(x)
        if len(ix) < 6 or (kon is not None and (teraz >= 1080 or teraz < kon)):
            continue
        od = int(np.flatnonzero(td == dz)[0]) if kon is None else int(ix[-1]) + 1
        for q in (1, -1):
            lv = float(H[ix].max() if q > 0 else L_[ix].min())
            f = np.flatnonzero(H[od:] >= lv if q > 0 else L_[od:] <= lv)
            if not len(f) or n - 1 - (od + int(f[0])) <= 6:
                out.append((q, lv, ("wczorajszym " if nazwa == "wczoraj" else "") + ("high" if q > 0 else "low") + ("" if nazwa == "wczoraj" else " " + nazwa)))
    return out


def predict_levels(nq5, vixD, gamma=None, now=None, params=None):
    prm = dict(DEF); prm.update(params if params is not None else load_params())
    out = {"asof": None, "px": None, "em": None, "vix": None, "pdc": None, "em_hi": None, "em_lo": None,
           "o18": None, "o0": None, "atr": None, "boxes": [], "touched": [], "hit": None}
    try:
        d, now = clean_bars(nq5, now, prm["bars"])
        if d is None or len(d) == 0:
            return out
        his = Historia(prm.get("cal"), prm.get("krotki"))
        e = run(d, vixD, prm, gamma, each=his)
    except Exception as ex:
        out["error"] = repr(ex)[:200]
        return out
    out.update(asof=(d.index[-1] + pd.Timedelta(minutes=5)).isoformat(), px=_r(e.lastC), em=_r(e.em, 1), vix=_r(e.vix),
               pdc=_r(e.pdc), em_hi=_r(e.pdc + e.em), em_lo=_r(e.pdc - e.em), o18=_r(e.o18), o0=_r(e.o0), atr=_r(e.atr))
    out["hit"] = {"doszla": e.nHit, "wszystkie": e.nAll}
    try:
        out["kh"], out["hist"], out["traf"] = his.wynik(d)
        noc = d.index[(d.index.hour == 18) & (d.index.minute < 30)]
        noc = noc[noc.normalize() == noc[-1].normalize()][:1] if len(noc) else noc
        out["emT"] = noc[-1].tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ") if len(noc) else None
    except Exception as ex:
        out["blad_hist"] = repr(ex)[:200]
    dist = [((1 if a < 3 else -1) * (e.zM[a] - e.lastC) - e.zH[a] / 2) if e.zP[a] == e.zP[a] else None for a in range(6)]
    near = [min((x for x in dist[i:i + 3] if x is not None), default=None) for i in (0, 3)]
    try:
        sk = skraje(d) if prm.get("regula") else []
    except Exception as ex:
        sk = []; out["blad_skraje"] = repr(ex)[:200]
    for a in range(6):
        if dist[a] is None:
            continue
        p, p1, pf = chances(prm.get("cal"), dist[a], near[1 if a < 3 else 0], e.em, e.m, e.atr)
        x, g = e.zM[a], e.zH[a]
        out["boxes"].append({"side": "up" if a < 3 else "dn", "mid": _r(x), "lo": _r(x - g / 2), "hi": _r(x + g / 2),
                             "siła": e.zS[a], "zrodla": ["%s %.2f" % (n, y) for n, y, _ in e.zZ[a]],
                             "p_pine": _r(e.zP[a], 3), "p": _r(p, 3), "p1h": _r(p1, 3), "p_first": _r(pf, 3)})
        q = 1 if a < 3 else -1                            # box przy nietkniętym high/low: cena częściej przechodzi bez reakcji
        bl = [(abs(x - lv), t) for s_, lv, t in sk if s_ == q and -0.35 <= (q * (x - lv) - g / 2) / e.atr <= 1.0]
        if bl:
            out["boxes"][-1]["uw"] = min(bl)[1]
    out["boxes"].sort(key=lambda b: -b["mid"])
    out["touched"] = [{"czas": t.isoformat(), "mid": _r(x), "side": sd, "vol_x": _r(v, 1), "delta": _r(dl), "siła": S,
                       "zrodla": ["%s %.2f" % (n, y) for n, y, _ in Z]} for t, x, sd, v, dl, _, S, Z in e.o[-12:]]
    return out
