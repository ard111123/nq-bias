#!/usr/bin/env python3
"""
live_rule.py — czysta funkcja biasu LIVE (w trakcie sesji) dla NQ.

    from live_rule import live_bias
    out = live_bias(session_id, now_ny, bars, levels, params)
    -> {"p_state": float, "p_rest": float, "n": int, "reason": str, ...}

session_id : "asia" | "london" | "ny_am" | "ny_pm" | "ny_day" | "day"
now_ny     : datetime (America/New_York, naive = NY wall time) — chwila odczytu.
bars       : bary NQ dnia handlowego (od 18:00 poprzedniego dnia kalendarzowego) do "teraz".
             pandas.DataFrame (index lub kolumna 'time' = START baru, czas NY) z kolumnami
             open/high/low/close (wielkość liter dowolna) LUB lista dictów {time,open,high,low,close}.
             Działa dla barów 1h i 5m (i dowolnych innych): bar jest brany tylko gdy już się zamknął
             (start + długość <= now). Nic nie jest resamplowane — wszystkie cechy (max/min, pierwsze
             wybicie, cena teraz) liczone są wprost z barów, więc na pełnej godzinie 5m daje te same wartości
             co 1h; jedyna różnica: z 5m "który bok zebrany pierwszy" jest rozstrzygany dokładniej
             (na 1h bar, który zbiera oba boki, = "nie wiadomo" -> 0).
levels     : dict: pdh, pdl, pdc, midnight_open, asia_h, asia_l, lon_h, lon_l, session_open
             (każdy klucz opcjonalny — brakujące liczone z barów). Opcjonalnie też:
             typ_range (typowy zasięg tej sesji, mediana 20 ostatnich pełnych sesji, pkt),
             am_h, am_l, prev_ny_open (09:00 open poprzedniego dnia; dla prev_move w Azji),
             es_bars + es_levels{pdh,pdl} + es_typ, zn_bars + zn_typ, vixr (VIX/VIX3M wczorajsze zamkn.).
             Brakujące ES/ZN/VIX -> cecha imputowana średnią z treningu (z=0) i adnotacja w reason.
params     : słownik z live_bias.json (cały plik lub jego sekcja "engine_table").

DEFINICJE (identyczne jak w treningu — live_bias.py importuje compute_features z tego pliku):
  minuty dnia handlowego m = (minuta_NY - 18:00) mod 1440  (18:00 -> 0, 00:00 -> 360, 09:00 -> 900).
  Sesje (definicja treningowa z barów 1h etykietowanych godziną STARTU):
     asia 18:00-00:00, london 02:00-05:00, ny_am 09:00-12:00 (UWAGA: 09:00, nie 09:30 — na 1h nie da się
     inaczej; open sesji = open baru 09:00), ny_pm 13:00-16:00, ny_day 09:00-16:00, day 18:00-16:00.
  Jeśli przekażesz levels['session_open'] = open 09:30, model dostanie inny "move" niż w treningu —
  domyślnie zostaw puste (liczone z barów jako open o 09:00/13:00). Patrz REPORT.md (sekcja 5m).
  PDH/PDL = high/low poprzedniego dnia handlowego 18:00-17:00, PDC = zamknięcie 16:00 (close baru 15:00).
"""
import math
import numpy as np

SESSIONS = {  # minuty od 18:00; end = koniec ostatniego baru
    "asia":   {"start": 0,   "end": 360},
    "london": {"start": 480, "end": 660},
    "ny_am":  {"start": 900, "end": 1080},
    "ny_pm":  {"start": 1140, "end": 1320},
    "ny_day": {"start": 900, "end": 1320},
    "day":    {"start": 0,   "end": 1320},
}
# zakres referencyjny (który bok zebrany pierwszy) i okno skanowania [od, do teraz)
REF = {
    "asia":   ("pd", 0),        # PDH/PDL, skan od 18:00
    "london": ("asia", 360),    # Asia H/L, skan od 00:00
    "ny_am":  ("lon", 660),     # London H/L, skan od 05:00
    "ny_day": ("lon", 660),
    "ny_pm":  ("am", 1080),     # NY AM H/L, skan od 12:00
    "day":    ("pd", 0),
}
MO_M = 360  # 00:00


