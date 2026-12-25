"""now_live.py — komentarz na żywo („co się teraz dzieje”) i levele NQ Predict dla strony.
attach(out, data, now, prev) dopisuje out["teraz"] i out["lv2"]. Błąd tutaj nigdy nie zatrzymuje biasu.
Wnioski z badań: levele i przebicia nie dają przewagi nad losową linią, więc teksty opisują sytuację, a nie sygnał."""
import json
import os
import sys

import pandas as pd

import dodatki as DOD
import kalendarz as KAL
import predict_levels as pl
import sweep_live as sw
import why_live as wl

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "now_params.json")
NAZWY = {"Low OR15": "low pierwszych 15 min NY", "High OR15": "high pierwszych 15 min NY", "Low OR30": "low pierwszych 30 min NY",
         "High OR30": "high pierwszych 30 min NY", "Otwarcie 18:00": "otwarcie dnia (18:00 NY)", "Otwarcie 0:00": "otwarcie o północy NY",
         "Low RTH wczoraj": "low wczorajszej sesji NY", "High RTH wczoraj": "high wczorajszej sesji NY",
         "Low dnia wczoraj": "low wczoraj", "High dnia wczoraj": "high wczoraj"}


SWIEZE_MIN = 60        # zebranie, po którym cena wróciła dawniej, nie jest już bieżącym scenariuszem


def nm(p):
    return NAZWY.get(p, p[:1].lower() + p[1:] if p else p)


def c(x):
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def minus(t):
    return t.replace(": -", ": −")


def q4(x):
    return None if x is None else round(x * 4) / 4


def pc(x):
    return f"{int(100 * x + 0.5)}%"


def fetch5(symbols):
    """Jedno zapytanie po wszystkie rynki 5m; brak danych = pusty słownik."""
    try:
        import yfinance as yf
        d = yf.download(symbols, period="5d", interval="5m", prepost=True, group_by="ticker", progress=False, auto_adjust=False, threads=True)
        out = {}
        for s in symbols:
            try:
                x = d[s].dropna(subset=["Close"])
                if len(x):
                    out[s] = x
            except Exception:
                continue
        print(f"[info] rynki 5m: {len(out)}/{len(symbols)}", file=sys.stderr)
        return out
    except Exception as e:
        print(f"[warn] rynki 5m: {e}", file=sys.stderr)
        return {}


def head(W, px):
    m60 = next((r for r in W["ruch"] if r["okno_min"] == 60), None)
    s = W.get("start_ruchu")
    if W["kierunek"] == "bok" or not s:
        return minus("Bez wyraźnego kierunku" + (f": {m60['pkt']:+.0f} pkt w ostatnią godzinę" if m60 and m60["pkt"] is not None else ""))
    slowo = {"spokojny": ("Spada", "Rośnie"), "wyraźny": ("Wyraźnie spada", "Wyraźnie rośnie"), "gwałtowny": ("Gwałtownie spada", "Gwałtownie rośnie")}[W["sila"]][W["kierunek"] == "góra"]
    zg = [r for r in W["ruch"] if r["pkt"] and r["pkt"] * (1 if W["kierunek"] == "góra" else -1) > 0]
    big = max(zg, key=lambda r: abs(r["pkt"]), default=None)
    if big and abs(s["pkt"]) < 0.6 * abs(big["pkt"]):      # bieżąca noga dopiero się zaczęła: pokaż okno, które dało siłę
        return minus(f"{slowo}: {big['pkt']:+.0f} pkt w {big['okno_min']} min")
    return minus(f"{slowo}: {s['pkt']:+.0f} pkt od {s['pl']}")


def ins(n):
    return n.replace("otwarcie", "otwarciem", 1)      # „jest nad otwarciem”


def temu(m):
    m = int(m)
    return f"{m} min" if m < 120 else f"{int(m / 60 + 0.5)} h"


def koniec(now):
    """16:00 NY w czasie PL (w tygodniach rozjazdu zmiany czasu to 21:00, nie 22:00)."""
    ny = pd.Timestamp(now).tz_convert("America/New_York")
    k = (ny + pd.Timedelta(hours=6)).normalize().tz_localize(None) + pd.Timedelta(hours=16)
    return k.tz_localize("America/New_York").tz_convert("Europe/Warsaw").strftime("%H:%M")


