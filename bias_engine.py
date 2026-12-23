"""
Indicators Are The Future — NQ Session Bias Engine
Pobiera dane z yfinance, liczy bias ilościowy na 4 sesje (Azja, Londyn, NY AM, NY PM)
i zapisuje wynik do data.json (czyta go strona index.html).

Modele (wszystkie sumowane w jednostkach logit → P(wzrost)):
  1. Łańcuch Markowa sesji   – P(sesja rośnie | poprzednia rosła/spadała), 60 dni danych 5m
  2. Momentum (TSMOM)         – 20-dniowy zwrot / zmienność + położenie względem EMA50
  3. Mean reversion           – z-score ceny względem SMA20 (fade skrajności > 2σ)
  4. Model obligacje + dolar  – regresja dziennych zwrotów NQ na ZN (10Y) i DX (dolar),
                                zastosowana do ruchu ZN/DX od wczorajszego zamknięcia
  5. Reżim zmienności         – VIX / VIX3M (backwardation = risk-off)
  6. Kalendarz makro          – ForexFactory (USD, high/medium); po publikacji: niespodzianka vs prognoza
Walidacja: walk-forward trafność modeli 1+2 na historii + bieżąca historia trafności (history.json).
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import datetime as dt
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
PL = ZoneInfo("Europe/Warsaw")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(OUT_DIR, "data.json")
HIST_PATH = os.path.join(OUT_DIR, "history.json")

SESS = [
    # id, nazwa, start (offset dni, h, m), koniec (offset dni, h, m) – czas NY
    ("asia", "Azja",   (-1, 18, 0), (0, 0, 0)),
    ("lon",  "Londyn", (0, 2, 0),   (0, 5, 0)),
    ("nyam", "NY AM",  (0, 9, 30),  (0, 12, 0)),
    ("nypm", "NY PM",  (0, 13, 30), (0, 16, 0)),
]
SIDS = [s[0] for s in SESS]

# kalendarz: słowo kluczowe → (kierunek dla NQ gdy wynik > prognozy, skala niespodzianki, rodzaj, odwrócone znaczenie)
EVENT_MAP = [
    ("Core PCE",            -1.0, 0.1, "inf", False),
    ("PCE",                 -1.0, 0.1, "inf", False),
    ("Core CPI",            -1.0, 0.1, "inf", False),
    ("CPI",                 -1.0, 0.1, "inf", False),
    ("Core PPI",            -1.0, 0.1, "inf", False),
    ("PPI",                 -1.0, 0.1, "inf", False),
    ("Average Hourly",      -1.0, 0.1, "inf", False),
    ("Inflation Expect",    -0.7, 0.2, "inf", False),
    ("Price Index",         -1.0, 0.1, "inf", False),
    ("Non-Farm",            -0.6, 50,  "job", False),
    ("ADP",                 -0.4, 40,  "job", False),
    ("Unemployment Claims", 0.4,  10,  "job", True),
    ("Unemployment Rate",   0.5,  0.1, "job", True),
    ("JOLTS",               -0.4, 0.3, "job", False),
    ("Retail Sales",        0.5,  0.3, "gro", False),
    ("ISM",                 0.6,  1.0, "gro", False),
    ("PMI",                 0.4,  1.0, "gro", False),
    ("GDP",                 0.5,  0.5, "gro", False),
    ("Consumer Sentiment",  0.3,  2.0, "gro", False),
    ("Consumer Confidence", 0.3,  2.0, "gro", False),
    ("Federal Funds Rate",  -1.5, 0.25, "fed", False),
]
KIND_TXT = {
    "inf": ("inflacja gorętsza od prognozy → mniej obniżek stóp w wycenie, rentowności w górę → presja na tech",
            "inflacja chłodniejsza od prognozy → więcej obniżek w wycenie, rentowności w dół → wsparcie dla tech"),
    "job": ("rynek pracy mocniejszy od prognozy → Fed bez pośpiechu z cięciami, krótki koniec krzywej w górę",
            "rynek pracy słabszy od prognozy → rośnie szansa na cięcia, krótki koniec krzywej w dół"),
    "gro": ("gospodarka mocniejsza od prognozy → lepsze perspektywy zysków, apetyt na ryzyko",
            "gospodarka słabsza od prognozy → obawy o spowolnienie, risk-off"),
    "fed": ("Fed bardziej jastrzębi od wyceny rynku → droższy pieniądz, presja na tech",
            "Fed bardziej gołębi od wyceny rynku → tańszy pieniądz, wsparcie dla tech"),
    "oth": ("wynik powyżej prognozy", "wynik poniżej prognozy"),
}


# ═══════════════════════════ POBIERANIE DANYCH ═══════════════════════════
def _clean(df: pd.DataFrame, intraday: bool) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.loc[:, ~df.columns.duplicated()].dropna(subset=["Close"])
    if intraday:
        idx = df.index
        df.index = (idx.tz_localize("UTC") if idx.tz is None else idx).tz_convert(NY)
    else:
        idx = pd.to_datetime(df.index)
        df.index = idx.tz_localize(None) if idx.tz is not None else idx
    return df


def fetch_all() -> dict:
    import yfinance as yf

    def dl(sym, period, interval):
        try:
            d = yf.download(sym, period=period, interval=interval, auto_adjust=False,
                            progress=False, prepost=True, threads=False)
            return _clean(d, interval not in ("1d", "1wk"))
        except Exception as e:  # pragma: no cover
            print(f"[warn] {sym} {interval}: {e}", file=sys.stderr)
            return pd.DataFrame()

    return {
        "nq5":   dl("NQ=F", "59d", "5m"),
        "nqD":   dl("NQ=F", "2y", "1d"),
        "zn5":   dl("ZN=F", "5d", "5m"),
        "znD":   dl("ZN=F", "2y", "1d"),
        "dx5":   dl("DX=F", "5d", "5m"),
        "dxD":   dl("DX=F", "2y", "1d"),
        "dxy5":  dl("DX-Y.NYB", "5d", "5m"),
        "dxyD":  dl("DX-Y.NYB", "2y", "1d"),
        "tnxD":  dl("^TNX", "3mo", "1d"),
        "twoD":  dl("2YY=F", "3mo", "1d"),
        "vixD":  dl("^VIX", "1y", "1d"),
        "vix3D": dl("^VIX3M", "1y", "1d"),
        "events": fetch_calendar(),
    }


def fetch_calendar() -> list:
    try:
        import requests
        r = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=15,
                         headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"[warn] kalendarz: {e}", file=sys.stderr)
        return []


# ═══════════════════════════ NARZĘDZIA ═══════════════════════════
def logit(p): p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))
def sigm(x): return 1 / (1 + math.exp(-x))
def clip(x, a, b): return max(a, min(b, x))
def pct(x, d=2): return f"{'+' if x > 0 else ''}{x:.{d}f}%"


def target_date(now_ny: dt.datetime) -> dt.date:
    d = now_ny.date()
    if now_ny.hour >= 16:
        d += dt.timedelta(days=1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def windows(d: dt.date) -> list:
    out = []
    for sid, name, (so, sh, sm), (eo, eh, em) in SESS:
        sd, ed = d + dt.timedelta(days=so), d + dt.timedelta(days=eo)
        if sid == "asia":  # poniedziałek: Azja startuje w niedzielę 18:00
            sd = d - dt.timedelta(days=1)
        s = dt.datetime(sd.year, sd.month, sd.day, sh, sm, tzinfo=NY)
        e = dt.datetime(ed.year, ed.month, ed.day, eh, em, tzinfo=NY)
        out.append((sid, name, s, e))
    return out


def seg_return(df: pd.DataFrame, s, e):
    if df.empty:
        return None
    seg = df[(df.index >= s) & (df.index < e)]
    if len(seg) < 3:
        return None
    o, c = float(seg["Open"].iloc[0]), float(seg["Close"].iloc[-1])
    return (c / o - 1) * 100 if o else None


def session_table(nq5: pd.DataFrame) -> pd.DataFrame:
    if nq5.empty:
        return pd.DataFrame(columns=SIDS)
    days = sorted({t.date() for t in nq5.index if t.weekday() < 5})
    rows = {}
    for d in days:
        r = {sid: seg_return(nq5, s, e) for sid, _, s, e in windows(d)}
        if any(v is not None for v in r.values()):
            rows[d] = r
    return pd.DataFrame.from_dict(rows, orient="index")[SIDS].astype(float)


def prev_close(daily: pd.DataFrame, d: dt.date):
    if daily.empty:
        return None
    sub = daily[daily.index.date < d]
    return float(sub["Close"].iloc[-1]) if len(sub) else None


# ═══════════════════════════ MODELE ═══════════════════════════
def markov_tables(T: pd.DataFrame) -> dict:
    """P(sesja k rośnie | poprzednia sesja rosła / spadała) + liczności."""
    res = {}
    prev_of = {"asia": None, "lon": "asia", "nyam": "lon", "nypm": "nyam"}
    for k in SIDS:
        if k == "asia":
            x = T["nypm"].shift(1)  # NY PM poprzedniego dnia
        else:
            x = T[prev_of[k]]
        y = T[k]
        m = x.notna() & y.notna()
        x, y = x[m], y[m]
        up, dn = x > 0, x <= 0
        n_u, n_d = int(up.sum()), int(dn.sum())
        k_u, k_d = int((y[up] > 0).sum()), int((y[dn] > 0).sum())
        res[k] = {"p_up_after_up": (k_u + 1) / (n_u + 2), "p_up_after_dn": (k_d + 1) / (n_d + 2),
                  "n_up": n_u, "n_dn": n_d, "k_up": k_u, "k_dn": k_d,
                  "base": float((y > 0).mean()) if len(y) else 0.5, "sd": float(y.std()) if len(y) > 2 else 0.3,
                  "n": int(len(y))}
    return res


def trend_z(nqD: pd.DataFrame, d: dt.date):
    sub = nqD[nqD.index.date < d]["Close"] if not nqD.empty else pd.Series(dtype=float)
    if len(sub) < 60:
        return None
    lr = np.log(sub).diff().dropna()
    r20 = math.log(sub.iloc[-1] / sub.iloc[-21])
    vol20 = float(lr.iloc[-20:].std()) * math.sqrt(20)
    tz = r20 / vol20 if vol20 > 0 else 0.0
    ema50 = float(sub.ewm(span=50, adjust=False).mean().iloc[-1])
    sma20, sd20 = float(sub.iloc[-20:].mean()), float(sub.iloc[-20:].std())
    bz = (float(sub.iloc[-1]) - sma20) / sd20 if sd20 > 0 else 0.0
    return {"tz": tz, "above_ema": float(sub.iloc[-1]) > ema50, "bz": bz, "r20": r20 * 100,
            "dvol": float(lr.iloc[-20:].std()) * 100}


def rates_model(nqD, znD, dxD):
    """OLS: r_NQ = a + b_zn * r_ZN + b_dx * r_DX (dzienne zwroty %, ostatnie 120 dni)."""
    try:
        df = pd.concat([nqD["Close"].pct_change() * 100, znD["Close"].pct_change() * 100,
                        dxD["Close"].pct_change() * 100], axis=1, keys=["nq", "zn", "dx"]).dropna().iloc[-120:]
        if len(df) < 40:
            return None
        X = np.column_stack([np.ones(len(df)), df["zn"].values, df["dx"].values])
        y = df["nq"].values
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        s2 = resid @ resid / (len(y) - 3)
        cov = s2 * np.linalg.inv(X.T @ X)
        t = beta / np.sqrt(np.diag(cov))
        r2 = 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
        return {"b_zn": float(beta[1]), "b_dx": float(beta[2]), "t_zn": float(t[1]), "t_dx": float(t[2]),
                "r2": float(r2), "sd": float(df["nq"].std()), "n": len(df)}
    except Exception:
        return None


def last_vs_prev(i5: pd.DataFrame, D: pd.DataFrame, d: dt.date):
    """Zmiana % od ostatniego rozliczenia (17:00 NY) do ostatniej świecy 5m."""
    if i5.empty:
        return None
    last = i5.index[-1]
    b = last.replace(hour=17, minute=0, second=0, microsecond=0)
    if last < b:
        b -= dt.timedelta(days=1)
    while b.weekday() >= 5:
        b -= dt.timedelta(days=1)
    before = i5[i5.index < b]
    if len(before):
        pc = float(before["Close"].iloc[-1])
    else:
        pc = prev_close(D, d)
    if not pc:
        return None
    return (float(i5["Close"].iloc[-1]) / pc - 1) * 100


def parse_num(s):
    if s is None:
        return None
    m = re.search(r"-?\d+(\.\d+)?", str(s).replace(",", ""))
    return float(m.group()) if m else None


def events_for(raw: list, d: dt.date) -> list:
    out = []
    for e in raw or []:
        if e.get("country") != "USD" or e.get("impact") not in ("High", "Medium"):
            continue
        try:
            t = dt.datetime.fromisoformat(e["date"]).astimezone(NY)
        except Exception:
            continue
        if not (dt.datetime(d.year, d.month, d.day, tzinfo=NY) - dt.timedelta(hours=6)
                <= t < dt.datetime(d.year, d.month, d.day, 16, tzinfo=NY)):
            continue
        title = e.get("title", "")
        spec = next((m for m in EVENT_MAP if m[0].lower() in title.lower()), None)
        out.append({"title": title, "t": t, "impact": e.get("impact"), "fc": parse_num(e.get("forecast")),
                    "prev": parse_num(e.get("previous")), "act": parse_num(e.get("actual")),
                    "fc_raw": e.get("forecast") or "", "act_raw": e.get("actual") or "", "spec": spec})
    return sorted(out, key=lambda x: x["t"])


# ═══════════════════════════ WALIDACJA ═══════════════════════════
def walk_forward(T: pd.DataFrame, nqD: pd.DataFrame) -> dict:
    """Trafność kierunku Markov + momentum, liczona tylko na danych sprzed każdego dnia."""
    hits = {k: [0, 0] for k in SIDS}
    dates = list(T.index)
    for i in range(20, len(dates)):
        past = T.iloc[:i]
        mk = markov_tables(past)
        tr = trend_z(nqD, dates[i])
        row = T.iloc[i]
        prev_row = T.iloc[i - 1]
        for j, k in enumerate(SIDS):
            pv = prev_row["nypm"] if k == "asia" else row[SIDS[j - 1]]
            if pd.isna(pv) or pd.isna(row[k]):
                continue
            p = mk[k]["p_up_after_up"] if pv > 0 else mk[k]["p_up_after_dn"]
            sc = logit(p) * mk[k]["n"] / (mk[k]["n"] + 20)
            if tr:
                sc += 0.12 * clip(tr["tz"], -3, 3)
            if abs(sc) < 0.05:
                continue
            hits[k][1] += 1
            hits[k][0] += int((sc > 0) == (row[k] > 0))
    return {k: {"hit": h / n if n else None, "n": n} for k, (h, n) in hits.items()}


# ═══════════════════════════ GŁÓWNY SILNIK ═══════════════════════════
def build(data: dict, now_utc: dt.datetime, history: dict) -> dict:
    now = now_utc.astimezone(NY)
    d = target_date(now)
    W = windows(d)
    nq5, nqD = data["nq5"], data["nqD"]
    T = session_table(nq5)
    MK = markov_tables(T) if len(T) >= 10 else None
    TR = trend_z(nqD, d)
    if data["dxD"].empty or data["dx5"].empty:  # zapas: indeks DXY zamiast kontraktu DX
        data["dxD"], data["dx5"] = data.get("dxyD", pd.DataFrame()), data.get("dxy5", pd.DataFrame())
    RM = rates_model(nqD, data["znD"], data["dxD"])
    zn_now = last_vs_prev(data["zn5"], data["znD"], d)
    dx_now = last_vs_prev(data["dx5"], data["dxD"], d)
    EV = events_for(data.get("events"), d)
    # krzywa rentowności: ostatnia dzienna zmiana 10Y i 2Y (pb)
    def _bp(D, scale10=False):
        if D.empty or len(D) < 2:
            return None, None
        c = D["Close"].astype(float)
        if scale10 and c.iloc[-1] > 20:
            c = c / 10
        return float(c.iloc[-1]), (float(c.iloc[-1]) - float(c.iloc[-2])) * 100
    y10_lvl, y10_bp = _bp(data["tnxD"], True)
    y2_lvl, y2_bp = _bp(data["twoD"])
    CURVE = None
    if y10_bp is not None and y2_bp is not None and (abs(y10_bp) >= 1 or abs(y2_bp) >= 1):
        sp = y10_bp - y2_bp
        if y10_bp > 0 and y2_bp > 0:
            CURVE = (-0.2, "Bear steepening (10Y rośnie szybciej niż 2Y)", "rynek żąda wyższej premii za długi termin (deficyt, podaż obligacji) — najgorszy układ dla NQ") if sp > 0 else \
                    (-0.15, "Bear flattening (2Y rośnie szybciej niż 10Y)", "rynek wycenia bardziej jastrzębi Fed — presja na aktywa ryzykowne")
        elif y10_bp < 0 and y2_bp < 0:
            CURVE = (0.15, "Bull flattening (10Y spada szybciej niż 2Y)", "kapitał płynie do długich obligacji, spadek długich stóp wspiera wyceny tech") if sp < 0 else \
                    (0.1, "Bull steepening (2Y spada szybciej niż 10Y)", "rynek wycenia szybsze cięcia — zwykle byczo, chyba że powodem jest strach przed recesją")
        else:
            CURVE = (0.0, "Krzywa mieszana (2Y i 10Y w różnych kierunkach)", "brak czystego sygnału z rynku obligacji")
    WF = walk_forward(T, nqD) if len(T) >= 30 else {}

    sessions = []
    p_prev = None  # prawdopodobieństwo wzrostu poprzedniej sesji (łańcuch)
    prev_day_nypm = None
    if not T.empty:
        before = T[T.index < d]
        if len(before):
            prev_day_nypm = before["nypm"].iloc[-1]

    for j, (sid, name, s, e) in enumerate(W):
        status = "done" if now >= e else "live" if now >= s else "next"
        realized = seg_return(nq5, s, min(e, now + dt.timedelta(minutes=1))) if status != "next" else None
        why, score = [], 0.0

        def add(sc, txt, sub, cls=None, pin=False):
            nonlocal score
            score += sc
            why.append({"sc": round(sc, 3), "txt": txt, "sub": sub, "pin": pin,
                        "cls": cls or ("p" if sc > 0.02 else "n" if sc < -0.02 else "w")})

        # 1) ŁAŃCUCH MARKOWA
        if MK:
            m = MK[sid]
            prev_name = "NY PM (wczoraj)" if sid == "asia" else W[j - 1][1]
            if sid == "asia":
                pp = None if prev_day_nypm is None or pd.isna(prev_day_nypm) else (1.0 if prev_day_nypm > 0 else 0.0)
            else:
                pp = p_prev
            if pp is not None:
                p = pp * m["p_up_after_up"] + (1 - pp) * m["p_up_after_dn"]
                sc = logit(p) * m["n"] / (m["n"] + 20)
                if pp in (0.0, 1.0):
                    cond = "rosła" if pp == 1.0 else "spadała"
                    k_, n_ = (m["k_up"], m["n_up"]) if pp == 1.0 else (m["k_dn"], m["n_dn"])
                    txt = f"Statystyka sesji: gdy {prev_name} {cond}, {name} rosła w {k_}/{n_} dni ({k_ / n_ * 100 if n_ else 50:.0f}%)"
                else:
                    txt = f"Statystyka sesji: łańcuch z {prev_name} (P wzrostu poprzedniej {pp * 100:.0f}%) → {p * 100:.0f}% dla {name}"
                add(sc, txt, f"łańcuch Markowa na {m['n']} dniach danych 5m · bazowo {name} rośnie w {m['base'] * 100:.0f}% dni")

        # 2) MOMENTUM + 3) MEAN REVERSION
        if TR:
            wtr = [0.15, 0.12, 0.12, 0.10][j]
            tz = clip(TR["tz"], -3, 3)
            add(wtr * tz, f"Momentum 20 dni: {pct(TR['r20'], 1)} ({TR['tz']:+.2f}σ), cena {'nad' if TR['above_ema'] else 'pod'} EMA50",
                "trend dzienny (time-series momentum) — przewaga po stronie trendu" if abs(tz) > 0.5 else "brak wyraźnego trendu dziennego")
            if abs(TR["bz"]) > 2:
                add(-0.12 * math.copysign(abs(TR["bz"]) - 1.5, TR["bz"]),
                    f"Cena {TR['bz']:+.1f}σ od średniej 20-dniowej",
                    "rynek mocno rozciągnięty — rośnie szansa na cofnięcie (mean reversion)")

        # 4) OBLIGACJE + DOLAR (tylko sesje jeszcze nie zakończone)
        if RM and status != "done":
            wk = [0.5, 0.7, 1.0, 0.8][j]
            conf = 1.0 if max(abs(RM["t_zn"]), abs(RM["t_dx"])) >= 2 else 0.5
            if zn_now is not None:
                exp_zn = RM["b_zn"] * zn_now
                y_bp = -zn_now / 6.5 * 100  # ZN: ~6.5 lat duration → przybliżona zmiana rentowności
                add(clip(1.6 * exp_zn / RM["sd"], -1.2, 1.2) * wk * conf,
                    f"Obligacje 10Y (ZN) {pct(zn_now)} od wczoraj ≈ rentowności {'+' if y_bp > 0 else ''}{y_bp:.1f} pb",
                    (f"{'wyższe rentowności = droższy kapitał = presja na wyceny tech' if y_bp > 0 else 'niższe rentowności = tańszy kapitał = wsparcie dla tech'} · "
                     if RM["b_zn"] > 0 else
                     f"uwaga: ostatnio NQ rośnie razem z rentownościami (rynek gra wzrost gospodarczy, nie stopy), więc ten ruch {'wspiera' if exp_zn > 0 else 'obciąża'} NQ · ") +
                    f"model: NQ {RM['b_zn']:+.2f}% na każdy 1% ZN (t={RM['t_zn']:.1f}, {RM['n']} dni)")
            if dx_now is not None:
                exp_dx = RM["b_dx"] * dx_now
                add(clip(1.6 * exp_dx / RM["sd"], -0.8, 0.8) * wk * conf,
                    f"Dolar (DX) {pct(dx_now)} od wczoraj",
                    (f"{'silny dolar zacieśnia warunki finansowe' if dx_now > 0 else 'słabszy dolar luzuje warunki finansowe'} · "
                     if RM["b_dx"] < 0 else
                     f"uwaga: ostatnio NQ i dolar rosną razem, więc ten ruch {'wspiera' if exp_dx > 0 else 'obciąża'} NQ · ") +
                    f"model: NQ {RM['b_dx']:+.2f}% na każdy 1% DX (t={RM['t_dx']:.1f})")

        # 4b) KRZYWA RENTOWNOŚCI
        if CURVE and status != "done":
            lv = f" · 10Y {y10_lvl:.2f}% ({y10_bp:+.1f} pb), 2Y {y2_lvl:.2f}% ({y2_bp:+.1f} pb)"
            add(CURVE[0] * [0.5, 0.7, 1.0, 0.8][j], CURVE[1], CURVE[2] + lv)

        # 5) REŻIM ZMIENNOŚCI
        vixD, v3D = data["vixD"], data["vix3D"]
        vol_flag = 0
        if not vixD.empty:
            vix = float(vixD["Close"].iloc[-1])
            vz = (vix - float(vixD["Close"].iloc[-60:].mean())) / float(vixD["Close"].iloc[-60:].std() or 1)
            ratio = vix / float(v3D["Close"].iloc[-1]) if not v3D.empty else None
            if ratio is not None and ratio > 1.0:
                add(-0.25, f"VIX {vix:.1f} > VIX3M (struktura odwrócona, {ratio:.2f})", "rynek płaci więcej za ochronę krótkoterminową — reżim risk-off, większe ruchy")
                vol_flag += 2
            elif ratio is not None and ratio < 0.9 and j == 0:
                add(0.06, f"VIX {vix:.1f}, contango ({ratio:.2f})", "spokojny reżim zmienności — lekki dryf w górę typowy dla risk-on")
            if vz > 1.5:
                vol_flag += 1

        # 6) KALENDARZ MAKRO
        for ev in EV:
            t = ev["t"]
            si = next((i for i, w in enumerate(W) if t < w[3]), None)
            if si is None or j < si:
                continue
            pl_t = t.astimezone(PL).strftime("%H:%M")
            spec = ev["spec"] or ("", 0.0, 1.0, "oth", False)
            sign, scale, kind, inv = spec[1], spec[2], spec[3], spec[4]
            imp = 1.0 if ev["impact"] == "High" else 0.6
            label = f"{ev['title']} ({pl_t} PL)"
            if ev["act"] is not None and ev["fc"] is not None and scale:
                sur = clip((ev["act"] - ev["fc"]) / scale, -3, 3)
                decay = 1.0 if j == si else 0.55 if j == si + 1 else 0.3
                if abs(sur) < 0.5:
                    if j == si:
                        add(0, f"{label}: {ev['act_raw']} vs prognoza {ev['fc_raw']}", "zgodnie z oczekiwaniami — brak impulsu", "w")
                    continue
                up = (ev["act"] < ev["fc"]) if inv else (ev["act"] > ev["fc"])
                add(sign * sur * imp * 0.35 * decay, f"{label}: {ev['act_raw']} vs prognoza {ev['fc_raw']}",
                    KIND_TXT[kind][0 if up else 1] + (" · efekt wygasa" if j > si else ""))
            elif j == si:
                vol_flag += 2 if ev["impact"] == "High" else 1
                if ev["fc"] is not None and sign:
                    cond = f"prognoza {ev['fc_raw']}: wyżej → {'byczo' if sign > 0 else 'niedźwiedzio'}, niżej → {'niedźwiedzio' if sign > 0 else 'byczo'}"
                else:
                    cond = "publikacja o dużej wadze — możliwy gwałtowny ruch"
                add(0, f"Czeka na {label}", cond + " · nie otwieraj pozycji tuż przed publikacją", "w", pin=True)

        p_up = sigm(score)
        edge = abs(p_up - 0.5)
        bias = "bull" if p_up > 0.55 else "bear" if p_up < 0.45 else "neu"
        strength = 0 if edge < 0.05 else 1 if edge < 0.08 else 2 if edge < 0.12 else 3
        vol = "wysoka" if vol_flag >= 3 else "podwyższona" if vol_flag >= 1 else "normalna"
        why.sort(key=lambda w: (not w["pin"], -abs(w["sc"])))

        # zapamiętaj prognozę sprzed startu sesji (do rozliczenia)
        key = f"{d.isoformat()}|{sid}"
        if status == "next":
            history[key] = {"bias": bias, "p_up": round(p_up, 3)}
        frozen = history.get(key)
        if frozen and status != "next":
            bias_show, p_show, note = frozen["bias"], frozen["p_up"], "prognoza sprzed startu sesji"
        else:
            bias_show, p_show, note = bias, round(p_up, 3), None if status == "next" else "wyliczona w trakcie sesji"
        if status == "done" and realized is not None and frozen:
            history[key]["realized"] = round(realized, 3)

        sessions.append({
            "id": sid, "name": name, "status": status,
            "start": s.isoformat(), "end": e.isoformat(),
            "bias": bias_show, "p_up": p_show, "strength": strength, "vol": vol, "note": note,
            "realized": None if realized is None else round(realized, 3),
            "why": why[:7],
        })

        # prawdopodobieństwo dla następnego ogniwa łańcucha
        if status == "done" and realized is not None:
            p_prev = 1.0 if realized > 0 else 0.0
        elif status == "live" and realized is not None and MK:
            z = realized / (MK[sid]["sd"] or 0.3)
            p_prev = clip(0.5 + 0.5 * math.tanh(1.2 * z) * 0.9 + (p_up - 0.5) * 0.3, 0.02, 0.98)
        else:
            p_prev = p_up

    # dzień
    wts = [0.15, 0.2, 0.4, 0.25]
    day_logit = sum(w * logit(s["p_up"]) for w, s in zip(wts, sessions)) / sum(wts) * 1.3
    day_p = sigm(day_logit)
    drivers, seen = [], set()
    for w in sorted([w for s in sessions for w in s["why"]], key=lambda w: -abs(w["sc"])):
        if abs(w["sc"]) > 0.03 and w["txt"] not in seen:
            seen.add(w["txt"]); drivers.append(w["txt"])
        if len(drivers) == 3:
            break

    # bieżąca trafność (history.json)
    live = {k: [0, 0] for k in SIDS}
    for k, v in sorted(history.items())[-200:]:
        sid = k.split("|")[1]
        if v.get("realized") is not None and v["bias"] != "neu":
            live[sid][1] += 1
            live[sid][0] += int((v["bias"] == "bull") == (v["realized"] > 0))

    market = {}
    if not nq5.empty: market["NQ"] = round(float(nq5["Close"].iloc[-1]), 2)
    if not data["tnxD"].empty:
        tnx = float(data["tnxD"]["Close"].iloc[-1]); tnx = tnx / 10 if tnx > 20 else tnx
        market["US10Y"] = round(tnx, 3)
    if not data["twoD"].empty: market["US2Y"] = round(float(data["twoD"]["Close"].iloc[-1]), 3)
    if not data["vixD"].empty: market["VIX"] = round(float(data["vixD"]["Close"].iloc[-1]), 2)
    if zn_now is not None: market["ZN od wczoraj"] = f"{zn_now:+.2f}%"
    if dx_now is not None: market["DX od wczoraj"] = f"{dx_now:+.2f}%"

    return {
        "generated_utc": now_utc.isoformat(),
        "date": d.isoformat(),
        "sessions": sessions,
        "day": {"bias": "bull" if day_p > 0.55 else "bear" if day_p < 0.45 else "neu", "p_up": round(day_p, 3), "drivers": drivers},
        "market": market,
        "events": [{"title": e["title"], "time_pl": e["t"].astimezone(PL).strftime("%H:%M"), "impact": e["impact"],
                    "forecast": e["fc_raw"], "actual": e["act_raw"]} for e in EV],
        "validation": {"walk_forward": WF,
                       "live": {k: {"hit": (h / n if n else None), "n": n} for k, (h, n) in live.items()},
                       "rates_model": RM},
    }


def main():
    history = {}
    if os.path.exists(HIST_PATH):
        try:
            history = json.load(open(HIST_PATH))
        except Exception:
            history = {}
    data = fetch_all()
    out = build(data, dt.datetime.now(dt.timezone.utc), history)
    json.dump(out, open(DATA_PATH, "w"), ensure_ascii=False, indent=1, default=str)
    keys = sorted(history)[-400:]
    json.dump({k: history[k] for k in keys}, open(HIST_PATH, "w"), indent=1)
    print("OK", out["date"], [(s["name"], s["bias"], s["p_up"]) for s in out["sessions"]])


if __name__ == "__main__":
    main()