def to_m(hour, minute=0):
    return ((hour * 60 + minute) - 18 * 60) % 1440


def _bars_arrays(bars):
    """-> (m_start ndarray, o,h,l,c, dur_minutes). time = start baru, czas NY."""
    if bars is None:
        return None
    try:
        import pandas as pd
        if isinstance(bars, pd.DataFrame):
            df = bars.copy()
            df.columns = [str(c).lower() for c in df.columns]
            if "time" in df.columns:
                t = pd.to_datetime(df["time"])
            elif "datetime" in df.columns:
                t = pd.to_datetime(df["datetime"])
            else:
                t = pd.to_datetime(df.index)
            if getattr(t, "dt", None) is not None and t.dt.tz is not None:
                t = t.dt.tz_convert("America/New_York").dt.tz_localize(None)
            elif getattr(t, "tz", None) is not None:
                t = t.tz_convert("America/New_York").tz_localize(None)
            t = pd.DatetimeIndex(t)
            m = ((t.hour * 60 + t.minute) - 1080) % 1440
            return (np.asarray(m, float), df["open"].to_numpy(float), df["high"].to_numpy(float),
                    df["low"].to_numpy(float), df["close"].to_numpy(float), _dur(np.asarray(t.asi8) / 6e10))
    except ImportError:
        pass
    ts = [b["time"] for b in bars]
    mm = np.array([((x.hour * 60 + x.minute) - 1080) % 1440 for x in ts], float)
    ab = np.array([[b["open"], b["high"], b["low"], b["close"]] for b in bars], float)
    tmin = np.array([x.timestamp() / 60.0 for x in ts])
    return mm, ab[:, 0], ab[:, 1], ab[:, 2], ab[:, 3], _dur(tmin)


def _dur(tmin):
    if len(tmin) < 2:
        return 60.0
    d = np.diff(np.asarray(tmin, float))
    d = d[d > 0]
    return float(np.median(d)) if len(d) else 60.0


def _hl(m, h, l, a, b):
    k = (m >= a) & (m < b)
    if not k.any():
        return np.nan, np.nan
    return float(np.nanmax(h[k])), float(np.nanmin(l[k]))


def _first_side(m, h, l, a, b, rh, rl):
    """+1 = pierwszy zebrany high zakresu, -1 = low, 0 = żaden / oba w tym samym barze."""
    if not (np.isfinite(rh) and np.isfinite(rl)):
        return 0
    idx = np.where((m >= a) & (m < b))[0]
    for i in idx:
        up, dn = h[i] > rh, l[i] < rl
        if up and dn:
            return 0
        if up:
            return 1
        if dn:
            return -1
    return 0


def _sgn(x):
    return 0 if (x is None or not np.isfinite(x) or x == 0) else (1 if x > 0 else -1)


def _inst_state(arr, now_m, s0, typ):
    """move & cena teraz dla instrumentu pomocniczego (ES/ZN)."""
    if arr is None:
        return None
    m, o, h, l, c, dur = arr
    done = m + dur <= now_m + 1e-9
    if not done.any():
        return None
    m, o, h, l, c = m[done], o[done], h[done], l[done], c[done]
    p = c[-1]
    ks = m >= s0
    so = o[ks][0] if ks.any() else p
    if not (typ and typ > 0):
        return None
    return {"p": p, "move": (p - so) / typ, "dayhi": float(np.max(h)), "daylo": float(np.min(l)), "m": m, "h": h, "l": l}