def krotka(now):
    """Skrócony dzień CME (Wigilia, 3 lipca, dzień po Święcie Dziękczynienia, święta USA)."""
    return KAL.krotki((pd.Timestamp(now).tz_convert("America/New_York") + pd.Timedelta(hours=6)).date())


def manip(S, now):
    E, g = S.get("events") or [], S.get("glowne")
    if g is None or g >= len(E):
        ny = pd.Timestamp(now).tz_convert("America/New_York")
        if 925 <= ny.hour * 60 + ny.minute < 1080:
            return {"label": "Koniec sesji NY", "cls": "", "text": "Pod koniec dnia nie oceniam przebić. Ocena wróci po otwarciu o 18:00 NY."}, None
        px = S.get("cena")
        poza = [e for e in E if px is not None and (px - e["cena"]) * (-1 if e["kierunek"] == "dół" else 1) > 0 and not e["poziom"].startswith("Otwarcie")]
        if poza:
            e = min(poza, key=lambda e: abs(px - e["cena"]))
            return {"label": "Nic świeżego do oceny", "cls": "",
                    "text": f"Cena jest już {abs(px - e['cena']):.0f} pkt {'pod' if e['kierunek'] == 'dół' else 'nad'} {ins(nm(e['poziom']))} ({c(e['cena'])}), przebitym {temu(e['min_od'])} temu. Żadne nowe przebicie nie czeka na ocenę."}, None
        return {"label": "Nic do oceny", "cls": "", "text": "Cena nie przebija teraz żadnego ważnego high ani low w pobliżu."}, None
    e = E[g]
    dn = e["kierunek"] == "dół"
    gdzie, wroc = ("pod", "nad") if dn else ("nad", "pod")
    n, ce, m, ms = nm(e["poziom"]), c(e["cena"]), int(e["min_od"]), int(e.get("min_stanu") or 0)
    ile = temu(m) + " temu"
    if e["stan"] == "świeże":
        t = f"Cena {ile} wyszła {gdzie} {n} ({ce}), najdalej o {e['glebokosc']:.0f} pkt. To może być zbieranie stopów albo początek wybicia, jeszcze tego nie widać."
        if m > 30:
            t = f"Cena {ile} wyszła {gdzie} {n} ({ce}), najdalej o {e['glebokosc']:.0f} pkt, i od tego czasu przechodzi przez ten level w obie strony. Nie widać ani czystego zebrania stopów, ani wybicia."
        elif e.get("wraca60") is not None:
            t += f" Zwykle takie przebicie wraca w ciągu godziny w {pc(e['wraca60'])} przypadków, ale przez losową linię cena wraca prawie tak samo często ({pc(e['wraca60_los'])})."
        return {"label": "Za wcześnie, przebicie jest świeże" if m <= 30 else "Nierozstrzygnięte, cena miele level", "cls": "uw", "text": t}, e
    if e["stan"] == "zebranie":
        if n.startswith("otwarcie"):
            return {"label": "Powrót przez otwarcie", "cls": "", "text": f"Cena była {gdzie} {ins(n)} ({ce}) i wróciła {wroc} nie. To nie jest high ani low, więc nie nazywam tego zebraniem stopów."}, e
        if ms > SWIEZE_MIN:
            return {"label": "Starsze zebranie, nic świeżego", "cls": "", "text": f"Cena wyszła {gdzie} {n} ({ce}) {ile} i wróciła {temu(ms)} temu. "
                    f"To już historia, a nie bieżący sygnał."}, None
        if m - ms >= 30:
            return {"label": "Powrót po dłuższym wybiciu", "cls": "", "text": f"Cena wyszła {gdzie} {n} ({ce}) {ile}, najdalej o {e['glebokosc']:.0f} pkt, a wróciła {wroc} ten level dopiero {temu(ms)} temu. To za długo na klasyczną manipulację, wybicie po prostu się nie utrzymało."}, e
        return {"label": "Wygląda na manipulację: stopy zebrane", "cls": "up" if dn else "dn",
                "text": f"Cena {ile} wyszła {gdzie} {n} ({ce}) o {e['glebokosc']:.0f} pkt i szybko zamknęła się z powrotem {wroc} nim. Tak wygląda zebranie stopów. "
                        f"To opis, a nie sygnał: po takim powrocie cena szła dalej w tę stronę tylko w ok. 48% przypadków."}, e
    t = f"Cena trzyma się {gdzie} {ins(n)} ({ce}) od {temu(ms)}, więc to wygląda na prawdziwe wybicie, a nie na fałszywy ruch."
    if e.get("p_powrot") is not None and e.get("do"):
        t += f" Szansa, że o {pd.Timestamp(e['do']).tz_convert('Europe/Warsaw').strftime('%H:%M')} będzie z powrotem {wroc} nim: {pc(e['p_powrot'])}."
    return {"label": "Raczej nie, wybicie się utrzymuje", "cls": "dn" if dn else "up", "text": t}, e


