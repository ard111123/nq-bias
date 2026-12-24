"""scenario_live.py — PROTOTYP dynamicznego komentarza rynkowego: 9 pól + wiek danych + kontrola, czy bias jest nadal aktualny.

    scenario(out, nq5, now, V, S, P) -> dict, który trafia do out["scen"]

out  : wynik bias_engine.build() (sessions, events, date)
V, S : wyniki predict_levels.predict_levels() i sweep_live.sweep_state() dla tej samej chwili
P    : now_params.json
Zasady: tylko świece zamknięte do `now`; procenty wyłącznie z trzech skalibrowanych źródeł (dojście do levela, zasięg, stan sesji);
przy starych danych nie ma scenariuszy. Kierunek nie ma potwierdzonej przewagi, więc zawsze podajemy oba warianty.
"""
import sys

import numpy as np
import pandas as pd
from pandas.tseries import holiday as hd

import predict_levels as pl
from now_live import c, koniec, krotka, nm, pc

NY, WAW = "America/New_York", "Europe/Warsaw"
M5 = pd.Timedelta(minutes=5)
STARE_MIN = 20           # po tylu minutach bez świec nie ma scenariuszy „na teraz”
UNIEW = 0.25             # ile typowego zasięgu sesji za otwarciem unieważnia bias (test: REPORT.md)
BRAK = "Kierunek nie ma potwierdzonej przewagi. To plan na oba warianty, a nie sygnał."
POLA = ("bias", "dlaczego", "plynnosc", "stalo", "czekamy", "wzrost", "spadek", "uniewaznia", "obserwuj")
W_SESJI = {"asia": "w Azji", "lon": "w Londynie", "nyam": "w NY AM", "nypm": "w NY PM"}
KONIEC = {"asia": "Azji", "lon": "Londynu", "nyam": "NY AM", "nypm": "NY PM"}
OKNO_Q = {"asia": (18, 24), "lon": (2, 5), "nyam": (9, 12), "nypm": (13, 16)}      # okna modelu zasięgu (quant_live.SESS)


def _utc(t):
    t = pd.Timestamp(t)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def hm(t):
    return _utc(t).tz_convert(WAW).strftime("%H:%M")


_SW = [hd.USMartinLutherKingJr, hd.USPresidentsDay, hd.USMemorialDay, hd.USLaborDay, hd.USThanksgivingDay]


def _dzien(now):
    return (_utc(now).tz_convert(NY) + pd.Timedelta(hours=6)).normalize().tz_localize(None)


def skrocona(now):
    """Dni, w które CME kończy ok. 13:00–13:15 NY: te z now_live.krotka plus święta w USA."""
    d = _dzien(now)
    return krotka(now) or (d.month, d.day) == (6, 19) or any(d in h.dates(d, d) for h in _SW)


def rynek_otwarty(now):
    """Godziny CME: nd 18:00 – pt 17:00 NY, przerwa 17–18, skrócone dni do 13:15, 25.12 i 1.01 zamknięte."""
    t = _utc(now).tz_convert(NY)
    m, w = t.hour * 60 + t.minute, t.weekday()
    d = (t + pd.Timedelta(hours=6)).date()               # dzień handlowy
    if d.weekday() >= 5 or 1020 <= m < 1080 or (d.month, d.day) in ((12, 25), (1, 1)):
        return False
    if w == 4 and m >= 1020:
        return False
    if len(hd.GoodFriday.dates(_dzien(now), _dzien(now))):
        return False
    return not (skrocona(now) and 795 <= m < 1080)


def wiek(asof, now):
    """Znacznik wieku. Strona musi go liczyć jeszcze raz u siebie (pole wazne_do), bo karta może być otwarta długo."""
    if asof is None:
        return {"stan": "niepotwierdzone", "min": None, "txt": "Brak świec NQ, nie ma czego oceniać."}
    m = int((_utc(now) - _utc(asof)) / pd.Timedelta(minutes=1))
    kiedy = hm(asof) + ("" if m < 720 else _utc(asof).tz_convert(WAW).strftime(" (%d.%m)"))
    if not rynek_otwarty(now):
        return {"stan": "historyczne", "min": m, "txt": f"Rynek jest zamknięty. Ostatnia świeca: {kiedy}."}
    if m > STARE_MIN:
        return {"stan": "historyczne", "min": m, "txt": f"Dane stoją od {kiedy}, a rynek działa. Nie używaj tego do wejścia."}
    return {"stan": "aktualne", "min": m, "txt": f"Świece do {kiedy}, sprzed {m} min."}