def compute_features(sess, now_m, arr, lv, typ, es=None, es_lv=None, es_typ=None, zn=None, zn_typ=None, vixr=None):
    """Cechy stanu w chwili now_m (minuty od 18:00), tylko z barów zamkniętych przed now_m.
    arr = (m, o, h, l, c, dur) NQ; lv = dict poziomów (pdh, pdl, pdc, ... opcjonalne)."""
    S = SESSIONS[sess]
    s0 = S["start"]
    m, o, h, l, c, dur = arr
    done = m + dur <= now_m + 1e-9
    if not done.any():
        return None
    m, o, h, l, c = m[done], o[done], h[done], l[done], c[done]
    p = float(c[-1])
    ks = m >= s0
    so = lv.get("session_open")
    if so is None or not np.isfinite(so):
        so = float(o[ks][0]) if ks.any() else p
    if ks.any():
        hi, lo = float(np.max(h[ks])), float(np.min(l[ks]))
        hi, lo = max(hi, so), min(lo, so)
    else:
        hi = lo = p
    f = {"p": p, "session_open": so}
    f["move"] = (p - so) / typ
    f["pos"] = (p - lo) / (hi - lo) if hi > lo else 0.5
    f["rng"] = (hi - lo) / typ
    # midnight open
    mo = lv.get("midnight_open")
    if (mo is None or not np.isfinite(mo)):
        k = (m >= MO_M) & (m < MO_M + 60)
        mo = float(o[k][0]) if (k.any() and now_m > MO_M) else np.nan
    f["mo_avail"] = 1 if (np.isfinite(mo) and now_m > MO_M) else 0
    f["dMO"] = (p - mo) / typ if f["mo_avail"] else 0.0
    pdh, pdl, pdc = lv.get("pdh", np.nan), lv.get("pdl", np.nan), lv.get("pdc", np.nan)
    f["dPDC"] = (p - pdc) / typ if np.isfinite(pdc) else 0.0
    dayhi, daylo = float(np.max(h)), float(np.min(l))
    f["pd_lvl"] = 1 if p > pdh else (-1 if p < pdl else 0)
    f["took_pdh"] = int(dayhi > pdh)
    f["took_pdl"] = int(daylo < pdl)
    f["swept_pdh"] = int(dayhi > pdh and p <= pdh)
    f["swept_pdl"] = int(daylo < pdl and p >= pdl)
    # zakresy sesji (z barów lub z levels)
    ah, al = lv.get("asia_h"), lv.get("asia_l")
    if ah is None or al is None or not np.isfinite(ah):
        ah, al = _hl(m, h, l, 0, 360) if now_m >= 360 else (np.nan, np.nan)
    lh, ll = lv.get("lon_h"), lv.get("lon_l")
    if lh is None or ll is None or not np.isfinite(lh):
        lh, ll = _hl(m, h, l, 480, 660) if now_m >= 660 else (np.nan, np.nan)
    amh, aml = lv.get("am_h"), lv.get("am_l")
    if amh is None or aml is None or not np.isfinite(amh):
        amh, aml = _hl(m, h, l, 900, 1080) if now_m >= 1080 else (np.nan, np.nan)
    ref, scan0 = REF[sess]
    rh, rl = {"pd": (pdh, pdl), "asia": (ah, al), "lon": (lh, ll), "am": (amh, aml)}[ref]
    f["ref_first"] = _first_side(m, h, l, scan0, now_m, rh, rl)
    f["ref_beyond"] = (1 if p > rh else (-1 if p < rl else 0)) if np.isfinite(rh) else 0
    # poprzedni ruch (sesja przed bieżącą), w jednostkach typ
    pm = 0.0
    if sess == "london" and now_m >= 360:
        k = (m >= 0) & (m < 360)
        if k.any():
            pm = (c[k][-1] - o[k][0]) / typ
    elif sess in ("ny_am", "ny_day") and np.isfinite(mo):
        pm = (so - mo) / typ
    elif sess == "ny_pm":
        k = (m >= 900) & (m < 1080)
        if k.any():
            pm = (c[k][-1] - o[k][0]) / typ
    elif sess in ("asia", "day"):
        pno = lv.get("prev_ny_open")
        if pno is not None and np.isfinite(pno) and np.isfinite(pdc):
            pm = (pdc - pno) / typ
    f["prev_move"] = float(pm)
    # ES
    f["es_avail"] = 0
    f["es_move"], f["smt"], f["es_lvl"] = 0.0, 0, 0
    e = _inst_state(es, now_m, s0, es_typ)
    if e is not None and es_lv:
        f["es_avail"] = 1
        f["es_move"] = e["move"]
        eh, el = es_lv.get("pdh", np.nan), es_lv.get("pdl", np.nan)
        f["es_lvl"] = 1 if e["p"] > eh else (-1 if e["p"] < el else 0)
        nq_h, es_h = dayhi > pdh, e["dayhi"] > eh
        nq_l, es_l = daylo < pdl, e["daylo"] < el
        s = 0
        if nq_h != es_h:
            s -= 1     # jeden zrobił nowy szczyt nad PDH, drugi nie -> niedźwiedzie SMT
        if nq_l != es_l:
            s += 1     # jeden zrobił nowy dołek pod PDL, drugi nie -> bycze SMT
        f["smt"] = s
    z = _inst_state(zn, now_m, s0, zn_typ)
    f["zn_avail"] = 1 if z is not None else 0
    f["zn_move"] = z["move"] if z is not None else 0.0
    f["vix_avail"] = 1 if (vixr is not None and np.isfinite(vixr)) else 0
    f["vixr"] = float(vixr) if f["vix_avail"] else np.nan
    return f