def szukaj(W, S, e, V, ses, now):
    o = []
    if e:
        dn, n, ce = e["kierunek"] == "dół", nm(e["poziom"]), c(e["cena"])
        ext = c(e["cena"] - e["glebokosc"] if dn else e["cena"] + e["glebokosc"]) + f" ({e['glebokosc']:.0f} pkt od levela)"
        if e["stan"] == "świeże":
            o.append(f"{'Long' if dn else 'Short'} dopiero po zamknięciu 5m z powrotem {'nad' if dn else 'pod'} {ce}. Scenariusz psuje wyjście {'pod' if dn else 'nad'} {ext}.")
            o.append(f"{'Short' if dn else 'Long'}, jeśli cena utrzyma się {'pod' if dn else 'nad'} {ce} i przetestuje go z drugiej strony.")
        elif e["stan"] == "zebranie":
            if n.startswith("otwarcie"):
                o.append(f"{ce} to teraz {'wsparcie' if dn else 'opór'}: {'long' if dn else 'short'} przy powrocie do niego, jeśli zobaczysz FVG lub OB.")
            else:
                dlugo = int(e["min_od"]) - int(e.get("min_stanu") or 0) >= 30
                psuje = f"zamknięcie 5m z powrotem {'pod' if dn else 'nad'} tym levelem" if dlugo else f"wyjście {'pod' if dn else 'nad'} {ext}"
                o.append(f"{'Long' if dn else 'Short'} przy powrocie do {ce} (FVG lub OB przy levelu). Scenariusz psuje {psuje}.")
        else:
            o.append(f"{'Short' if dn else 'Long'} przy reteście {ce} od {'dołu' if dn else 'góry'}. Zamknięcie 5m z powrotem {'nad' if dn else 'pod'} tym levelem psuje scenariusz.")
    else:
        N = S.get("nietkniete") or {}
        for k, t in (("nad", "Najbliższe niezebrane high nad ceną"), ("pod", "Najbliższe niezebrane low pod ceną")):
            hl = [x for x in N.get(k) or [] if not x["poziom"].startswith("Otwarcie")]
            if hl:
                o.append(f"{t}: {nm(hl[0]['poziom'])} {c(hl[0]['cena'])} ({hl[0]['odl']:.0f} pkt). Patrz, co cena zrobi po dojściu.")
    B = sorted((V or {}).get("boxes") or [], key=lambda b: -(b["p"] or 0))
    if B and (B[0]["p"] or 0) >= 0.5:
        b = B[0]
        o.append(f"Level z największą szansą dojścia: {c(q4(b['mid']))} ({'nad' if b['side'] == 'up' else 'pod'} ceną, {pc(b['p'])} do {koniec(now)}).")
    if ses and ses.get("p_up") is not None and ses.get("bias") in ("bull", "bear"):
        up = ses["bias"] == "bull"
        o.append(f"Bias sesji {ses['name']}: {'byczy' if up else 'niedźwiedzi'} {pc(ses['p_up'] if up else 1 - ses['p_up'])}, więc {'long' if up else 'short'} jest z nim zgodny.")
    nb = W.get("najblizsze")
    if nb and nb.get("za_min") is not None and 0 <= nb["za_min"] <= 90:
        o.append(f"Za {nb['za_min']} min dane: {nb['tytul']} ({nb['pl']}). Przed publikacją łatwo o fałszywe ruchy.")
    if krotka(now):
        o.append("Dziś skrócona sesja w USA (koniec ok. 13:15 NY, 19:15 u Ciebie). Obroty są małe.")
    return o