def typowy_zasieg(d, sid, start, end):
    """Mediana zasięgu 20 ostatnich pełnych sesji przed `start` (to samo okno co bias)."""
    dl = int((end - start) / M5)
    x = d[d.index < start]
    m = ((x.index.hour * 60 + x.index.minute) - (start.hour * 60 + start.minute)) % 1440
    x = x[m < dl * 5]
    g = x.groupby((x.index + pd.Timedelta(hours=6)).date).agg(h=("High", "max"), l=("Low", "min"), n=("Close", "size"))
    g = g[g.n >= 0.9 * dl]
    return float((g.h - g.l).iloc[-20:].median()) if len(g) >= 8 else None


def stan_biasu(y, prog):
    """y = zamknięcia 5m względem otwarcia sesji w stronę biasu (pkt). Unieważnienie przy ≤ −prog, powrót przy ≥ 0.
    Zwraca (aktualny, indeks unieważnienia, indeks powrotu)."""
    ok, i_un, i_po = True, None, None
    for i, v in enumerate(y):
        if ok and v <= -prog:
            ok, i_un, i_po = False, i, None
        elif not ok and v >= 0:
            ok, i_po = True, i
    return ok, i_un, i_po


def pcs(p):
    """Skraje bez dokładnych liczb: w teście prognozy <20% były zaniżone (11% → 20%), a >90% oparte na małej próbie."""
    return "mała" if p < 0.2 else "ok. 90%" if p > 0.9 else pc(p)


def bez_or15(L):
    """OR15 i OR30 to prawie ten sam poziom: gdy są oba po tej samej stronie, zostaje OR30."""
    ma = {e["poziom"].split()[0] for e in L if e["poziom"].endswith("OR30")}
    return [e for e in L if not (e["poziom"].endswith("OR15") and e["poziom"].split()[0] in ma)]


def _dlaczego(s, up, akt=True):
    w = [x for x in s.get("why") or [] if not x.get("ctx") and x.get("g") in ("model", "earn", "cal") and (x["sc"] > 0.02 if up else x["sc"] < -0.02)]
    w = sorted(w, key=lambda x: -abs(x["sc"]))[:2]
    if not w:
        return "Nie ma mocnego powodu. Model widzi prawie remis."
    t = "; ".join((x.get("plain") or x["txt"]).rstrip(".") for x in w).replace(" (σ)", "").replace("od 18:00 do otwarcia (ATR)", "od 18:00 NY do otwarcia").replace(" (ATR)", "")
    return f"{'Model wskazuje na' if akt else 'Powody z początku sesji'}: {t}. To słabe wskazówki: sam kierunek modelu to prawie rzut monetą."


def _szansa(cena, px, V, P, m, now):
    """Szansa dojścia do poziomu do 16:00 NY: ten sam skalibrowany wzór co boxy NQ Predict."""
    if not V or V.get("em") is None or V.get("atr") is None or 945 <= m < 1080 or skrocona(now) or (P.get("fomc") and m < 960):
        return None
    return pl.chances(P["levele"].get("cal"), abs(cena - px), None, V["em"], m, V["atr"])[0]


def _puste(now, W, asof, **kw):
    r = {"v": 1, "asof": None if asof is None else _utc(asof).isoformat(), "wazne_do": None, "wiek": W, "sesja": None,
         "aktualny": None, "przewaga": BRAK, "liczby": {}, "pola": {k: None for k in POLA}}
    r["pola"]["plynnosc"] = []
    r.update(kw)
    return r


def scenario(out, nq5, now, V=None, S=None, P=None):
    try:
        return _scenario(out, nq5, _utc(now), V, S or {}, P)
    except Exception as ex:                               # komentarz nigdy nie zatrzymuje biasu
        print(f"[warn] scenariusz: {ex!r}", file=sys.stderr)
        return _puste(now, {"stan": "niepotwierdzone", "min": None, "txt": "Nie udało się policzyć komentarza."}, None, blad=type(ex).__name__)