# ───────────── warunki testów (B) — wspólne dla treningu i live ─────────────
# każdy zwraca s ∈ {-1,0,+1}; s != 0 = reguła "odpala"; trafienie = dalszy ruch w kierunku s.
# typ "cell": s=+1 zawsze (mierzymy P(dalej w górę | komórka) vs baza);
# typ "sym" : s = kierunek hipotezy (kontynuacja / odwrócenie), test łączony bull+bear.
def _s(x):
    return _sgn(x)


TESTS = {
    # symetryczne
    "sym_cont_open":       lambda f: _s(f["move"]),
    "sym_cont_bigmove":    lambda f: _s(f["move"]) if abs(f["move"]) >= 0.5 else 0,
    "sym_cont_pos_ext":    lambda f: (1 if f["pos"] >= 0.8 else (-1 if f["pos"] <= 0.2 else 0)) if f["rng"] > 0 else 0,
    "sym_cont_mo":         lambda f: _s(f["dMO"]) if f["mo_avail"] else 0,
    "sym_cont_pdc":        lambda f: _s(f["dPDC"]),
    "sym_cont_pd_beyond":  lambda f: f["pd_lvl"],
    "sym_rev_pd_sweep":    lambda f: (-1 if f["swept_pdh"] and not f["swept_pdl"] else (1 if f["swept_pdl"] and not f["swept_pdh"] else 0)),
    "sym_cont_ref_first":  lambda f: f["ref_first"] if (f["ref_first"] != 0 and f["ref_beyond"] == f["ref_first"]) else 0,
    "sym_rev_ref_failed":  lambda f: -f["ref_first"] if (f["ref_first"] != 0 and f["ref_beyond"] == 0) else 0,
    "sym_cont_es_conf":    lambda f: f["pd_lvl"] if (f["es_avail"] and f["pd_lvl"] != 0 and f["es_lvl"] == f["pd_lvl"]) else 0,
    "sym_smt":             lambda f: f["smt"] if f["es_avail"] else 0,
    "sym_cont_es_agree":   lambda f: _s(f["move"]) if (f["es_avail"] and _s(f["es_move"]) == _s(f["move"])) else 0,
    "sym_cont_es_disagree": lambda f: _s(f["move"]) if (f["es_avail"] and _s(f["es_move"]) == -_s(f["move"])) else 0,
    "sym_cont_bigrange":   lambda f: _s(f["move"]) if f["rng"] >= 1.0 else 0,
    "sym_cont_open_vixhi": lambda f: _s(f["move"]) if (f["vix_avail"] and f["vixr"] >= 0.95) else 0,
    "sym_cont_open_vixlo": lambda f: _s(f["move"]) if (f["vix_avail"] and f["vixr"] < 0.90) else 0,
    "sym_cont_prev":       lambda f: _s(f["prev_move"]),
    "sym_zn_inverse":      lambda f: -_s(f["zn_move"]) if f["zn_avail"] else 0,
    # komórki jednostronne (P(up) vs baza)
    "cell_above_open":     lambda f: 1 if f["move"] > 0 else 0,
    "cell_below_open":     lambda f: 1 if f["move"] < 0 else 0,
    "cell_above_mo":       lambda f: 1 if (f["mo_avail"] and f["dMO"] > 0) else 0,
    "cell_below_mo":       lambda f: 1 if (f["mo_avail"] and f["dMO"] < 0) else 0,
    "cell_above_pdh":      lambda f: 1 if f["pd_lvl"] == 1 else 0,
    "cell_below_pdl":      lambda f: 1 if f["pd_lvl"] == -1 else 0,
    "cell_inside_pd":      lambda f: 1 if f["pd_lvl"] == 0 else 0,
    "cell_swept_pdh_back": lambda f: 1 if f["swept_pdh"] else 0,
    "cell_swept_pdl_back": lambda f: 1 if f["swept_pdl"] else 0,
    "cell_pos_top":        lambda f: 1 if (f["rng"] > 0 and f["pos"] >= 0.8) else 0,
    "cell_pos_bot":        lambda f: 1 if (f["rng"] > 0 and f["pos"] <= 0.2) else 0,
    "cell_zn_up":          lambda f: 1 if (f["zn_avail"] and f["zn_move"] > 0) else 0,
    "cell_zn_down":        lambda f: 1 if (f["zn_avail"] and f["zn_move"] < 0) else 0,
    "cell_vix_hi":         lambda f: 1 if (f["vix_avail"] and f["vixr"] >= 0.95) else 0,
    "cell_vix_lo":         lambda f: 1 if (f["vix_avail"] and f["vixr"] < 0.90) else 0,
}