def dziennik(prev, date, asof, W, e, M, H):
    old = prev.get("teraz") if isinstance(prev, dict) else None
    old = old if isinstance(old, dict) else {}
    log = [x for x in old.get("log") or [] if isinstance(x, dict) and x.get("t") and x.get("txt")] if old.get("date") == date and isinstance(old.get("log"), list) else []
    klucze = {x.get("k") for x in log}
    if e and e["stan"] != "świeże":
        k = f"{e['poziom']}|{e['kierunek']}|{e['czas']}|{e['stan']}"
        if k not in klucze and e["min_od"] <= 180:
            gdzie = "pod" if e["kierunek"] == "dół" else "nad"
            log.append({"t": asof, "k": k, "txt": (f"{'Zebranie stopów' if M['label'].startswith('Wygląda') else 'Powrót po wybiciu'} {gdzie} {nm(e['poziom'])} ({c(e['cena'])}), cena wróciła." if e["stan"] == "zebranie"
                                                  else f"Wybicie {gdzie} {nm(e['poziom'])} ({c(e['cena'])}) się utrzymuje.")})
    if W["sila"] in ("wyraźny", "gwałtowny") and W.get("start_ruchu"):
        k = f"ruch|{W['kierunek']}|{W['start_ruchu']['t'][:13]}"
        ost = next((x for x in reversed(log) if str(x.get("k", "")).startswith("ruch|")), None)
        blisko = ost and ost["k"].split("|")[1] == W["kierunek"] and pd.Timestamp(asof) - pd.Timestamp(ost["t"]) < pd.Timedelta("60min")
        if k not in klucze and not blisko:
            pw = [p["tekst"] for p in sorted(W["przyczyny"], key=lambda p: -p["waga"]) if p["zgodne"]][:1]
            log.append({"t": asof, "k": k, "txt": H + ". " + " ".join(pw)})
    return log[-40:]


def godz20(now):
    """14:00 w Nowym Jorku po polsku."""
    return pd.Timestamp(now).tz_convert("America/New_York").normalize().replace(hour=14).tz_convert("Europe/Warsaw").strftime("%H:%M")


def lv2(V, nq5, tab, now, stare, info=""):
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
    kr = krotka(now)
    B = [] if stare or kr else V["boxes"]
    g = 2 * abs(B[0]["mid"] - B[0]["lo"]) if B else 8.0
    out = {x: V[x] for x in ("asof", "px", "em", "vix", "em_hi", "em_lo", "o18", "o0", "pdc", "emT")}
    if V.get("kh"):
        out["kh"], out["hist"], out["traf"] = V["kh"], V["hist"], V["traf"]
    else:                                              # awaryjnie: same świece, bez cofania w czasie
        print(f"[warn] historia boxów: {V.get('blad_hist')}", file=sys.stderr)
        d, _ = pl.clean_bars(nq5, now, 100)
        out["k"] = [[float(r.Open), float(r.High), float(r.Low), float(r.Close), iso(t)] for t, r in d.tz_convert("UTC").iterrows()]
    out["boxes"] = [dict(b, mid=q4(b["mid"]), lo=q4(b["lo"]), hi=q4(b["hi"]), zrodla=[s.replace(".", ",") for s in b["zrodla"]]) for b in B if b["p"] is not None]
    out["touched"] = [{"t": iso(pd.Timestamp(x["czas"]).tz_convert("UTC")), "mid": x["mid"], "h": g} for x in V["touched"]]
    up = min((b for b in B if b["side"] == "up"), key=lambda b: b["mid"], default=None)
    dn = max((b for b in B if b["side"] == "dn"), key=lambda b: b["mid"], default=None)
    if up and dn and up["p_first"] is not None and dn["p_first"] is not None:
        a, b = (up, dn) if up["p_first"] >= dn["p_first"] else (dn, up)
        k_ = max(1.0, a["p_first"] + b["p_first"])          # tylko jeden może być pierwszy, więc razem najwyżej 100%
        pa = int(100 * a["p_first"] / k_ + 0.5)
        pb = min(100 - pa, int(100 * b["p_first"] / k_ + 0.5))
        for x_, v_ in ((a, pa), (b, pb)):
            next(y for y in out["boxes"] if y["side"] == x_["side"] and y["mid"] == q4(x_["mid"]))["p_first"] = v_ / 100
        out["pierwszy"] = f"Co pierwsze? Częściej {c(q4(a['mid']))} ({pa}%) niż {c(q4(b['mid']))} ({pb}%). Zwykle wygrywa po prostu bliższy level."
    ny = pd.Timestamp(now).tz_convert("America/New_York")
    kon, mi = koniec(now), ny.hour * 60 + ny.minute
    out["do"] = kon
    if not B:
        out["pusto"] = (f"{info} Levele i szanse wrócą z nowymi świecami." if stare else
                        "Dziś skrócona sesja w USA. Szanse są sprawdzone tylko dla pełnych dni, więc ich nie pokazuję." if kr else
                        "Brak danych VIX, a bez nich nie da się policzyć szans." if V["em"] is None else
                        f"Po {godz20(now)} nie pokazuję nowych leveli, bo zostaje za mało czasu do końca dnia. Wrócą po otwarciu o północy." if 840 <= mi < 1080 else
                        f"Teraz żaden level nie ma wystarczającej szansy. Próg to {'70' if 570 <= mi < 960 else '90'}%.")
    out["jak"] = [f"Procent mówi, czy cena dojdzie do levela do {kon} (16:00 NY). Nie mówi, czy się od niego odbije.",
                  "Nowy box pojawia się, gdy ma co najmniej 90% szans (w sesji NY 70%) i nie stoi tuż przy cenie. Zostaje do dotknięcia albo do końca dnia, więc jego szansa może potem spaść. Znika wcześniej tylko wtedy, gdy spadnie poniżej 10%.",
                  "Ostrzeżenie „częściej przebija” pojawia się przy high i low wczoraj, Azji i Londynu oraz przez godzinę po CPI, NFP, PCE i FOMC. Przy dokładnym wczorajszym high lub low cena zareagowała w ok. 49% przypadków, a na losowej linii w ok. 60%.",
                  "O szansie decydują odległość, pora dnia i zmienność. Rodzaj levela i jego siła nic do niej nie dodają.",
                  "Silnik to NQ Predict z ostrzejszym wyborem, więc boxów jest mniej niż w TradingView. Dane są z Yahoo i mają ok. 10 min opóźnienia."]
    if tab:
        out["tab"] = {"tytul": "Co robi cena po dotknięciu levela", "kol": ["Rodzaj", "Odbicie", "Losowa linia", "Ile razy"], "w": tab,
                      "opis": "Odbicie = 40 pkt ruchu, zanim cena przejdzie 10 pkt dalej. Lata 2025–2026, indeks NAS100. Levele odbijają tak samo często jak losowe linie, więc samo dotknięcie to za mało na wejście."}
    return out