def _scenario(out, nq5, now, V, S, P):
    d, _ = pl.clean_bars(nq5, now, 9000)
    if d is None or not len(d):
        return _puste(now, wiek(None, now), None)
    asof, px = d.index[-1] + M5, float(d["Close"].iloc[-1])
    W = wiek(asof, now)
    if W["stan"] == "historyczne":                        # stare dane: tylko stan, żadnych scenariuszy
        r = _puste(now, W, asof)
        r["pola"]["stalo"] = f"Ostatnia znana cena NQ: {c(px)} o {hm(asof)}."
        r["pola"]["czekamy"] = "Czekam na nowe świece." if rynek_otwarty(now) else "Czekam na otwarcie rynku."
        return r
    uw = []
    ses = out.get("sessions") or []
    ny = now.tz_convert(NY)
    spodz = ny.date() if ny.hour < 16 else ny.date() + pd.Timedelta(days=1)
    while spodz.weekday() >= 5:
        spodz += pd.Timedelta(days=1)
    if str(out.get("date")) != str(spodz):
        return _puste(now, {**W, "stan": "niepotwierdzone", "txt": "Bias jest z innego dnia niż świece. Czekam na przeliczenie."}, asof)
    T = [(s, pd.Timestamp(s["start"]).tz_convert(NY), pd.Timestamp(s["end"]).tz_convert(NY)) for s in ses]
    # status liczymy od ostatniej świecy, nie od zegara: tuż po starcie sesji nie ma jeszcze jej świec
    s, st, en = next(((s, a, b) for s, a, b in T if asof < b), (None, None, None))
    if s is None or (skrocona(now) and s["id"] == "nypm"):
        r = _puste(now, W, asof)
        r["pola"].update(stalo=f"NQ: {c(px)} o {hm(asof)}.", czekamy="Dziś nie ma już sesji do oceny (skrócony dzień w USA).")
        return r
    live = asof > st
    up = s["bias"] == "bull"
    q, sid = (1 if up else -1), s["id"]
    typ = typowy_zasieg(d, sid, st, en) or (s.get("range") or {}).get("typical")
    m = d.index[-1].hour * 60 + d.index[-1].minute
    kon = koniec(now)
    x = d[(d.index >= st) & (d.index < en)] if live else d.iloc[0:0]
    if live:
        if x.index[0] - st > pd.Timedelta(minutes=10) if len(x) else True:
            uw.append("brakuje pierwszych świec sesji")
        if len(x) and len(x) < 0.85 * ((asof - st) / M5):
            uw.append("w świecach są dziury")
        if s.get("note") and not s["note"].startswith("prognoza sprzed"):
            uw.append("bias policzono już w trakcie sesji")
    if V is None or V.get("em") is None:
        uw.append("brak VIX, więc nie liczę szans dojścia")
    if S.get("uwaga"):
        uw.append("wczorajsze levele mogą być przesunięte (duża luka)" if "luka" in S["uwaga"] else "levele płynności są niepełne")
    if not typ:
        uw.append("za mało historii na próg unieważnienia")
    if uw:
        W = {**W, "stan": "niepotwierdzone", "txt": W["txt"] + " Uwaga: " + "; ".join(uw) + "."}

    # --- 1. bias i czy nadal aktualny
    kier, za, przeciw = ("byczy", "nad", "pod") if up else ("niedźwiedzi", "pod", "nad")
    slaby = abs(s["p_up"] - 0.5) < 0.05
    o = inv = None
    akt, t_un, t_po = True, None, None
    if live and len(x) and typ:
        o = float(x["Open"].iloc[0])
        prog = UNIEW * typ
        inv = round((o - q * prog) * 4) / 4
        akt, i1, i2 = stan_biasu((x["Close"].values - o) * q, abs(o - inv))
        t_un = None if i1 is None else x.index[i1] + M5
        t_po = None if i2 is None else x.index[i2] + M5
    nazwa = f"{'lekko ' if slaby else ''}{kier}" + (" (prawie remis)" if slaby else "")
    if not live and now >= st + M5:
        bias = f"{s['name']}: {nazwa}. Sesja wystartowała o {hm(st)}, czekam na jej pierwsze świece."
    elif not live:
        bias = f"{s['name']} (start {hm(st)}): {nazwa}. Prognoza może się jeszcze zmienić do startu."
    elif akt:
        bias = f"{s['name']}: {nazwa}." + (f" Cena jest teraz {przeciw} otwarciem sesji, więc bias jest pod presją." if o is not None and (px - o) * q < 0 else "")
    else:
        bias = f"{s['name']}: bias z początku sesji ({kier}) przestał być aktualny o {hm(t_un)}."
    # stan sesji (live_rule) liczy się od pełnej godziny; pokazujemy go tylko, gdy obie miary otwarcia mówią to samo
    ps = (s.get("live_bias") or {}).get("p_state") if live else None
    ps_txt = None
    if ps is not None and o is not None and (ps - 0.5) * (px - o) > 0:
        h0 = OKNO_Q[sid][0]
        t0 = st.normalize() + pd.Timedelta(hours=h0)
        b0 = d[(d.index >= t0) & (d.index < t0 + pd.Timedelta(minutes=10))]
        if len(b0) and (ps - 0.5) * (px - float(b0["Open"].iloc[0])) > 0:
            g = ps >= 0.5
            ps_txt = f"Stan sesji: {pc(max(ps, 1 - ps))} szans na zamknięcie {'nad' if g else 'pod'} {c(float(b0['Open'].iloc[0]))} (cena z {hm(t0)})."
            bias += " " + ps_txt

    # --- 3. płynność: tylko to, co jeszcze liczy się dla tej sesji
    zas = 1.5 * (typ or 150)
    po16 = d[d.index >= ny.normalize() + pd.Timedelta(hours=16)] if 960 <= m < 1080 else d.iloc[0:0]   # sweep_live nie patrzy na świece po 16:00
    czysty = lambda e: not len(po16) or not (po16["High"].max() > e["cena"] if e["poziom"].startswith("High") else po16["Low"].min() < e["cena"])
    hl = lambda e: e["poziom"].startswith(("High", "Low")) and not ("OR" in e["poziom"] and sid != "nyam")
    N = S.get("nietkniete") or {}
    U = bez_or15([dict(e, p=_szansa(e["cena"], px, V, P, m, now)) for e in N.get("nad") or [] if hl(e) and e["poziom"].startswith("High") and czysty(e) and e["cena"] > px and e["odl"] <= zas])
    D = bez_or15([dict(e, p=_szansa(e["cena"], px, V, P, m, now)) for e in N.get("pod") or [] if hl(e) and e["poziom"].startswith("Low") and czysty(e) and e["cena"] < px and e["odl"] <= zas])
    od = st if live else asof - pd.Timedelta(hours=2)
    E = [e for e in S.get("events") or [] if hl(e) and abs(px - e["cena"]) <= zas
         and (_utc(e["czas"]) >= od or abs(px - e["cena"]) <= 0.25 * (typ or 150))]
    E = sorted(bez_or15(E), key=lambda e: e["min_od"])
    pr = lambda e: f", szansa dojścia do {kon}: {pcs(e['p'])}" if e.get("p") is not None else ""
    ps_ = lambda e: f", szansa dojścia {pcs(e['p'])}" if e.get("p") is not None else ""
    plyn = [{"cena": e["cena"], "nazwa": nm(e["poziom"]), "strona": sd, "zebrany": False, "kiedy": None, "p": None if e["p"] is None else round(e["p"], 3),
             "txt": f"{c(e['cena'])} {nm(e['poziom'])}: niezebrane, {e['odl']:.0f} pkt {sd} ceną{pr(e)}."} for sd, L in (("nad", U[:2]), ("pod", D[:2])) for e in L]
    for e in E[:3]:
        g = e["kierunek"] == "góra"
        a, b = ("nad", "pod") if g else ("pod", "nad")
        co = {"zebranie": f"zebrane o {hm(e['czas'])}, cena wróciła {b} level", "akceptacja": f"przebite o {hm(e['czas'])}, cena trzyma się {a} levelem",
              "świeże": f"przebite o {hm(e['czas'])}, jeszcze bez rozstrzygnięcia"}[e["stan"]]
        plyn.append({"cena": e["cena"], "nazwa": nm(e["poziom"]), "strona": "nad" if e["cena"] > px else "pod", "zebrany": True,
                     "kiedy": _utc(e["czas"]).isoformat(), "p": None, "txt": f"{c(e['cena'])} {nm(e['poziom'])}: {co}."})

    # --- 4. co już się stało
    stalo = []
    if live and o is not None:
        r = px - o
        stalo.append(f"Od otwarcia sesji ({c(o)}) NQ {'urósł' if r > 0 else 'spadł'} o {abs(r):.0f} pkt." if abs(r) >= 1 else f"NQ jest przy otwarciu sesji ({c(o)}).")
        sw = [e for e in E if _utc(e["czas"]) >= st][:2]
        if sw:
            stalo.append("W tej sesji przebite: " + ", ".join(f"{nm(e['poziom'])} o {hm(e['czas'])}" for e in sw) + ".")
    else:
        a = _przed(d, asof)
        stalo.append(f"Przed sesją: w ostatnią godzinę NQ {'urósł' if a > 0 else 'spadł'} o {abs(a):.0f} pkt." if a is not None and abs(a) >= 1 else "Przed sesją bez ruchu w ostatnią godzinę.")
    ev = [(e, _utc(e["t"])) for e in out.get("events") or [] if e.get("t")]
    byly = [e for e, t in ev if pd.Timedelta(0) <= now - t <= pd.Timedelta(hours=2) and e.get("actual")]
    if byly:
        stalo.append(f"Dane {byly[-1]['title']} o {hm(byly[-1]['t'])}: {byly[-1]['actual']}" + (f" (prognoza {byly[-1]['forecast']})." if byly[-1].get("forecast") else "."))

    # --- 6/7. scenariusze: wspólny punkt podziału, więc warunki się wykluczają
    e0 = next((e for e in E if abs(px - e["cena"]) <= 0.5 * (typ or 150) and e["cena"] != px), None)
    hi, lo = (float(x["High"].max()), float(x["Low"].min())) if len(x) else _okno(d, asof)
    def war(gora):
        a, L = ("nad", U) if gora else ("pod", D)
        if e0:
            po = (px > e0["cena"]) == gora                # czy cena już jest po tej stronie
            w = f"Cena utrzymuje się {a} {c(e0['cena'])} ({nm(e0['poziom'])})." if po else f"Zamknięcie 5m {a} {c(e0['cena'])} ({nm(e0['poziom'])})."
            cel = next((y for y in L if (y["cena"] > e0["cena"]) == gora and y["cena"] != e0["cena"]), None)
            prog_ = e0["cena"]
        elif L and not (L[0]["odl"] > 0.5 * (typ or 150) and abs((hi if gora else lo) - px) < L[0]["odl"]):
            w, prog_ = f"Zamknięcie 5m {a} {c(L[0]['cena'])} ({nm(L[0]['poziom'])}{ps_(L[0])}).", L[0]["cena"]
            cel = L[1] if len(L) > 1 else None
        else:
            z = round((hi if gora else lo) * 4) / 4
            co = ("high" if gora else "low") + (" tej sesji" if live else " ostatnich 2 h")
            w, prog_, cel = f"Zamknięcie 5m {a} {c(z)} ({co}).", z, L[0] if L else None
        w += f" Następny cel: {c(cel['cena'])} ({nm(cel['poziom'])}{ps_(cel)})." if cel else " Dalej nie ma niezebranego levela w zasięgu tej sesji."
        if akt:
            w += " Zgodny z biasem." if gora == up else " Przeciw biasowi."
        return w, prog_, None if cel is None else cel["cena"]
    (w_up, p_up, c_up), (w_dn, p_dn, c_dn) = war(True), war(False)

    # --- 5. na co czekamy
    cz = []
    bl = sorted([(t, e) for e, t in ev if pd.Timedelta(0) < t - now <= pd.Timedelta(minutes=90)], key=lambda z: z[0])
    if bl:
        cz.append(f"Dane {bl[0][1]['title']} o {hm(bl[0][0])}. Przed nimi łatwo o fałszywe ruchy.")
    if not live:
        cz.append(f"Start sesji {s['name']} o {hm(st)}." if now < st + M5 else f"Pierwsze świece sesji {s['name']}.")
    if e0 and e0["stan"] == "świeże":
        cz.append(f"Rozstrzygnięcie przy {c(e0['cena'])}: utrzymanie {'nad' if e0['kierunek'] == 'góra' else 'pod'} levelem albo powrót.")
    elif e0:
        cz.append(f"Reakcja przy {c(e0['cena'])} ({nm(e0['poziom'])}).")
    else:
        cz.append(f"Wyjście nad {c(p_up)} albo zejście pod {c(p_dn)}.")

    # --- 8. unieważnienie
    if not typ:
        un = "Nie mam dość danych, żeby podać próg."
    elif not live or o is None:
        un = f"Zamknięcie 5m ok. {UNIEW * typ:.0f} pkt {przeciw} otwarciem sesji. Dokładny poziom podam po starcie."
    elif not akt:
        un = f"Już się stało: o {hm(t_un)} świeca 5m zamknęła się {przeciw} {c(inv)}. Bias wróci do gry dopiero po zamknięciu 5m {za} {c(o)}. To nie jest sygnał w drugą stronę."
    else:
        un = f"Zamknięcie 5m {przeciw} {c(inv)}. Po nim sesja zwykle nie kończy się już po stronie biasu."
        if t_po is not None:
            un = f"Bias był już unieważniony o {hm(t_un)}, ale o {hm(t_po)} cena wróciła {za} otwarcie. Ponownie skreśli go zamknięcie 5m {przeciw} {c(inv)}."

    # --- 9. co obserwować dalej
    ob = []
    Q = ((s.get("quant") or {}).get("range_pts")) or {}
    if Q.get("0.5") and not skrocona(now):
        t0 = st.normalize() + pd.Timedelta(hours=OKNO_Q[sid][0]) if sid != "asia" else st
        y = d[(d.index >= t0) & (d.index < en)]
        if live and len(y):
            z = float(y["High"].max() - y["Low"].min())
            if z > Q["0.9"]:
                ob.append(f"Zasięg już {z:.0f} pkt, a w 90% przypadków kończy się poniżej {Q['0.9']}. Ruch jest rozciągnięty.")
            else:
                ob.append(f"Zasięg od {hm(t0)}: {z:.0f} pkt, prognoza na całą sesję ok. {Q['0.5']} (w 80% przypadków {Q['0.1']}–{Q['0.9']}).")
        elif not live:
            ob.append(f"Prognoza zasięgu sesji: ok. {Q['0.5']} pkt (w 80% przypadków {Q['0.1']}–{Q['0.9']}).")
    if live:
        nast = next((z for z in T if z[1] >= en), None)
        ob.append(f"Koniec {KONIEC[sid]} o {hm(en)}" + (f", potem {nast[0]['name']} od {hm(nast[1])}." if nast and not (skrocona(now) and nast[0]["id"] == "nypm") else "."))
    if skrocona(now):
        ob.append("Dziś skrócona sesja w USA, koniec ok. 19:15. Szans dojścia nie podaję, bo byłyby zawyżone.")

    return {"v": 1, "asof": asof.tz_convert("UTC").isoformat(), "wazne_do": (asof + pd.Timedelta(minutes=STARE_MIN)).tz_convert("UTC").isoformat(),
            "wiek": W, "sesja": {"id": sid, "nazwa": s["name"], "trwa": bool(live)}, "aktualny": bool(akt) if live and o is not None and typ else None,
            "przewaga": BRAK,
            "pola": {"bias": bias, "dlaczego": _dlaczego(s, up, akt), "plynnosc": plyn, "stalo": " ".join(stalo), "czekamy": " ".join(cz),
                     "wzrost": w_up, "spadek": w_dn, "uniewaznia": un, "obserwuj": " ".join(ob)},
            "liczby": {"px": px, "open": o, "inv": inv, "typ": typ, "bias": s["bias"], "prog_up": p_up, "cel_up": c_up, "prog_dn": p_dn, "cel_dn": c_dn,
                       "p_state": ps if ps_txt else None, "t_uniew": None if t_un is None else t_un.tz_convert("UTC").isoformat(),
                       "t_powrot": None if t_po is None else t_po.tz_convert("UTC").isoformat()}}


def _przed(d, asof):
    y = d[d.index >= asof - pd.Timedelta(minutes=60)]
    return float(y["Close"].iloc[-1] - y["Open"].iloc[0]) if len(y) >= 6 else None


def _okno(d, asof):
    y = d[d.index >= asof - pd.Timedelta(hours=2)]
    return float(y["High"].max()), float(y["Low"].min())
