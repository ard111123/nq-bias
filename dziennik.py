"""Cichy dziennik tropów biasu NQ (a10, 24.12.2026). Niczego nie pokazuje i nie wysyła, tylko zwraca wpisy.
dziennik(swiece, data) -> lista dictów
  swiece: DataFrame 5m; kolumny open/high/low/close/volume (wielkość liter obojętna); indeks = START świecy, czas NY
          (ze strefą albo bez). MUSZĄ być zamknięte: strona odcina start+5 min <= teraz.
  data:   dzień handlowy (18:00 poprzedniego dnia -> 17:00), 'YYYY-MM-DD'.
Wpis powstaje dopiero po zamknięciu świecy z chwili zapisu, a wynik dopiero po końcu okna. Pola 'zapis', 'kierunek',
'cena', 'sila' nie zmieniają się od późniejszych świec, więc raz zapisanego wpisu nie wolno nadpisywać (dopisać tylko 'wynik').
wynik: 1 trafiony, 0 pudło, None jeszcze nie wiadomo, 'pomin' = nie liczyć (brak świec, dzień skrócony, rolowanie, remis).
ocena(wpisy, id) -> decyzja sekwencyjna (SPRT) według stałych z REGULY, ustalonych z góry."""
import math
import numpy as np, pandas as pd
WERSJA = "a10-1"
# baza = częstość wzrostu w tym oknie (NAS100), żeby stały dryf w górę nie udawał przewagi
# p1 = baza + d; alfa 1,25% na trop (4 tropy razem 5%), moc 80%; max = koniec bez decyzji
REGULY = {
 "swieca9A":  dict(gora=.549, d=.05, max=900, min=60, opis="świeca 9:00-10:00 klasy A -> 16:00, w stronę świecy"),
 "korpus9":   dict(gora=.549, d=.06, max=800, min=60, opis="korpus 9:00-10:00 >= 60. centyla z 60 dni -> 16:00"),
 "azja1h":    dict(gora=.540, d=.12, max=200, min=40, opis="Azja: ruch 18-19 >= 0,5 typowego zasięgu -> 24:00"),
 "poc":       dict(gora=.500, d=.08, max=450, min=60, opis="nietknięty POC z wczoraj przed lustrzaną linią, od 18:05 do 17:00"),
 "kontrola":  dict(gora=.549, d=.07, max=600, min=60, opis="PRÓBA KONTROLNA: ta sama reguła na świecy 11-12 (ma wyjść zero)")}
M5 = pd.Timedelta(minutes=5)

def _czysc(s):
    d = s.copy(); d.columns = [str(c).lower() for c in d.columns]
    i = pd.DatetimeIndex(d.index); d.index = i.tz_convert("America/New_York").tz_localize(None) if i.tz is not None else i
    d = d[~d.index.duplicated(keep="last")].sort_index().dropna(subset=["open", "high", "low", "close"])
    if "volume" not in d: d["volume"] = 0.
    m = d.close.rolling(7, min_periods=1).median()      # zły tick: filtr patrzy tylko wstecz, jak clean_bars strony
    return d[((d[["open", "high", "low", "close"]].div(m, axis=0) - 1).abs() <= .025).all(axis=1)]

def _rolowania(d):
    """Yahoo skleja kontrakty w poniedziałek tygodnia wygasania (3., 6., 9., 12. miesiąc) o 11:30 NY."""
    skok = np.maximum((d.open - d.close.shift()).abs(), d.high - d.low) / d.close; t = d.index   # skok bywa w środku świecy
    return list(t[(t.month % 3 == 0) & (t.dayofweek == 0) & (t.day >= 8) & (t.day <= 18) & (t.hour * 60 + t.minute >= 660) & (t.hour * 60 + t.minute <= 720) & (skok > .006)])