def wykres(out, now):
    """Dodatki do wykresu leveli: gamma, put/call i bias trwającej albo najbliższej sesji. Nie zmienia boxów ani szans."""
    X, G = out["lv2"], out.get("gamma")
    if G:
        cena = {l["name"]: l["price"] for l in out.get("levels", []) if l.get("kind") == "gex"}
        X["gamma"] = {"call": cena.get("Call wall (gamma)"), "put": cena.get("Put wall (gamma)"), "flip": cena.get("Gamma flip"), "dodatnia": bool(G["positive"])}
    pc = (out.get("sentiment") or {}).get("pc")
    if isinstance(pc, (int, float)):
        X["pcr"] = round(float(pc), 2)
    for e in out.get("events") or []:                     # godzina po ważnych danych: levele częściej pękają
        k = DOD.typ(e.get("title"))
        if k and e.get("t") and X.get("boxes"):
            t = pd.Timestamp(e["t"])
            if t <= pd.Timestamp(now) < t + pd.Timedelta(minutes=60):
                X["uwaga"] = f"Do {(t + pd.Timedelta(minutes=60)).tz_convert('Europe/Warsaw').strftime('%H:%M')} levele częściej pękają bez reakcji, bo wyszły dane: {k}."
    S = out.get("scen") or {}
    s = next((s for s in out.get("sessions", []) if s["id"] == (S.get("sesja") or {}).get("id")), None)
    if not s or s.get("p_up") is None or s.get("zamk"):
        return
    q = 0 if abs(s["p_up"] - .5) <= .0201 else 1 if s["p_up"] > .5 else -1
    ok = S.get("aktualny")
    B = [b for b in X.get("boxes", []) if b["side"] == ("up" if q > 0 else "dn")] if q and ok is not False and S["sesja"].get("trwa") else []
    cel = min(B, key=lambda b: abs(b["mid"] - X["px"]))["mid"] if B else None
    X["kier"] = {"dir": q, "nazwa": s["name"], "p": round(s["p_up"] if q >= 0 else 1 - s["p_up"], 3), "trwa": bool(S["sesja"].get("trwa")),
                 "aktualny": ok, "inv": (S.get("liczby") or {}).get("inv") if q else None, "cel": cel}