TEST_PL = {
    "sym_cont_open": "kontynuacja kierunku od open sesji",
    "sym_cont_bigmove": "kontynuacja po dużym ruchu (>=0.5 typowego zasięgu)",
    "sym_cont_pos_ext": "kontynuacja przy cenie na skraju zakresu (>=80% / <=20%)",
    "sym_cont_mo": "kontynuacja względem midnight open",
    "sym_cont_pdc": "kontynuacja względem PDC",
    "sym_cont_pd_beyond": "kontynuacja za PDH/PDL",
    "sym_rev_pd_sweep": "odwrócenie po sweepie PDH/PDL i powrocie",
    "sym_cont_ref_first": "kontynuacja: pierwszy zebrany bok zakresu ref. i cena nadal za nim",
    "sym_rev_ref_failed": "odwrócenie: pierwszy zebrany bok i powrót do środka",
    "sym_cont_es_conf": "kontynuacja za PDH/PDL z potwierdzeniem ES",
    "sym_smt": "SMT NQ/ES przy PDH/PDL",
    "sym_cont_es_agree": "kontynuacja gdy ES w tym samym kierunku",
    "sym_cont_es_disagree": "kontynuacja gdy ES przeciwnie",
    "sym_cont_bigrange": "kontynuacja gdy zasięg >= typowy",
    "sym_cont_open_vixhi": "kontynuacja przy VIX/VIX3M>=0.95",
    "sym_cont_open_vixlo": "kontynuacja przy VIX/VIX3M<0.90",
    "sym_cont_prev": "kontynuacja ruchu poprzedniej sesji",
    "sym_zn_inverse": "przeciwnie do ZN (obligacje)",
}


# ───────────────────────────── modele ─────────────────────────────
def _sig(z):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


def _model_prob(cp, f):
    """P_state (A) z jednego modelu checkpointu. Zwraca (p, imputowane_cechy)."""
    mdl = cp["A"]
    imp = []
    if mdl.get("useful") is False:     # model nie bił bazy w H1 -> pokazujemy bazę
        return float(mdl.get("base", 0.5)), imp
    if mdl["type"] == "lookup":
        x = f[mdl["feature"]]
        k = int(np.searchsorted(mdl["edges"], x, side="right"))
        k = min(max(k, 0), len(mdl["probs"]) - 1)
        p = mdl["probs"][k]
    else:
        z = mdl["intercept"]
        for name, mu, sd, b in zip(mdl["features"], mdl["means"], mdl["stds"], mdl["coefs"]):
            v = f.get(name)
            avail = {"es_move": "es_avail", "smt": "es_avail", "es_lvl": "es_avail",
                     "zn_move": "zn_avail", "vixr": "vix_avail"}.get(name)
            if v is None or (avail and not f.get(avail)) or not np.isfinite(v):
                v = mu
                imp.append(name)
            z += b * (v - mu) / sd
        p = _sig(z)
    cal = mdl.get("platt")
    if cal:
        lp = math.log(max(1e-6, p) / max(1e-6, 1 - p))
        p = _sig(cal["a"] + cal["b"] * lp)
    return float(min(0.99, max(0.01, p))), imp