def dziennik(swiece, data):
    d = _czysc(swiece); dz = pd.Timestamp(data).normalize(); t0 = dz - pd.Timedelta(hours=6)
    if dz.dayofweek > 4 or not len(d): return []
    wiem = d.index[-1] + M5                               # do tej chwili znamy świece
    d = d[d.index < t0 + pd.Timedelta(hours=23)]; rol = _rolowania(d); out = []
    T = lambda h, m=0, od=dz: od + pd.Timedelta(hours=h, minutes=m)
    okno = lambda a, b: d[(d.index >= a) & (d.index < b)]
    pelne = lambda x, a, b, u=.9: len(x) >= u * ((b - a) / M5)
    def zle(a, b): return any(a <= r < b for r in rol)
    def wpis(id, zapis, kier, x, sila, koniec, **k):
        out.append(dict(id=id, wersja=WERSJA, dzien=str(dz.date()), zapis=str(zapis), kierunek=int(kier), cena=round(float(x), 2), sila=round(float(sila), 3), koniec=str(koniec), wynik=None, ruch=None, **k)); return out[-1]
    def rozlicz(w, a, b):
        if wiem < b: return
        x = okno(a, b)
        if not pelne(x, a, b) or x.index[-1] < b - 2 * M5 or zle(a, b): w["wynik"] = "pomin"; return
        r = (x.close.iloc[-1] - w["cena"]) * w["kierunek"]; w["ruch"] = round(float(r), 2); w["wynik"] = "pomin" if r == 0 else int(r > 0)
    def klasaA(h):
        """świeca godzinowa: korpus > połowa zakresu, zamknięcie w skrajnej ćwiartce, cena o :30 poza nią"""
        a, b = T(h), T(h + 1); x = okno(a, b)
        if wiem < b or not pelne(x, a, b) or x.index[0] != a or x.index[-1] != b - M5 or zle(a, b): return None
        p = x[x.index >= T(h, 30)]; r = x.high.max() - x.low.min()
        if r <= 0 or not len(p): return None
        k = x.close.iloc[-1] - x.open.iloc[0]; cz = (x.close.iloc[-1] - x.low.min()) / r; po = (p.open.iloc[0] - x.low.min()) / r
        s = 0 if abs(k) <= .5 * r else 1 if cz > .75 and po < .75 else -1 if cz < .25 and po > .25 else 0
        return s, k, r, x.close.iloc[-1]
    # 1-2. świeca 9:00-10:00
    q = klasaA(9)
    if q:
        s, k, r, c = q; po = pd.Timestamp(T(10))
        if s: rozlicz(wpis("swieca9A", po, s, c, abs(k) / r, T(16)), po, T(16))
        h9 = d[(d.index.hour == 9) & (d.index < T(0))]; g = h9.groupby(h9.index.normalize()); kk = (g.close.last() - g.open.first()).abs()[g.size() >= 11].tail(60)
        if len(kk) >= 30 and k and (kk < abs(k)).mean() >= .6: rozlicz(wpis("korpus9", po, np.sign(k), c, (kk < abs(k)).mean(), T(16)), po, T(16))
    # 3. kontrola 11-12
    q = klasaA(11)
    if q and q[0]: rozlicz(wpis("kontrola", T(12), q[0], q[3], abs(q[1]) / q[2], T(16)), T(12), T(16))
    # 4. Azja po godzinie
    a, b = t0, t0 + pd.Timedelta(hours=1); x = okno(a, b)
    if wiem >= b and pelne(x, a, b) and x.index[0] == a and x.index[-1] == b - M5:
        e = d[(d.index.hour >= 18) & (d.index < t0)]; g = e.groupby(e.index.normalize()); z = (g.high.max() - g.low.min())[g.size() >= 65].tail(20)
        if len(z) >= 15:
            mv = (x.close.iloc[-1] - x.open.iloc[0]) / z.median()
            if abs(mv) >= .5: rozlicz(wpis("azja1h", b, np.sign(mv), x.close.iloc[-1], abs(mv), dz), b, dz)
    # 5. nietknięty POC z wczoraj
    pr = d[d.index < t0]; pr = pr.assign(td=(pr.index + pd.Timedelta(hours=6)).normalize()); pr = pr[pr.td.dt.dayofweek < 5]; g = pr.groupby("td"); n = g.size(); x = okno(t0, t0 + M5)
    if wiem >= t0 + M5 and len(x) and (n >= 240).sum() >= 10 and n.iloc[-1] >= 240 and (dz - n.index[-1]).days <= 4:
        w = g.get_group(n.index[-1]); zas = (g.high.max() - g.low.min())[n >= 240].tail(14).mean(); wa, wb = w.index[0], w.index[-1]
        if w.volume.sum() > 0 and not zle(wa, wb):
            k0 = int(w.low.min() // 10); v = np.zeros(int(w.high.max() // 10) - k0 + 1)
            for l, h, u in zip(w.low, w.high, w.volume): i, j = int(l // 10) - k0, int(h // 10) - k0; v[i:j + 1] += u / (j - i + 1)
            poc = (k0 + np.convolve(v, np.ones(3) / 3, "same").argmax() + .5) * 10; c = x.close.iloc[0]; o = poc - c
            if .05 <= abs(o) / zas <= .7 and not x.low.iloc[0] <= poc <= x.high.iloc[0]:
                e = wpis("poc", t0 + M5, np.sign(o), c, abs(o) / zas, T(17), poziom=float(poc), lustro=round(float(c - o), 2)); f = okno(t0 + M5, T(17)); hi, lo = max(poc, c - o), min(poc, c - o)
                if len(rol): f = f[f.index < min([r for r in rol if r >= t0] or [T(17)])]
                U, L = f.index[f.high >= hi], f.index[f.low <= lo]; u, l = (U[0] if len(U) else None), (L[0] if len(L) else None)
                if u is None and l is None: e["wynik"] = "pomin" if wiem >= T(17) else None
                elif u == l: e["wynik"] = "pomin"
                else: g_ = l is None or (u is not None and u < l); e["wynik"] = int(g_ == (o > 0))
    return out

def ocena(wpisy, id, alfa=.0125, beta=.2, od="2026-12-28"):
    """SPRT Walda na trafieniach ponad bazę. Liczy tylko dni >= od (wcześniejsze były już oglądane). Zwraca n, trafność, oczekiwaną bazę, LLR i decyzję."""
    R = REGULY[id]; w = [x for x in wpisy if x["id"] == id and x["wynik"] in (0, 1) and x["dzien"] >= od]; w = sorted(w, key=lambda x: x["zapis"])
    A, B = math.log((1 - beta) / alfa), math.log(beta / (1 - alfa)); s = 0.; dec = "zbieraj dalej"; n = 0; tr = 0; bz = 0.
    for x in w[:R["max"]]:
        p0 = R["gora"] if x["kierunek"] > 0 else 1 - R["gora"]; p1 = p0 + R["d"]; y = x["wynik"]; s += math.log(p1 / p0) if y else math.log((1 - p1) / (1 - p0)); n += 1; tr += y; bz += p0
        if n >= R["min"] and s >= A: dec = "POTWIERDZONY"; break
        if n >= R["min"] and s <= B: dec = "ODRZUCONY"; break
    else:
        if n >= R["max"]: dec = "KONIEC BEZ POTWIERDZENIA"
    return dict(id=id, n=n, trafnosc=round(100 * tr / n, 1) if n else None, baza=round(100 * bz / n, 1) if n else None, llr=round(s, 2), gorny=round(A, 2), dolny=round(B, 2), decyzja=dec)