def attach(out, data, now, prev=None, inne=None):
    P = json.load(open(PATH, encoding="utf-8"))
    nq = data["nq5"]
    if nq is None or len(nq) == 0:
        return
    V, now = None, pd.Timestamp(now)
    ost = pd.DatetimeIndex(nq.index)
    ost = (ost.tz_localize("UTC") if ost.tz is None else ost.tz_convert("UTC")).max() + pd.Timedelta(minutes=5)
    SW = KAL.stan_swiec(nq.index, now)
    stare = SW["stan"] != "ok"
    pl_ = lambda t: pd.Timestamp(t).tz_convert("Europe/Warsaw").strftime("%H:%M")
    if SW["stan"] == "stare":
        dn, cena = out.get("dane") or {}, ""
        if dn.get("cena_zrodlo") == "meta":
            cena = f" Znam tylko cenę: {c(dn['cena'])} z {pl_(dn['cena_t'])}."
        info = f"Yahoo nie podaje świec NQ od {pl_(ost)}.{cena}"
        tyt = "Brak świec NQ"
    else:
        info, tyt = "Rynek jest zamknięty.", "Rynek zamknięty"
    try:
        V = pl.predict_levels(nq, data.get("vixD"), None, now, {**P["levele"], "krotki": KAL.krotki})
        if V.get("asof"):
            out["lv2"] = lv2(V, nq, P.get("tab"), now, stare, info)
    except Exception as ex:
        print(f"[warn] levele predict: {ex!r}", file=sys.stderr)
    P["fomc"] = DOD.fomc(out.get("events"))
    if P["fomc"] and out.get("lv2") and not stare:
        out["lv2"]["jak"].insert(0, "Dziś decyzja Fed. Te szanse nie znają siły ruchu po 20:00, więc mogą być za niskie.")
    try:                                               # scenariusze: 9 pól, wiek danych, czy bias jest aktualny
        import scenario_live
        out["scen"] = scenario_live.scenario(out, nq, now, V, sw.sweep_state(nq, now, P["sweep"]), P)
    except Exception as ex:
        print(f"[warn] scenariusz: {ex!r}", file=sys.stderr)
    try:
        if out.get("lv2"):
            wykres(out, now)
    except Exception as ex:
        print(f"[warn] wykres leveli: {ex!r}", file=sys.stderr)
    try:                                               # cichy test nowych szans: tylko zapis
        import scenario_live as sl
        d_, _ = pl.clean_bars(nq, now, 400)
        if not stare and not krotka(now) and d_ is not None and len(d_):
            m_ = d_.index[-1].hour * 60 + d_.index[-1].minute
            out["cien"] = DOD.cien(out, d_, now, lambda cena, px: sl._szansa(cena, px, V, {**P, "fomc": False}, m_, now))
    except Exception as ex:
        print(f"[warn] cichy test: {ex!r}", file=sys.stderr)
    if stare:
        log = dziennik(prev, out["date"], ost.isoformat(), {"sila": ""}, None, {}, "")
        out["teraz"] = {"asof": ost.isoformat(), "date": out["date"], "head": tyt, "brak_swiec": SW["stan"] == "stare",
                        "czemu": [info + " Komentarz, stan sesji i szanse wrócą z nowymi świecami."],
                        "manip": {"label": "Bez oceny", "cls": "", "text": ""}, "szukaj": [], "log": log}
        return
    try:
        S = sw.sweep_state(nq, now, P["sweep"])
        W = wl.why_move(nq, inne if inne is not None else fetch5(wl.SYMBOLE), data.get("events") or [], now, P["czemu"])
        ses = next((s for s in out["sessions"] if s.get("status") == "live"), None) or next((s for s in out["sessions"] if s.get("status") not in ("live", "done") and not s.get("zamk")), None)
        M, e = manip(S, now)
        H = head(W, S.get("cena"))
        czemu = [p["tekst"] for p in sorted(W["przyczyny"], key=lambda p: -p["waga"])][:3]
        asof = pd.Timestamp(W.get("dane_do") or now).isoformat()
        out["teraz"] = {"asof": asof, "date": out["date"], "head": H, "czemu": czemu, "manip": M, "szukaj": szukaj(W, S, e, None if krotka(now) else V, ses, now),
                        "ses_nazwa": ses["name"] if ses else None, "ses_koniec": ses["end"] if ses else None,
                        "log": dziennik(prev, out["date"], asof, W, e, M, H)}
    except Exception as ex:
        print(f"[warn] komentarz: {ex!r}", file=sys.stderr)