def live_bias(session_id, now_ny, bars, levels, params):
    et = params.get("engine_table", params)
    S = et[session_id]
    now_m = to_m(now_ny.hour, now_ny.minute)
    if not (S["start_m"] <= now_m <= S["end_m"]):
        return {"p_state": None, "p_rest": None, "n": 0, "reason": "poza sesją"}
    lv = dict(levels or {})
    typ = lv.get("typ_range") or S["typ_fallback"]
    arr = _bars_arrays(bars)
    es = _bars_arrays(lv.get("es_bars")) if lv.get("es_bars") is not None else None
    zn = _bars_arrays(lv.get("zn_bars")) if lv.get("zn_bars") is not None else None
    f = compute_features(session_id, now_m, arr, lv, typ, es=es, es_lv=lv.get("es_levels"),
                         es_typ=lv.get("es_typ") or S.get("es_typ_fallback"), zn=zn,
                         zn_typ=lv.get("zn_typ") or S.get("zn_typ_fallback"), vixr=lv.get("vixr"))
    if f is None:
        return {"p_state": None, "p_rest": None, "n": 0, "reason": "brak zamkniętych barów"}
    cps = sorted(S["checkpoints"].values(), key=lambda c: c["m"])
    # interpolacja (A) między sąsiednimi checkpointami
    prev = [c for c in cps if c["m"] <= now_m]
    nxt = [c for c in cps if c["m"] > now_m]
    imps = []
    if prev and nxt:
        c0, c1 = prev[-1], nxt[0]
        p0, i0 = _model_prob(c0, f)
        p1, i1 = _model_prob(c1, f)
        w = (now_m - c0["m"]) / (c1["m"] - c0["m"])
        p_state = (1 - w) * p0 + w * p1
        imps = i0 + i1
        cpr = c0
    elif prev:   # po ostatnim checkpoincie: interpolacja do końca sesji, gdzie wynik jest już znany (1/0)
        cpr = prev[-1]
        p0, imps = _model_prob(cpr, f)
        p_end = 0.99 if f["move"] > 0 else (0.01 if f["move"] < 0 else 0.5)
        w = (now_m - cpr["m"]) / max(1, S["end_m"] - cpr["m"])
        p_state = (1 - w) * p0 + w * p_end
    else:   # przed pierwszym checkpointem: baza -> pierwszy checkpoint
        c1 = nxt[0]
        p1, imps = _model_prob(c1, f)
        w = max(0.0, (now_m - S["start_m"]) / max(1, c1["m"] - S["start_m"]))
        p_state = (1 - w) * S["base_state"] + w * p1
        cpr = None
    # (B) dalszy ruch: tylko reguły, które przeszły test; inaczej baza
    p_rest, n, why = None, 0, []
    ref_cp = cpr if cpr is not None else cps[0]
    p_rest = ref_cp["B"]["base_rest"]
    n = ref_cp["A"].get("n_train", 0)
    for r in ref_cp["B"]["rules"]:
        s = TESTS[r["test"]](f)
        if s == 0:
            continue
        key = "p_up_if_pos" if s > 0 else "p_up_if_neg"
        if r.get(key) is None:
            continue
        p_rest, n = r[key], r["n_pos" if s > 0 else "n_neg"]
        why.append(f"reguła {r['test']} ({TEST_PL.get(r['test'], r['test'])})")
        break
    hh = int(now_m // 60 + 18) % 24
    side = "byczy" if p_state >= 0.5 else "niedźwiedzi"
    reason = (f"{session_id} {hh:02d}:{int(now_m % 60):02d}: stan sesji {side} {max(p_state, 1 - p_state) * 100:.0f}% "
              f"(ruch {f['move']:+.2f} typ., pozycja {f['pos'] * 100:.0f}% zakresu, "
              f"{'nad' if f['move'] > 0 else 'pod' if f['move'] < 0 else 'równo z'} open)")
    if why:
        reason += f"; dalszy ruch w górę {p_rest * 100:.0f}% — " + why[0]
    else:
        reason += f"; dalszy ruch: brak przewagi, baza {p_rest * 100:.0f}%"
    if imps:
        reason += f"; brak danych {sorted(set(imps))} -> średnia"
    return {"p_state": round(float(p_state), 4), "p_rest": round(float(p_rest), 4), "n": int(n),
            "reason": reason, "features": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()}}
