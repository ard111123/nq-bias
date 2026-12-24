"""Czemu NQ teraz idzie w dół / górę. Czyste funkcje, tylko numpy + pandas.

why_move(nq5, inne, events, now, params) -> dict (opis pól w docstringu funkcji)
SYMBOLE: co pobrać z yfinance (5m, period="5d", prepost=True).
Współwystępowanie to nie przyczyna: teksty mówią "w tym samym czasie", a "po danych"
tylko gdy ruch zaczął się najwyżej 10 min od publikacji.
"""
import json
import math

import numpy as np
import pandas as pd

NY, PL = "America/New_York", "Europe/Warsaw"
SYMBOLE = ["ES=F", "ZN=F", "DX=F", "DX-Y.NYB", "^VIX", "CL=F",
           "NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AVGO"]
_ALIAS = {"ES": ("ES=F", "ES", "es5"), "ZN": ("ZN=F", "ZN", "zn5"),
          "DX": ("DX=F", "DX-Y.NYB", "DX", "dx5", "dxy5"),
          "VIX": ("^VIX", "VIX", "vix5"), "CL": ("CL=F", "CL", "cl5")}
_M5 = pd.Timedelta(minutes=5)


def load_params(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------- pomocnicze ----------
def _utc(x):
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _norm(df, now, tick=0.025):
    """Porządek w świecach: UTC, bez duplikatów, tylko zamknięte, bez pojedynczych złych ticków."""
    try:
        if df is None or len(df) == 0:
            return None
        d = df.copy()
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        if not isinstance(d.index, pd.DatetimeIndex):
            d.index = pd.to_datetime(d.index, utc=True)
        d.index = d.index.tz_localize("UTC") if d.index.tz is None else d.index.tz_convert("UTC")
        d = d.loc[:, ~d.columns.duplicated()]
        c = pd.to_numeric(d["Close"], errors="coerce")
        o = pd.DataFrame({"C": c})
        o["H"] = pd.to_numeric(d["High"], errors="coerce") if "High" in d else c
        o["L"] = pd.to_numeric(d["Low"], errors="coerce") if "Low" in d else c
        o = o[(o.C > 0) & np.isfinite(o.C)].sort_index()
        o = o[~o.index.duplicated(keep="last")]
        o = o[o.index + _M5 <= now]
        if o.empty:
            return None
        med = o.C.rolling(5, center=True, min_periods=1).median()
        ok = (o.C / med - 1).abs() <= tick
        o, med = o[ok], med[ok]
        o["H"] = np.fmin(np.fmax(o.H, o.C), np.maximum(med * (1 + tick), o.C))
        o["L"] = np.fmax(np.fmin(o.L, o.C), np.minimum(med * (1 - tick), o.C))
        return o if len(o) else None
    except Exception:
        return None


def _sesja(t):
    n = t.tz_convert(NY)
    m = n.hour * 60 + n.minute
    if m >= 1080 or m < 120:
        return "Azja"
    return "Londyn" if m < 510 else "przed" if m < 570 else "AM" if m < 720 else "PM" if m < 960 else "po"


def _ret(o, k):
    """Log-zwroty z k świec; NaN gdy w oknie jest dziura w czasie."""
    c, t = np.log(o.C.values), o.index.values.astype("datetime64[s]").astype("int64")
    r = np.full(len(c), np.nan)
    if len(c) > k:
        v = c[k:] - c[:-k]
        v[(t[k:] - t[:-k]) != 300 * k] = np.nan
        r[k:] = v
    return r


def _slot(ix):
    n = ix.tz_convert(NY)
    return ((n.hour * 60 + n.minute) // 15).values


def _typowe(o, params):
    """Typowy ruch (ułamek ceny) dla okien 15/30/60 min o tej porze, przy obecnej zmienności."""
    prof = {w: np.array([np.nan if v is None else v for v in params["prof"][str(w)]], float) for w in (15, 30, 60)}
    s = _slot(o.index)
    u = pd.Series(np.abs(_ret(o, 3)) / prof[15][s])
    out = {}
    for w in (15, 30, 60):
        x = u.iloc[:-(3 + w // 5)]            # skala bez obecnego ruchu
        ls = []
        for n in params["skala_n"]:
            v = x.iloc[-n:].dropna()
            if len(v) >= max(12, n // 3):
                ls.append(math.log(max(v.mean(), 1e-6)))
        sc = math.exp(sum(ls) / len(ls)) if ls else params["skala_awaryjna"]
        p = prof[w][s[-1]]
        if not np.isfinite(p):
            p = float(np.nanmedian(prof[w]))
        out[w] = float(sc * p) * params["ra"][str(w)]
    return out


def _at(o, t, tol=15):
    """Ostatnia cena znana w chwili t (świeca zamknięta), nie starsza niż tol minut."""
    e = o.index + _M5
    i = e.searchsorted(t, side="right") - 1
    if i < 0 or (t - e[i]) > pd.Timedelta(minutes=tol):
        return None
    return float(o.C.iloc[i])


def _noga(o, kier, w, prog):
    """Początek bieżącej nogi: idziemy wstecz od skrajnej ceny, aż trafimy na ruch przeciwny >= prog."""
    n = len(o)
    H, L = (o.H.values, o.L.values) if kier > 0 else (-o.L.values, -o.H.values)  # szukamy dołka przed wzrostem
    a = max(0, n - w // 5)
    e = a + int(np.argmax(H[a:]))
    m, im, t = L[e], e, o.index
    for i in range(e - 1, max(-1, e - 96), -1):
        if (t[i + 1] - t[i]) > pd.Timedelta(minutes=30):
            break
        if H[i] >= m + prog and i < im:
            break
        if L[i] < m:
            m, im = L[i], i
    return im, abs(float(m)), e


def _pl(x, d=1):
    s = f"{x:+.{d}f}".replace(".", ",")
    return s.replace("-", "−")


def _pkt(x):
    return f"{abs(x):.0f} pkt"


def _czynnik(o, nq, t0, t1, params):
    """Ruch instrumentu od t0 do wspólnego końca, jego siła (z) i związek z NQ z ostatnich ok. 5 dni."""
    if o is None or len(o) < 10:
        return None
    k = o.index[-1] + _M5
    if (t1 - k) > pd.Timedelta(minutes=params["progi"]["nieswiezy_min"]):
        return None
    te = min(t1, k)
    if (te - t0) < 0.6 * (t1 - t0) or (te - t0) < pd.Timedelta(minutes=10):
        return None
    a, b, na, nb = _at(o, t0), _at(o, te, 6), _at(nq, t0), _at(nq, te)
    if None in (a, b, na, nb):
        return None
    r, rn = math.log(b / a), math.log(nb / na)
    full = math.log(float(nq.C.iloc[-1]) / na)
    if rn * full <= 0 or abs(rn) < 0.4 * abs(full):     # wspólne okno nie obejmuje głównej części ruchu
        return None
    h = o[o.index + _M5 <= t0]
    h = h[h.index >= t0 - pd.Timedelta(days=9)]
    if len(h) < 60:
        return None
    c = np.log(h.C).resample("5min").last().ffill(limit=3)
    q = max(2, int(round((te - t0) / _M5)))
    d = c.diff(q).abs().dropna()
    d = d[d > 0]
    m = (d.index.hour * 60 + d.index.minute).values
    me = te.hour * 60 + te.minute
    near = np.minimum((m - me) % 1440, (me - m) % 1440) <= 90
    d = d[near] if near.sum() >= 30 else d
    if len(d) < 20:
        return None
    typ = float(d.mean())
    n5 = np.log(nq.C[nq.index + _M5 <= t0]).resample("5min").last().ffill(limit=3).diff(12)
    x = pd.DataFrame({"x": c.diff(12)})
    x["n"] = n5.reindex(x.index)
    x = x.dropna()
    x = x[x.x != 0]
    kor = beta = None
    if len(x) >= 250:                                    # ok. dobę wspólnych danych
        x = x.clip(x.quantile(.005), x.quantile(.995), axis=1)
        if x.x.std() > 0 and x.n.std() > 0:
            kor = float(x.x.corr(x.n))
            beta = kor * float(x.n.std() / x.x.std())
    return {"r": r, "rn": rn, "z": abs(r) / typ if typ > 0 else 0.0, "kor": kor, "beta": beta, "pkt": b - a}


def _wez(inne, k):
    for a in _ALIAS.get(k, (k,)):
        v = inne.get(a)
        if v is not None and len(v):
            yield v


# ---------- kalendarz ----------
def _events(events):
    out = []
    for e in events or []:
        try:
            if e.get("country") != "USD" or e.get("impact") not in ("High", "Medium"):
                continue
            t = pd.Timestamp(e["date"])
            if t.tzinfo is None or pd.isna(t):
                continue
            out.append({"t": t.tz_convert("UTC"), "title": str(e.get("title") or "dane")[:60], "impact": e["impact"],
                        "f": e.get("forecast") or None, "p": e.get("previous") or None, "a": e.get("actual") or None})
        except Exception:
            continue
    return sorted(out, key=lambda x: (x["t"], x["impact"] != "High"))


def _najblizsze(ev, now):
    p = [e for e in ev if e["t"] > now]
    g = [e for e in p if e["impact"] == "High"] or p
    if not g:
        return None
    t = g[0]["t"]
    r = [e for e in g if e["t"] == t]
    return {"tytul": " + ".join(e["title"] for e in r[:3]), "kiedy": t.isoformat(), "pl": t.tz_convert(PL).strftime("%H:%M"),
            "za_min": int(math.ceil((t - now) / pd.Timedelta(minutes=1))),
            "waga": "wysoka" if r[0]["impact"] == "High" else "średnia", "prognoza": r[0]["f"], "poprzednio": r[0]["p"]}


def _makro(ev, start, t1, params):
    """start = koniec świecy, w której była skrajna cena, albo jej początek (rozdzielczość 5 min)."""
    lim, out = params["progi"]["makro_min"], []
    mt = pd.Timedelta(minutes=1)
    done = [e for e in ev if e["t"] + _M5 <= t1 and e["t"] >= t1 - pd.Timedelta(hours=4)]
    hit = [e for e in done if -5 <= (start - e["t"]) / mt <= lim]
    if hit:
        e = hit[0]
        odc = f": odczyt {e['a']}, prognoza {e['f']}" if e["a"] and e["f"] else f" (prognoza {e['f']}, odczytu nie mam)" if e["f"] else ""
        out.append({"typ": "makro", "zgodne": True, "waga": 0.9 if e["impact"] == "High" else 0.6,
                    "tekst": f"Ruch zaczął się po danych {e['title']} o {e['t'].tz_convert(PL).strftime('%H:%M')}{odc}."})
    else:
        near = [e for e in done if e["impact"] == "High" and e["t"] >= t1 - pd.Timedelta(minutes=60)]
        if near:
            e = near[-1]
            m = int(round((start - e["t"]) / mt))
            out.append({"typ": "makro", "zgodne": False, "waga": 0.2,
                        "tekst": f"O {e['t'].tz_convert(PL).strftime('%H:%M')} były dane {e['title']}, ale ruch zaczął się {abs(m)} min "
                                 f"{'później' if m > 0 else 'wcześniej'}, więc nie od nich."})
    return out


# ---------- główna funkcja ----------
def why_move(nq5, inne, events, now, params):
    """Zwraca dict: ruch, kierunek, sila, start_ruchu, przyczyny, najblizsze, po_ruchu, dane_do, pominiete, uwaga.
    start_ruchu = {"t": ISO UTC, "cena", "pkt"} albo None. Bez danych NQ: puste listy, nigdy wyjątek."""
    out = {"ruch": [], "kierunek": "bok", "sila": "spokojny", "start_ruchu": None, "przyczyny": [],
           "najblizsze": None, "po_ruchu": None, "dane_do": None, "pominiete": [], "uwaga": None}
    try:
        now = _utc(now)
        ev = _events(events)
        out["najblizsze"] = _najblizsze(ev, now)
        nq = _norm(nq5, now)
        if nq is None or len(nq) < 24:
            out["uwaga"] = "brak danych NQ"
            return out
        return _licz(nq, inne or {}, ev, now, params, out)
    except Exception as e:
        out.update(ruch=[], kierunek="bok", sila="spokojny", start_ruchu=None, przyczyny=[], po_ruchu=None,
                   uwaga=f"błąd: {type(e).__name__}")
        return out


def _licz(nq, inne, ev, now, params, out):
    G = params["progi"]
    t1 = nq.index[-1] + _M5
    cena = float(nq.C.iloc[-1])
    out["dane_do"] = t1.isoformat()
    if (now - t1) > pd.Timedelta(minutes=G["nq_stary_min"]):
        out["uwaga"] = "rynek zamknięty albo dane NQ stoją"
        return out
    typ = _typowe(nq, params)
    zs = {}
    for w in (15, 30, 60):
        p = _at(nq, t1 - pd.Timedelta(minutes=w), 5)
        if p is None:
            continue
        zs[w] = math.log(cena / p) / typ[w]
        out["ruch"].append({"okno_min": w, "pkt": round(cena - p, 1), "z": round(zs[w], 2), "typowo_pkt": round(typ[w] * cena, 1)})
    if not zs:
        out["uwaga"] = "za krótko po otwarciu lub dziura w danych"
        return out
    w = max(zs, key=lambda k: abs(zs[k]))
    z = zs[w]
    if abs(z) < G["bok"]:
        out["przyczyny"] = [{"typ": "brak", "zgodne": True, "waga": 0.1,
                             "tekst": f"Nic szczególnego: przez {w} min tylko {_pkt(cena * z * typ[w])}, mniej niż zwykle o tej porze."}]
        return out
    k = 1 if z > 0 else -1
    out["kierunek"] = "góra" if k > 0 else "dół"
    out["sila"] = "gwałtowny" if abs(z) >= G["gwaltowny"] else "wyraźny" if abs(z) >= G["wyrazny"] else "spokojny"
    im, c0, ie = _noga(nq, k, w, max(0.35 * abs(z) * typ[w], typ[15]) * cena)
    if (cena - c0) * k <= 0:                 # cena wróciła za początek nogi: licz od początku okna
        im = max(0, int(nq.index.searchsorted(t1 - pd.Timedelta(minutes=w), side="right")) - 1)
        c0 = float(_at(nq, t1 - pd.Timedelta(minutes=w), 5))
    ts = nq.index[im]
    out["start_ruchu"] = {"t": ts.isoformat(), "pl": ts.tz_convert(PL).strftime("%H:%M"), "cena": round(c0, 2), "pkt": round(cena - c0, 1)}
    # okno do porównań: od początku nogi, ale 15 min .. 4 h
    t0 = max(min(ts + _M5, t1 - pd.Timedelta(minutes=15)), t1 - pd.Timedelta(hours=4))
    if _at(nq, t0) is None or (math.log(cena / _at(nq, t0)) * k) <= 0:
        t0 = t1 - pd.Timedelta(minutes=w)
    ile = int(round((t1 - t0) / pd.Timedelta(minutes=1)))
    slowo = "rośnie" if k > 0 else "spada"
    P, powod, dane = [], False, 0

    if abs(z) >= G["wyrazny"]:
        mk = _makro(ev, ts, t1, params)
        P += mk
        powod |= any(p["zgodne"] for p in mk)

    # cały rynek (ES) – mówi gdzie, nie czemu
    es = next((f for f in (_czynnik(_norm(d, now), nq, t0, t1, params) for d in _wez(inne, "ES")) if f), None)
    razem = None
    if es:
        dane += 1
        ud = params["beta_es"] * es["r"] / es["rn"]
        razem = ud >= 0.5
        if razem:
            P.append({"typ": "rynek", "zgodne": True, "waga": round(min(0.5, 0.5 * ud), 2),
                      "tekst": f"Cały rynek idzie razem: S&P (ES) {_pl(es['r'] * 100, 2)}% w tym samym czasie, NQ {_pl(es['rn'] * 100, 2)}%."})
        else:
            P.append({"typ": "rynek", "zgodne": False, "waga": 0.3,
                      "tekst": f"To głównie NQ: S&P (ES) {_pl(es['r'] * 100, 2)}%, a NQ {_pl(es['rn'] * 100, 2)}% w tym samym czasie."})
    else:
        out["pominiete"].append("ES")

    # stopy, dolar, ropa – znak związku z ostatnich ok. 5 dni, bo się zmienia
    for kod, typ_ in (("ZN", "stopy"), ("DX", "dolar"), ("CL", "ropa")):
        f = next((f for f in (_czynnik(_norm(d, now, 0.06 if kod == "CL" else 0.025), nq, t0, t1, params) for d in _wez(inne, kod)) if f), None)
        if not f:
            out["pominiete"].append(kod)
            continue
        dane += 1
        if f["z"] < G["czynnik_z"]:
            continue
        up = f["r"] > 0
        pr = _pl(f["r"] * 100, 2) + "%"
        co = {"ZN": f"Rentowności {'spadają' if up else 'rosną'} (obligacje ZN {pr})",
              "DX": f"Dolar {'rośnie' if up else 'spada'} ({pr})", "CL": f"Ropa {'rośnie' if up else 'spada'} ({pr})"}[kod]
        if f["kor"] is None or abs(f["kor"]) < G["kor_min"]:
            P.append({"typ": typ_, "zgodne": False, "waga": 0.1, "tekst": f"{co}, ale ostatnio nie chodzi to w parze z NQ."})
        elif f["kor"] * f["r"] * f["rn"] > 0:
            powod = True
            wg = min(1.0, abs(f["beta"] * f["r"] / f["rn"])) * min(1.0, abs(f["kor"]) * 1.5)
            P.append({"typ": typ_, "zgodne": True, "waga": round(max(0.2, min(0.7, wg)), 2),
                      "tekst": f"{co} w tym samym czasie, a w ostatnich dniach NQ zwykle wtedy {'rósł' if k > 0 else 'spadał'}."})
        else:
            P.append({"typ": typ_, "zgodne": False, "waga": 0.1, "tekst": f"{co}, ale przy tym NQ ostatnio szedł w drugą stronę, więc to nie tłumaczy ruchu."})

    # VIX – lustro strachu, nie powód
    f = next((f for f in (_czynnik(_norm(d, now, 0.3), nq, t0, t1, params) for d in _wez(inne, "VIX")) if f), None)
    if f and f["z"] >= G["czynnik_z"]:
        zg = f["r"] * k < 0
        P.append({"typ": "vix", "zgodne": zg, "waga": 0.25 if zg else 0.15,
                  "tekst": f"VIX {_pl(f['pkt'], 1)} pkt w tym samym czasie: " +
                           (("rynek dokupuje ochronę." if k < 0 else "strach opada.") if zg else "to nietypowe przy takim ruchu NQ.")})
    if not f:
        out["pominiete"].append("VIX")

    # największe spółki
    sp = {}
    for s in params["wagi"]:
        g = next((g for g in (_czynnik(_norm(d, now, 0.08), nq, t0, t1, params) for d in _wez(inne, s)) if g), None)
        if g:
            sp[s] = (g, params["wagi"][s] * g["r"] / g["rn"])
        else:
            out["pominiete"].append(s)
    if sp:
        dane += 1
        top = sorted(sp, key=lambda s: -sp[s][1])
        g, ud = sp[top[0]]
        zg = [s for s in sp if sp[s][0]["r"] * k > 0]
        if ud >= G["spolka_udzial"] and g["z"] >= G["spolka_z"]:
            powod = True
            P.append({"typ": "megacap", "zgodne": True, "waga": round(min(0.8, 0.3 + ud), 2),
                      "tekst": f"{top[0]} {_pl(g['r'] * 100)}% w tym samym czasie, to odpowiada za ok. {min(100, round(ud * 100 / 5) * 5)}% ruchu NQ."})
        elif len(sp) >= 5 and len(zg) >= 0.75 * len(sp):
            P.append({"typ": "megacap", "zgodne": True, "waga": 0.3,
                      "tekst": f"Razem z NQ {slowo} {len(zg)} z {len(sp)} największych spółek, najmocniej ciągnie {top[0]} ({_pl(g['r'] * 100)}%)."})
        elif len(sp) >= 5 and len(zg) <= 0.4 * len(sp):
            P.append({"typ": "megacap", "zgodne": False, "waga": 0.2, "tekst": f"Tylko {len(zg)} z {len(sp)} największych spółek idzie razem z NQ."})

    # technika: same fakty z wykresu
    ny = ts.tz_convert(NY)
    m = ny.hour * 60 + ny.minute
    if 565 <= m <= 580 and ny.weekday() < 5 and "AM" == _sesja(nq.index[-1]):
        o_ = ny.normalize() + pd.Timedelta(hours=9, minutes=30)
        P.append({"typ": "technika", "zgodne": True, "waga": 0.35,
                  "tekst": f"Ruch zaczął się przy otwarciu giełdy w USA ({o_.tz_convert(PL).strftime('%H:%M')}), od tego czasu {_pkt(cena - c0)}."})
    pop = nq.iloc[:im]
    pop = pop[pop.index >= ts - pd.Timedelta(hours=24)]
    if len(pop) >= 100:
        lv = float(pop.L.min()) if k < 0 else float(pop.H.max())
        if (cena - lv) * k > 0:
            P.append({"typ": "technika", "zgodne": True, "waga": 0.3,
                      "tekst": f"Po drodze NQ przebił {'dołek' if k < 0 else 'szczyt'} z poprzednich 24 h ({lv:.0f}) i jest {_pkt(cena - lv)} {'niżej' if k < 0 else 'wyżej'}."})
    ext = float(nq.L.iloc[ie]) if k < 0 else float(nq.H.iloc[ie])
    if abs(cena - ext) >= max(0.35 * abs(ext - c0), 0.7 * typ[15] * cena):
        P.append({"typ": "technika", "zgodne": False, "waga": 0.3,
                  "tekst": f"Od {'dołka' if k < 0 else 'szczytu'} {ext:.0f} NQ już {'odbił' if k < 0 else 'cofnął'} o {_pkt(cena - ext)}."})

    if not powod:
        if out["sila"] == "spokojny":
            tx, wg = f"Zwykły ruch jak na tę porę: {_pkt(cena - c0)} od {out['start_ruchu']['pl']}.", 0.3
        elif not dane:
            tx, wg = "Nie mam teraz świeżych danych z innych rynków, więc nie wiem, skąd ten ruch.", 0.6
        elif razem:
            tx, wg = "Nie widać powodu w danych, wygląda na ruch techniczny całego rynku.", 0.6
        elif razem is None:
            tx, wg = "Nie widać powodu w danych, które mam (brakuje S&P).", 0.6
        else:
            tx, wg = "Nie widać powodu w danych, wygląda na ruch techniczny samego NQ.", 0.6
        P.append({"typ": "brak", "zgodne": True, "waga": wg, "tekst": tx})
    out["przyczyny"] = sorted(P, key=lambda p: (not p["zgodne"], -p["waga"]))
    out["okno_porownania_min"] = ile

    if abs(z) >= 1.5:
        q = params["po_ruchu"].get(f"{w}|{2.5 if abs(z) >= 2.5 else 1.5}|{_sesja(nq.index[-1])}")
        if q:
            out["po_ruchu"] = {"p_kontynuacji": q["p"], "baza": q["b"], "n": q["n"], "przewaga": q["adv"], "okno_min": w,
                               "okresy": dict(zip(("2022-24", "2025", "2026"), q["okresy"])),
                               "tekst": ("Po takim ruchu częściej jest " + ("kontynuacja" if q["p"] > q["b"] else "powrót") + "." if q["adv"] else
                                         f"Po takim ruchu dalej w tę samą stronę szło {q['p'] * 100:.0f}% razy (n={q['n']}), czyli rzut monetą.")}
    return out
