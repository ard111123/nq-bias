"""
Indicators Are The Future — NQ Session Bias Engine v2
Pobiera dane z yfinance, liczy bias ilościowy na 4 sesje (Azja, Londyn, NY AM, NY PM)
i zapisuje wynik do data.json (czyta go strona index.html).

Czynniki (sumowane w jednostkach logit → P(wzrost)):
  markov   – łańcuch Markowa sesji (60 dni danych 5m)
  trend    – momentum 20 dni (TSMOM) + EMA50
  meanrev  – odchylenie od SMA20 (fade > 2σ)
  rates    – regresja NQ na obligacje 10Y (ZN)
  dollar   – regresja NQ na dolara (DX)
  curve    – krzywa rentowności 2Y/10Y
  fed      – oczekiwana stopa Fed z kontraktów ZQ
  oil      – ropa (CL)
  credit   – spready kredytowe (HYG/LQD)
  breadth  – szerokość rynku (RSP vs QQQ)
  vol      – reżim VIX/VIX3M
  macro    – kalendarz makro (niespodzianka vs prognoza)
  sent     – sentyment i pozycjonowanie: COT (CFTC), Fear & Greed (CNN), put/call QQQ
  earn     – wyniki Mag 7: oczekiwany ruch z opcji i reakcja po publikacji × waga w NQ
Backtest: 2 lata danych 1h, wagi uczone tylko gdy poprawiają trafność poza próbką.
Dodatkowo: oczekiwany zasięg sesji, kluczowe levele dnia, poziomy gamma z opcji QQQ,
samouczące się wagi czynników (od 30 rozliczonych sesji), powiadomienia Discord.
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

from features import build_rows as feat_rows, apply_model, calib_lookup, to_research_bars
import quant_live as QL; import live_io; import kalendarz as KAL; import dodatki as DOD
try:
    from live_rule import live_bias as LIVE_BIAS
except Exception:  # pragma: no cover
    LIVE_BIAS = None

NY = ZoneInfo("America/New_York")
PL = ZoneInfo("Europe/Warsaw")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(OUT_DIR, "data.json")
HIST_PATH = os.path.join(OUT_DIR, "history.json")
NOTIFY_PATH = os.path.join(OUT_DIR, "notify_state.json")
BT_PATH = os.path.join(OUT_DIR, "backtest.json")
MODEL_PATH = os.path.join(OUT_DIR, "model.json")
R2_PATH = os.path.join(OUT_DIR, "research2.json")
R3_PATH = os.path.join(OUT_DIR, "research3.json")
LP_PATH = os.path.join(OUT_DIR, "live_params.json")
ARCH_PATH = os.path.join(OUT_DIR, "data", "nq5m.csv")
# grupy, które przy aktywnym modelu v4 są tylko kontekstem (model z badania zawiera ich informację lub nie dodają trafności)
LIVE_GROUPS = ("model", "earn", "cal")  # makro → tylko kontekst (agent makro: odczyt vs prognoza nie przewiduje kierunku, z≈1)
# R2_PATH (research2.json) ustawione wyżej
BT_VERSION = 3
# Mag 7 (+AVGO) i przybliżona waga w Nasdaq-100
MAG = {"NVDA": 0.09, "AAPL": 0.08, "MSFT": 0.08, "AMZN": 0.055, "AVGO": 0.05, "GOOGL": 0.05, "META": 0.04, "TSLA": 0.03}

SESS = [
    # id, nazwa, start (offset dni, h, m), koniec (offset dni, h, m) – czas NY
    ("asia", "Azja",   (-1, 18, 0), (0, 0, 0)),
    ("lon",  "Londyn", (0, 2, 0),   (0, 5, 0)),
    ("nyam", "NY AM",  (0, 9, 30),  (0, 12, 0)),
    ("nypm", "NY PM",  (0, 13, 30), (0, 16, 0)),
]
SIDS = [s[0] for s in SESS]
GROUPS = ["markov", "trend", "meanrev", "rates", "dollar", "curve", "fed", "oil", "credit", "breadth", "vol", "macro", "sent", "earn", "model"]
GROUP_PL = {"markov": "statystyka sesji", "trend": "momentum", "meanrev": "mean reversion", "rates": "obligacje 10Y",
            "dollar": "dolar", "curve": "krzywa rentowności", "fed": "oczekiwania Fed", "oil": "ropa",
            "credit": "spready kredytowe", "breadth": "szerokość rynku", "vol": "zmienność", "macro": "dane makro",
            "sent": "sentyment i pozycje", "earn": "wyniki spółek", "model": "model sesji (badanie)"}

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


def dl(sym, period, interval):
    try:
        import yfinance as yf
        d = yf.download(sym, period=period, interval=interval, auto_adjust=False,
                        progress=False, prepost=True, threads=False)
        return _clean(d, interval not in ("1d", "1wk"))
    except Exception as e:  # pragma: no cover
        print(f"[warn] {sym} {interval}: {e}", file=sys.stderr)
        return pd.DataFrame()


def fetch_all() -> dict:
    return {
        "nq5":   dl("NQ=F", "59d", "5m"),
        "nqD":   dl("NQ=F", "2y", "1d"),
        "zn5":   dl("ZN=F", "5d", "5m"),
        "znD":   dl("ZN=F", "2y", "1d"),
        "dx5":   dl("DX=F", "5d", "5m"),
        "dxD":   dl("DX=F", "2y", "1d"),
        "dxy5":  dl("DX-Y.NYB", "5d", "5m"),
        "dxyD":  dl("DX-Y.NYB", "2y", "1d"),
        "tnxD":  dl("^TNX", "2y", "1d"),
        "twoD":  dl("2YY=F", "2y", "1d"),
        "vixD":  dl("^VIX", "2y", "1d"),
        "vix3D": dl("^VIX3M", "2y", "1d"),
        "ndxD":  dl("^NDX", "2y", "1d"),
        "vix9D": dl("^VIX9D", "2y", "1d"),
        "vvixD": dl("^VVIX", "2y", "1d"),
        "zqD":   dl("ZQ=F", "2y", "1d"),
        "clD":   dl("CL=F", "2y", "1d"),
        "hygD":  dl("HYG", "2y", "1d"),
        "lqdD":  dl("LQD", "2y", "1d"),
        "qqqD":  dl("QQQ", "2y", "1d"),
        "rspD":  dl("RSP", "2y", "1d"),
        "events": fetch_calendar(),
        "chain": fetch_chain(),
        "cot": fetch_cot(),
        "fng": fetch_fng(),
        "dix": fetch_dix(),
        "earn": fetch_earnings(),
    }


def fetch_bt() -> dict:
    """Dane 1h (730 dni) do backtestu sesji."""
    dx = dl("DX-Y.NYB", "730d", "1h")
    if dx.empty:
        dx = dl("DX=F", "730d", "1h")
    return {"nq1h": dl("NQ=F", "730d", "1h"), "zn1h": dl("ZN=F", "730d", "1h"), "dx1h": dx}


def fetch_cot():
    """Raport COT (Traders in Financial Futures) dla E-mini Nasdaq-100 z publicznego API CFTC."""
    try:
        import requests
        base = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
        rows = []
        for where in ("cftc_contract_market_code='209742'", "market_and_exchange_names like '%NASDAQ-100%MINI%'"):
            r = requests.get(base, params={"$where": where, "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": "170"},
                             timeout=25, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            rows = r.json()
            if rows:
                break

        def g(row, key):
            for k in (key, key + "_all"):
                if row.get(k) not in (None, ""):
                    try:
                        return float(row[k])
                    except Exception:
                        pass
            return None
        out = []
        for row in rows:
            ll, ls = g(row, "lev_money_positions_long"), g(row, "lev_money_positions_short")
            al, ash = g(row, "asset_mgr_positions_long"), g(row, "asset_mgr_positions_short")
            oi = g(row, "open_interest")
            if None in (ll, ls, al, ash) or not oi:
                continue
            out.append({"date": str(row.get("report_date_as_yyyy_mm_dd", ""))[:10],
                        "lev": (ll - ls) / oi * 100, "am": (al - ash) / oi * 100})
        print(f"[info] COT: {len(out)} raportów", file=sys.stderr)
        return sorted(out, key=lambda x: x["date"]) or None
    except Exception as e:
        print(f"[warn] COT: {e}", file=sys.stderr)
        return None


def fetch_dix():
    """GEX/DIX (SqueezeMetrics, darmowe CSV; wartość z dnia t znana po sesji t)."""
    try:
        d = pd.read_csv("https://squeezemetrics.com/monitor/static/DIX.csv")
        d["date"] = pd.to_datetime(d["date"])
        return d.dropna(subset=["gex"]).set_index("date")
    except Exception as e:
        print(f"[warn] DIX/GEX: {e}", file=sys.stderr)
        return pd.DataFrame()


def gex_signal(dix: pd.DataFrame, d: dt.date):
    """research5 (PASS): GEX z ostatniej sesji < 20. centyla roku → duży zasięg NY (80%, n=124);
    > 80. centyla → mały zasięg NY (64%, n=143). Kierunku NIE przewiduje."""
    if dix is None or dix.empty:
        return None
    x = dix[dix.index < pd.Timestamp(d)]["gex"].iloc[-252:]
    if len(x) < 200:
        return None
    pct = float((x < x.iloc[-1]).mean())
    out = {"gex": round(float(x.iloc[-1]) / 1e9, 2), "pct": round(pct, 2), "asof": str(x.index[-1].date())}
    if pct < 0.2:
        out.update({"big": True, "p": 0.80, "n": 124, "p_am": 0.74})
    elif pct > 0.8:
        out.update({"big": False, "p": 0.64, "n": 143, "p_am": 0.63})
    return out


def fetch_fng():
    """CNN Fear & Greed Index (0–100)."""
    try:
        import requests
        r = requests.get("https://production.dataviz.cnn.io/index/fearandgreed/graphdata", timeout=15,
                         headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
                                  "Referer": "https://edition.cnn.com/", "Origin": "https://edition.cnn.com"})
        r.raise_for_status()
        j = r.json()["fear_and_greed"]
        pw = j.get("previous_1_week")
        return {"score": round(float(j["score"]), 1), "rating": str(j.get("rating", "")),
                "prev_week": None if pw in (None, "") else round(float(pw), 1)}
    except Exception as e:
        print(f"[warn] Fear&Greed: {e}", file=sys.stderr)
        return None


def _num(x):
    try:
        x = float(x)
        return None if x != x else x
    except Exception:
        return None


def _straddle(t, when: dt.datetime):
    """Oczekiwany ruch z opcji (ATM straddle) na pierwsze wygaśnięcie po publikacji, w % ceny."""
    exps = [e for e in t.options if dt.date.fromisoformat(e) >= when.date()]
    if not exps:
        return None
    h = t.history(period="5d")
    if h.empty:
        return None
    spot = float(h["Close"].iloc[-1])
    oc = t.option_chain(exps[0])

    def px(df):
        if df.empty:
            return None
        r = df.iloc[(df["strike"] - spot).abs().argsort().iloc[0]]
        b, a, l = _num(r.get("bid")), _num(r.get("ask")), _num(r.get("lastPrice"))
        return (b + a) / 2 if b and a else l
    c, p = px(oc.calls), px(oc.puts)
    return round((c + p) / spot * 100, 2) if c and p else None


def _reaction(t, when: dt.datetime, amc: bool):
    """Ruch akcji po publikacji: ostatnia cena (z pre/after-market) vs zamknięcie sesji przed publikacją."""
    h = t.history(period="5d", interval="5m", prepost=True)
    if h.empty:
        return None
    idx = h.index.tz_convert(NY) if h.index.tz is not None else h.index.tz_localize("UTC").tz_convert(NY)
    h.index = idx
    if amc:
        ref_end = when.replace(hour=16, minute=0)
    else:
        pdy = prev_trading_day(when.date())
        ref_end = dt.datetime(pdy.year, pdy.month, pdy.day, 16, 0, tzinfo=NY)
    before = h[h.index < ref_end]
    after = h[h.index >= when]
    if before.empty or after.empty:
        return None
    return round((float(h["Close"].iloc[-1]) / float(before["Close"].iloc[-1]) - 1) * 100, 2)


def fetch_earnings() -> list:
    """Kalendarz wyników Mag 7 (od 2,5 dnia wstecz do 14 dni naprzód) + oczekiwany ruch i reakcja."""
    out = []
    try:
        import yfinance as yf
    except Exception:
        return out
    now = dt.datetime.now(dt.timezone.utc).astimezone(NY)
    for sym, w in MAG.items():
        try:
            t = yf.Ticker(sym)
            ed = t.get_earnings_dates(limit=8)
            if ed is None or ed.empty:
                continue
            for ts, row in ed.iterrows():
                ts = pd.Timestamp(ts)
                ts = ts.tz_localize(NY) if ts.tzinfo is None else ts.tz_convert(NY)
                tny = ts.to_pydatetime()
                days = (tny - now).total_seconds() / 86400
                if not (-2.5 <= days <= 14):
                    continue
                amc = tny.hour >= 12 or (tny.hour == 0 and tny.minute == 0 and sym in ("NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AVGO"))
                teff = tny.replace(hour=16, minute=5) if amc else tny.replace(hour=8, minute=0)
                ev = {"sym": sym, "w": w, "t": teff.isoformat(), "when": "po sesji" if amc else "przed sesją",
                      "eps_est": _num(row.get("EPS Estimate")), "eps": _num(row.get("Reported EPS")),
                      "surprise": _num(row.get("Surprise(%)")), "exp_move": None, "move": None}
                try:
                    if teff > now - dt.timedelta(hours=12):
                        ev["exp_move"] = _straddle(t, teff)
                    if teff < now:
                        ev["move"] = _reaction(t, teff, amc)
                except Exception as e:
                    print(f"[warn] {sym} opcje/reakcja: {e}", file=sys.stderr)
                out.append(ev)
        except Exception as e:
            print(f"[warn] wyniki {sym}: {e}", file=sys.stderr)
    out.sort(key=lambda x: x["t"])
    print(f"[info] wyniki Mag7: {len(out)} w oknie", file=sys.stderr)
    return out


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


def fetch_chain():
    """Łańcuch opcji QQQ (2 najbliższe wygaśnięcia): spot + lista (typ, strike, iv, oi, T).
    Spot liczony z parytetu put-call (zawsze spójny ze strike'ami), zapas: ostatnie zamknięcie."""
    try:
        import yfinance as yf
        t = yf.Ticker("QQQ")
        h = t.history(period="5d")
        spot_h = float(h["Close"].iloc[-1]) if len(h) else None
        now = dt.datetime.now(dt.timezone.utc)
        raw, spot_p = [], None
        for i, e in enumerate(list(t.options)[:2]):
            ed = dt.datetime.strptime(e, "%Y-%m-%d").replace(hour=21, tzinfo=dt.timezone.utc)
            T = max((ed - now).total_seconds() / (365 * 86400), 1 / 365)
            oc = t.option_chain(e)
            if i == 0 and "lastPrice" in oc.calls and "lastPrice" in oc.puts:
                m = oc.calls[["strike", "lastPrice"]].merge(oc.puts[["strike", "lastPrice"]], on="strike", suffixes=("_c", "_p"))
                m = m[(m["lastPrice_c"] > 0) & (m["lastPrice_p"] > 0)]
                if len(m):
                    r = m.loc[(m["lastPrice_c"] - m["lastPrice_p"]).abs().idxmin()]
                    spot_p = float(r["strike"] + r["lastPrice_c"] - r["lastPrice_p"])
            for typ, df in (("C", oc.calls), ("P", oc.puts)):
                for _, r in df.iterrows():
                    iv, oi = float(r.get("impliedVolatility") or 0), float(r.get("openInterest") or 0)
                    if iv != iv or oi != oi or oi <= 0:
                        continue
                    raw.append((typ, float(r["strike"]), iv, oi, T))
        spot = spot_p or spot_h
        if not raw or not spot:
            print(f"[warn] opcje: brak danych (spot={spot})", file=sys.stderr)
            return None
        good = [x[2] for x in raw if 0.03 <= x[2] <= 3 and 0.9 * spot <= x[1] <= 1.1 * spot]
        iv_fb = float(np.median(good)) if len(good) >= 5 else 0.2
        rows = [(a, k, iv if 0.03 <= iv <= 3 else iv_fb, oi, T) for a, k, iv, oi, T in raw]
        n_fb = sum(1 for x in raw if not 0.03 <= x[2] <= 3)
        ks = [x[1] for x in rows]
        print(f"[info] opcje QQQ: spot {spot:.2f} (parytet {spot_p}, zamknięcie {spot_h}), strike {min(ks)}–{max(ks)}, "
              f"{len(rows)} pozycji, {n_fb} z zastępczą IV {iv_fb:.2f}", file=sys.stderr)
        oi_c = sum(x[3] for x in rows if x[0] == "C")
        oi_p = sum(x[3] for x in rows if x[0] == "P")
        return {"spot": spot, "rows": rows, "pc": round(oi_p / oi_c, 2) if oi_c else None}
    except Exception as e:
        print(f"[warn] opcje: {e}", file=sys.stderr)
        return None


# ═══════════════════════════ NARZĘDZIA ═══════════════════════════
def logit(p): p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))
def sigm(x): return 1 / (1 + math.exp(-x))
def clip(x, a, b): return max(a, min(b, x))
def pct(x, d=2): return f"{'+' if x > 0 else ''}{x:.{d}f}%"


def target_date(now_ny: dt.datetime) -> dt.date:
    d = now_ny.date()
    if now_ny.hour >= 16:
        d += dt.timedelta(days=1)
    while d.weekday() >= 5 or KAL.zamkniete(d):
        d += dt.timedelta(days=1)
    return d


def prev_trading_day(d: dt.date) -> dt.date:
    p = d - dt.timedelta(days=1)
    while p.weekday() >= 5 or KAL.zamkniete(p) or KAL.swieto_usa(p):
        p -= dt.timedelta(days=1)
    return p


def rozlicz(history: dict, nq5: pd.DataFrame, now: dt.datetime) -> None:
    """Wynik każdej zapisanej sesji, gdy jej świece są pełne. Także z poprzednich dni: NY PM kończy się o 16:00,
    a wtedy strona przechodzi już na następny dzień i wcześniej NY PM nigdy nie dostawała wyniku.
    Sesja bez pełnych świec dostaje brak=True i jest liczona osobno, a nie po cichu pomijana."""
    if nq5.empty:
        return
    for k, v in history.items():
        d_, sid = k.split("|")
        d = dt.date.fromisoformat(d_)
        if (now.date() - d).days > 45:
            continue
        s, e = next((w[2], w[3]) for w in windows(d) if w[0] == sid)
        if now < e:
            continue
        x = seg(nq5, s, e)
        if KAL.pelna(x, s, e):
            r = seg_return(nq5, s, e)
            if v.get("realized") is None or (now - e) < dt.timedelta(hours=30):   # świeże wyniki poprawiamy razem z Yahoo
                v["realized"] = round(r, 3)
            v.pop("brak", None)
        elif v.get("realized") is None and now - e > dt.timedelta(minutes=30):
            v["brak"] = True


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


def seg(df: pd.DataFrame, s, e):
    if df.empty:
        return df
    return df[(df.index >= s) & (df.index < e)]


def seg_return(df: pd.DataFrame, s, e):
    x = seg(df, s, e)
    if len(x) < 3:
        return None
    o, c = float(x["Open"].iloc[0]), float(x["Close"].iloc[-1])
    return (c / o - 1) * 100 if o else None


def seg_range(df: pd.DataFrame, s, e):
    x = seg(df, s, e)
    if len(x) < 3:
        return None
    return float(x["High"].max() - x["Low"].min())


def session_tables(nq5: pd.DataFrame):
    """Tabele: zwrot % i zasięg (pkt) każdej sesji dla każdego dnia."""
    if nq5.empty:
        return pd.DataFrame(columns=SIDS), pd.DataFrame(columns=SIDS)
    days = sorted({t.date() for t in nq5.index if t.weekday() < 5})
    R, G = {}, {}
    for d in days:
        r, g = {}, {}
        for sid, _, s, e in windows(d):
            r[sid], g[sid] = seg_return(nq5, s, e), seg_range(nq5, s, e)
        if any(v is not None for v in r.values()):
            R[d], G[d] = r, g
    T = pd.DataFrame.from_dict(R, orient="index")[SIDS].astype(float)
    RG = pd.DataFrame.from_dict(G, orient="index")[SIDS].astype(float)
    return T, RG


def prev_close(daily: pd.DataFrame, d: dt.date):
    if daily.empty:
        return None
    sub = daily[daily.index.date < d]
    return float(sub["Close"].iloc[-1]) if len(sub) else None


def daily_chg(D: pd.DataFrame, n: int = 1):
    """Zmiana % ostatniego zamknięcia vs n sesji wcześniej."""
    if D.empty or len(D) < n + 1:
        return None
    c = D["Close"].astype(float)
    return (float(c.iloc[-1]) / float(c.iloc[-1 - n]) - 1) * 100


# ═══════════════════════════ MODELE ═══════════════════════════
def markov_tables(T: pd.DataFrame) -> dict:
    """P(sesja k rośnie | poprzednia sesja rosła / spadała) + liczności."""
    res = {}
    prev_of = {"asia": None, "lon": "asia", "nyam": "lon", "nypm": "nyam"}
    for k in SIDS:
        x = T["nypm"].shift(1) if k == "asia" else T[prev_of[k]]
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
    return {"tz": tz, "above_ema": float(sub.iloc[-1]) > ema50, "bz": bz, "r20": r20 * 100}


def rates_model(nqD, znD, dxD):
    """OLS: r_NQ = a + b_zn * r_ZN + b_dx * r_DX (dzienne zwroty %, ostatnie 120 dni)."""
    try:
        df = pd.concat([nqD["Close"].pct_change() * 100, znD["Close"].pct_change() * 100,
                        dxD["Close"].pct_change() * 100], axis=1, keys=["nq", "zn", "dx"], sort=True).dropna().iloc[-120:]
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
    pc = float(before["Close"].iloc[-1]) if len(before) else prev_close(D, d)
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


# ═══════════════════════════ SENTYMENT I POZYCJE ═══════════════════════════
def curve_info(y10_bp, y2_bp):
    if y10_bp is None or y2_bp is None or (abs(y10_bp) < 1 and abs(y2_bp) < 1):
        return None
    sp = y10_bp - y2_bp
    if y10_bp > 0 and y2_bp > 0:
        return (-0.2, "Bear steepening (10Y rośnie szybciej niż 2Y)", "rynek żąda wyższej premii za długi termin (deficyt, podaż obligacji) — najgorszy układ dla NQ") if sp > 0 else \
               (-0.15, "Bear flattening (2Y rośnie szybciej niż 10Y)", "rynek wycenia bardziej jastrzębi Fed — presja na aktywa ryzykowne")
    if y10_bp < 0 and y2_bp < 0:
        return (0.15, "Bull flattening (10Y spada szybciej niż 2Y)", "kapitał płynie do długich obligacji, spadek długich stóp wspiera wyceny tech") if sp < 0 else \
               (0.1, "Bull steepening (2Y spada szybciej niż 10Y)", "rynek wycenia szybsze cięcia — zwykle byczo, chyba że powodem jest strach przed recesją")
    return (0.0, "Krzywa mieszana (2Y i 10Y w różnych kierunkach)", "brak czystego sygnału z rynku obligacji")


def cot_signal(cot, asof: dt.date | None = None):
    """Leveraged funds (fundusze hedgingowe/CTA): skrajne pozycje = paliwo na ruch w drugą stronę.
    Asset managers: zmiana pozycji netto w 4 tyg. = kierunek napływu dużego kapitału."""
    if not cot:
        return None
    rows = [c for c in cot if asof is None or c["date"] and dt.date.fromisoformat(c["date"]) <= asof - dt.timedelta(days=3)]
    if len(rows) < 30:
        return None
    # Od 16.12.2026 raport wychodzi dwa razy w tygodniu, więc 3 lata i 4 tygodnie liczymy po datach, nie po liczbie raportów.
    dni = np.array([dt.date.fromisoformat(c["date"]).toordinal() for c in rows])
    rows, dni = [c for c, x in zip(rows, dni) if x > dni[-1] - 156 * 7], dni[dni > dni[-1] - 156 * 7]
    lev = np.array([c["lev"] for c in rows])
    am = np.array([c["am"] for c in rows])
    zl = float((lev[-1] - lev.mean()) / (lev.std() or 1))
    wst = [int(np.argmin(np.abs(dni - (x - 28)))) for x in dni]
    d4 = np.array([am[i] - am[j] for i, j in enumerate(wst) if abs(int(dni[i] - dni[j]) - 28) <= 6])
    zam = float(d4[-1] / (d4.std() or 1)) if len(d4) > 5 else 0.0
    sc = (-0.07 * (abs(zl) - 1.5) * (1 if zl > 0 else -1) if abs(zl) > 1.5 else 0.0) + clip(0.05 * zam, -0.1, 0.1)
    return {"date": rows[-1]["date"], "lev": round(float(lev[-1]), 2), "z_lev": round(zl, 2),
            "am": round(float(am[-1]), 2), "am_4w": round(float(d4[-1]), 2) if len(d4) else 0.0,
            "z_am": round(zam, 2), "sc": round(clip(sc, -0.2, 0.2), 3)}


def fng_score(fng):
    if not fng:
        return 0.0
    s = fng["score"]
    return 0.12 if s <= 20 else 0.06 if s <= 30 else -0.12 if s >= 80 else -0.06 if s >= 70 else 0.0


FNG_PL = {"extreme fear": "skrajny strach", "fear": "strach", "neutral": "neutralnie", "greed": "chciwość", "extreme greed": "skrajna chciwość"}


# ═══════════════════════════ GAMMA (opcje QQQ) ═══════════════════════════
def _bs_gamma(S, K, T, iv):
    if S <= 0 or K <= 0 or T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + 0.5 * iv * iv * T) / (iv * math.sqrt(T))
    return math.exp(-0.5 * d1 * d1) / (math.sqrt(2 * math.pi) * S * iv * math.sqrt(T))


def nq_dla_opcji(nq5, nq_last, now):
    """Cena NQ z tej samej chwili co kursy opcji: w godzinach giełdy bieżąca, poza nimi z ostatniego zamknięcia."""
    if nq5 is None or nq5.empty or not nq_last:
        return nq_last
    ny = pd.Timestamp(now).tz_convert(NY)
    m = lambda t: t.hour * 60 + t.minute
    zam = lambda t: 780 if KAL.krotki(t.date()) else 960
    wolne = lambda t: t.dayofweek >= 5 or KAL.swieto_usa(t.date()) or KAL.zamkniete(t.date())   # giełda akcji nie działa
    ix = pd.DatetimeIndex(nq5.index).tz_convert(NY)
    if not wolne(ny) and 585 <= m(ny) < zam(ny) and ix[-1].date() == ny.date() and m(ix[-1]) >= 570:
        return nq_last
    for i in range(len(ix) - 1, -1, -1):
        if not wolne(ix[i]) and 570 <= m(ix[i]) < zam(ix[i]):
            return float(nq5["Close"].iloc[i])
    return nq_last


def gamma_levels(chain, nq_last):
    """Call wall, put wall, gamma flip i znak gammy dealerów; przeliczone z QQQ na NQ."""
    if not chain or not nq_last:
        return None
    S, rows = chain["spot"], chain["rows"]
    rows = [r for r in rows if 0.85 * S <= r[1] <= 1.15 * S]
    if not rows:
        print(f"[warn] gamma: brak strike'ów w ±15% od {S:.2f}", file=sys.stderr)
        return None

    def net_gex(spot):
        tot = 0.0
        for typ, K, iv, oi, T in rows:
            g = _bs_gamma(spot, K, T, iv) * oi * 100 * spot * spot * 0.01
            tot += g if typ == "C" else -g
        return tot

    calls, puts = {}, {}
    for typ, K, iv, oi, T in rows:
        g = _bs_gamma(S, K, T, iv) * oi
        (calls if typ == "C" else puts)[K] = (calls if typ == "C" else puts).get(K, 0.0) + g
    above = {k: v for k, v in calls.items() if k >= S}
    below = {k: v for k, v in puts.items() if k <= S}
    cw = max(above, key=above.get) if above else None
    pw = max(below, key=below.get) if below else None
    grid = np.linspace(0.95 * S, 1.05 * S, 61)
    vals = [net_gex(x) for x in grid]
    flip = None
    for i in range(1, len(grid)):
        if vals[i - 1] == 0 or (vals[i - 1] < 0) != (vals[i] < 0):
            x0, x1, y0, y1 = grid[i - 1], grid[i], vals[i - 1], vals[i]
            cand = x0 - y0 * (x1 - x0) / (y1 - y0) if y1 != y0 else x0
            if flip is None or abs(cand - S) < abs(flip - S):
                flip = cand
    ratio = nq_last / S
    conv = lambda x: None if x is None else round(float(x) * ratio * 4) / 4
    return {"positive": bool(net_gex(S) > 0), "call_wall": conv(cw), "put_wall": conv(pw), "flip": conv(flip),
            "qqq": {"spot": round(float(S), 2), "call_wall": cw, "put_wall": pw, "flip": None if flip is None else round(float(flip), 2)}}


# ═══════════════════════════ ZASIĘGI I LEVELE ═══════════════════════════
def expected_ranges(RG: pd.DataFrame, vixD: pd.DataFrame) -> dict:
    out = {}
    scale = 1.0
    if not vixD.empty and len(vixD) > 20:
        v = vixD["Close"].astype(float)
        scale = clip(float(v.iloc[-1]) / float(v.iloc[-60:].mean()), 0.7, 1.6)
    for k in SIDS:
        col = RG[k].dropna() if k in RG else pd.Series(dtype=float)
        if len(col) < 5:
            continue
        med, p75 = float(col.iloc[-30:].median()), float(col.iloc[-30:].quantile(0.75))
        out[k] = {"typical": round(med), "p75": round(p75), "today": round(med * scale), "scale": round(scale, 2)}
    return out


def key_levels(nq5: pd.DataFrame, d: dt.date, now: dt.datetime) -> list:
    if nq5.empty:
        return []
    pd_ = prev_trading_day(d)
    k_rth = KAL.koniec_rth(pd_)
    L = []

    def add(name, price, kind, od=None):
        if price is None or (isinstance(price, float) and math.isnan(price)):
            return
        it = {"name": name, "price": round(float(price) * 4) / 4, "kind": kind}
        if od is not None:                       # kiedy cena pierwszy raz przeszła przez high/low po jego powstaniu
            y = nq5[nq5.index >= od]
            h = y[y["High"] > float(price)] if name.startswith("High") else y[y["Low"] < float(price)]
            it["zebrany"] = h.index[0].isoformat() if len(h) else None
        L.append(it)

    rth = seg(nq5, dt.datetime(pd_.year, pd_.month, pd_.day, 9, 30, tzinfo=NY), dt.datetime(pd_.year, pd_.month, pd_.day, k_rth, 0, tzinfo=NY))
    if len(rth):
        k_ = dt.datetime(pd_.year, pd_.month, pd_.day, k_rth, 0, tzinfo=NY)
        add("High wczoraj (RTH)", rth["High"].max(), "liq", k_)
        add("Low wczoraj (RTH)", rth["Low"].min(), "liq", k_)
        add(f"Zamknięcie wczoraj {k_rth}:00", rth["Close"].iloc[-1], "ref")
    on_s = dt.datetime(pd_.year, pd_.month, pd_.day, 18, 0, tzinfo=NY) if pd_.weekday() < 4 else windows(d)[0][2]
    on_e = min(dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY), now)
    on = seg(nq5, on_s, on_e)
    on0 = max(on_s, windows(d)[0][2])
    if len(on) and len(on) >= 0.8 * (on_e - on0) / dt.timedelta(minutes=5) - 5:   # bez dziury w nocy (inaczej to nie jest zakres nocy)
        add("High nocy (ON)", on["High"].max(), "liq", on_e)
        add("Low nocy (ON)", on["Low"].min(), "liq", on_e)
    for sid, name, s, e in windows(d)[:2]:
        x = seg(nq5, s, min(e, now))
        if now >= e and KAL.pelna(x, s, e):
            add(f"High {name}", x["High"].max(), "liq", e)
            add(f"Low {name}", x["Low"].min(), "liq", e)
    rth_o = seg(nq5, dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY), dt.datetime(d.year, d.month, d.day, 9, 35, tzinfo=NY))
    if len(rth_o):
        add("Open RTH 9:30", rth_o["Open"].iloc[0], "ref")
    mid = seg(nq5, dt.datetime(d.year, d.month, d.day, 0, 0, tzinfo=NY), dt.datetime(d.year, d.month, d.day, 0, 5, tzinfo=NY))
    if len(mid):
        add("Open o północy (NY)", mid["Open"].iloc[0], "ref")
    # POC poprzedniej pełnej sesji (18:00 → 17:00)
    full = seg(nq5, on_s - dt.timedelta(days=1) if pd_.weekday() < 4 else on_s - dt.timedelta(days=3),
               dt.datetime(pd_.year, pd_.month, pd_.day, 17, 0, tzinfo=NY))
    if len(full) > 20:
        bins = {}
        for _, r in full.iterrows():
            lo, hi = int(r["Low"] // 5), int(r["High"] // 5)
            n = max(hi - lo + 1, 1)
            for b in range(lo, hi + 1):
                bins[b] = bins.get(b, 0.0) + float(r["Volume"]) / n
        if bins:
            add("POC wczoraj", (max(bins, key=bins.get) + 0.5) * 5, "vol")
    wbase = (now - dt.timedelta(days=(now.weekday() + 1) % 7)).replace(hour=18, minute=0, second=0, microsecond=0)
    if wbase > now:
        wbase -= dt.timedelta(days=7)
    wk = nq5[nq5.index >= wbase]
    if len(wk):
        add("Open tygodnia", wk["Open"].iloc[0], "ref")
    return L


# ═══════════════════════════ UCZENIE WAG ═══════════════════════════
def fit_logit(X, y, iters=1500, lam=0.05):
    """Regresja logistyczna z karą L2 ściągającą wagi do 1 (= wagi ręczne)."""
    n = len(y)
    w, b = np.ones(X.shape[1]), 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ w + b)))
        w -= 0.5 * (X.T @ (p - y) / n + lam * (w - 1))
        b -= 0.5 * float(np.mean(p - y))
    return np.clip(w, -1.0, 3.0), b


def hit_rate(X, y, w, thr=0.2):
    sc = X @ w
    m = np.abs(sc) >= thr  # tylko sesje z biasem (P < 45% lub > 55%)
    if m.sum() == 0:
        return None, 0
    return float(np.mean((sc[m] > 0) == (y[m] > 0.5))), int(m.sum())


def learn_weights(history: dict, bt: dict | None = None):
    """Wagi czynników: backtest 2 lata + sesje na żywo (×2). Uczone wagi są używane tylko,
    jeśli na ostatnich 30% backtestu (poza próbką uczącą) dają lepszą trafność niż wagi ręczne."""
    X, y = [], []
    for v in (bt or {}).get("samples", []):
        X.append([v["f"].get(g, 0.0) for g in GROUPS]); y.append(1.0 if v["r"] > 0 else 0.0)
    n_bt = len(y)
    for v in history.values():
        f, r = v.get("f"), v.get("realized")
        if f is None or r is None or r == 0:
            continue
        for _ in range(2):
            X.append([f.get(g, 0.0) for g in GROUPS]); y.append(1.0 if r > 0 else 0.0)
    n = len(y)
    n_live = (n - n_bt) // 2
    base = {"n": n_bt + n_live, "n_bt": n_bt, "n_live": n_live, "mult": {g: 1.0 for g in GROUPS}, "active": False}
    if n < 30:
        return base
    X, y = np.array(X), np.array(y)
    ones = np.ones(len(GROUPS))
    st = {}
    trust = min(0.8, n / 150)
    if n_bt >= 200:
        k = int(n_bt * 0.7)
        w_tr, _ = fit_logit(X[:k], y[:k])
        Xt, yt = X[k:n_bt], y[k:n_bt]
        hb, nb = hit_rate(Xt, yt, ones)
        hl, nl = hit_rate(Xt, yt, (1 - trust) * ones + trust * w_tr)
        st = {"test_from": (bt or {}).get("samples", [{}])[k].get("d"), "hit_manual": hb, "n_manual": nb, "hit_learned": hl, "n_learned": nl}
        if hb is not None and (hl is None or hl <= hb):
            trust = 0.0  # uczenie nie pomaga poza próbką → zostają wagi ręczne
    w, b = fit_logit(X, y)
    mult = {g: round(float((1 - trust) + trust * w[i]), 3) for i, g in enumerate(GROUPS)}
    return {**base, "active": trust > 0, "mult": mult, "trust": round(trust, 2), "oos": st}


# ═══════════════════════════ WALIDACJA ═══════════════════════════
def walk_forward(T: pd.DataFrame, nqD: pd.DataFrame) -> dict:
    """Trafność kierunku Markov + momentum, liczona tylko na danych sprzed każdego dnia."""
    hits = {k: [0, 0] for k in SIDS}
    dates = list(T.index)
    for i in range(20, len(dates)):
        mk = markov_tables(T.iloc[:i])
        tr = trend_z(nqD, dates[i])
        row, prev_row = T.iloc[i], T.iloc[i - 1]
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


# ═══════════════════════════ BACKTEST (2 lata, 1h) ═══════════════════════════
def _upto(D: pd.DataFrame, d: dt.date) -> pd.DataFrame:
    return D[D.index < pd.Timestamp(d)] if not D.empty else D


def _chg(D, n=1, bp=False, scale10=False):
    if D.empty or len(D) < n + 1:
        return None
    c = D["Close"].astype(float)
    if scale10 and c.iloc[-1] > 20:
        c = c / 10
    return (float(c.iloc[-1]) - float(c.iloc[-1 - n])) * 100 if bp else (float(c.iloc[-1]) / float(c.iloc[-1 - n]) - 1) * 100


def run_backtest(bt: dict, data: dict) -> dict | None:
    """Odtwarza czynniki (te same wzory co na żywo, bez danych makro/wyników/F&G — brak historii)
    dla każdej sesji z ~2 lat, korzystając wyłącznie z danych sprzed startu sesji."""
    nq1, zn1, dx1 = bt.get("nq1h", pd.DataFrame()), bt.get("zn1h", pd.DataFrame()), bt.get("dx1h", pd.DataFrame())
    if nq1.empty or len(nq1) < 1000:
        return None
    nqD = data["nqD"]
    ix = nq1.index

    def sret(s, e):
        i0, i1 = ix.searchsorted(s), ix.searchsorted(e)
        if i1 <= i0:
            return None
        o, c = float(nq1["Open"].iloc[i0]), float(nq1["Close"].iloc[i1 - 1])
        return (c / o - 1) * 100 if o else None

    def chg_before(df, s):
        if df.empty:
            return None
        k = df.index.searchsorted(s)
        return last_vs_prev(df.iloc[max(0, k - 200):k], pd.DataFrame(), s.date()) if k > 5 else None

    days = sorted({t.date() for t in ix if t.weekday() < 5})
    R = {}
    for d in days:
        r = {sid: sret(s, e) for sid, _, s, e in windows(d)}
        if any(v is not None for v in r.values()):
            R[d] = r
    T = pd.DataFrame.from_dict(R, orient="index")[SIDS].astype(float)
    dates = list(T.index)
    samples = []
    now_ny = dt.datetime.now(dt.timezone.utc).astimezone(NY)
    for i in range(40, len(dates)):
        d = dates[i]
        MK = markov_tables(T.iloc[:i])
        TR = trend_z(nqD, d)
        RM = rates_model(_upto(nqD, d), _upto(data["znD"], d), _upto(data["dxD"] if not data["dxD"].empty else data.get("dxyD", pd.DataFrame()), d))
        CURVE = curve_info(_chg(_upto(data["tnxD"], d), bp=True, scale10=True), _chg(_upto(data["twoD"], d), bp=True))
        zq = _upto(data["zqD"], d)
        fed_bp = -_chg(zq, bp=True) if len(zq) >= 2 else None
        oil = _chg(_upto(data["clD"], d))
        hy, lq = _upto(data["hygD"], d), _upto(data["lqdD"], d)
        credit = None
        if len(hy) >= 2 and len(lq) >= 2:
            rr = (hy["Close"] / lq["Close"]).dropna()
            credit = (float(rr.iloc[-1]) / float(rr.iloc[-2]) - 1) * 100 if len(rr) >= 2 else None
        q5, r5 = _chg(_upto(data["qqqD"], d), 5), _chg(_upto(data["rspD"], d), 5)
        vx, v3 = _upto(data["vixD"], d), _upto(data["vix3D"], d)
        ratio = float(vx["Close"].iloc[-1]) / float(v3["Close"].iloc[-1]) if len(vx) and len(v3) else None
        COT = cot_signal(data.get("cot"), d)
        W = windows(d)
        for j, (sid, name, s, e) in enumerate(W):
            real = T.iloc[i][sid]
            if e > now_ny or pd.isna(real) or real == 0:  # tylko zakończone sesje
                continue
            f = {g: 0.0 for g in GROUPS}
            wk = [0.5, 0.7, 1.0, 0.8][j]
            pv = T.iloc[i - 1]["nypm"] if sid == "asia" else T.iloc[i][SIDS[j - 1]]
            if not pd.isna(pv):
                m = MK[sid]
                p = m["p_up_after_up"] if pv > 0 else m["p_up_after_dn"]
                f["markov"] = logit(p) * m["n"] / (m["n"] + 20)
            if TR:
                f["trend"] = [0.15, 0.12, 0.12, 0.10][j] * clip(TR["tz"], -3, 3)
                if abs(TR["bz"]) > 2:
                    f["meanrev"] = -0.12 * math.copysign(abs(TR["bz"]) - 1.5, TR["bz"])
            if RM:
                conf = 1.0 if max(abs(RM["t_zn"]), abs(RM["t_dx"])) >= 2 else 0.5
                zn_now, dx_now = chg_before(zn1, s), chg_before(dx1, s)
                if zn_now is not None:
                    f["rates"] = clip(1.6 * RM["b_zn"] * zn_now / RM["sd"], -1.2, 1.2) * wk * conf
                if dx_now is not None:
                    f["dollar"] = clip(1.6 * RM["b_dx"] * dx_now / RM["sd"], -0.8, 0.8) * wk * conf
            if CURVE:
                f["curve"] = CURVE[0] * wk
            if fed_bp is not None and 0.5 <= abs(fed_bp) <= 15:
                f["fed"] = clip(-fed_bp * 0.05, -0.4, 0.4) * wk
            if oil is not None and abs(oil) >= 1.0:
                f["oil"] = clip(-oil * 0.05, -0.25, 0.25) * wk
            if credit is not None and abs(credit) >= 0.1:
                f["credit"] = clip(credit * 0.8, -0.3, 0.3) * wk
            if q5 is not None and r5 is not None and abs(r5 - q5) >= 1.0:
                f["breadth"] = 0.05 if r5 > q5 else -0.05
            if ratio is not None and ratio > 1.0:
                f["vol"] = -0.25
            elif ratio is not None and ratio < 0.9 and j == 0:
                f["vol"] = 0.06
            if COT:
                f["sent"] = COT["sc"] * wk
            samples.append({"d": d.isoformat(), "s": sid, "r": round(float(real), 4),
                            "f": {g: round(v, 4) for g, v in f.items() if v}})
    if len(samples) < 100:
        return None
    # statystyki wag ręcznych + krzywa „co gdybym grał z biasem”
    X = np.array([[x["f"].get(g, 0.0) for g in GROUPS] for x in samples])
    y = np.array([1.0 if x["r"] > 0 else 0.0 for x in samples])
    sc = X.sum(axis=1)
    eq, pts, per = 0.0, [], {k: [0, 0] for k in SIDS}
    for x, v in zip(samples, sc):
        if abs(v) >= 0.2:
            r = x["r"] if v > 0 else -x["r"]
            eq += r
            per[x["s"]][1] += 1
            per[x["s"]][0] += int(r > 0)
        pts.append(round(eq, 3))
    step = max(1, len(pts) // 250)
    hit, nn = hit_rate(X, y, np.ones(len(GROUPS)))
    return {"version": BT_VERSION, "generated": dt.datetime.now(dt.timezone.utc).isoformat(), "n": len(samples),
            "from": samples[0]["d"], "to": samples[-1]["d"], "hit_manual": hit, "n_signals": nn,
            "per_session": {k: {"hit": (h / m if m else None), "n": m} for k, (h, m) in per.items()},
            "equity": pts[::step] + ([pts[-1]] if (len(pts) - 1) % step else []), "samples": samples}


# ═══════════════════════════ GŁÓWNY SILNIK ═══════════════════════════
# ───────────── EDGE v2 (research2.py): tylko hipotezy, które przeszły test ─────────────
# (górna granica p, częstość dojścia, n checkpointów) — audit/scripts/calib8b.py na data/nq5m.csv (2026-10-15 → 2026-12-23)
L8B = [(0.1, 0.035, 481), (0.25, 0.119, 101), (0.4, 0.359, 78), (0.6, 0.618, 68), (0.75, 0.727, 22), (1.01, None, 2)]
R2_DEFAULT = {"opex": (0.455, 0.547, 435), "vix_bw": (0.778, 45), "vix_ct": (0.669, 121),
              "gap": [(0.15, 0.874, 143), (0.4, 0.622, 135), (99, 0.341, 182)],
              "har": {"coef": None, "acc": 0.777, "r2": 0.592}}


def r2_params(R2: dict | None) -> dict:
    P = json.loads(json.dumps(R2_DEFAULT))
    for r in (R2 or {}).get("results", []):
        nm = r.get("name", "")
        try:
            if nm.startswith("dzień wygaśnięcia opcji") and r.get("pass"):
                P["opex"] = (r["hit"], r["base"], r["n"])
            elif nm.startswith("VIX > VIX3M (strach)") and r.get("pass"):
                P["vix_bw"] = (r["hit"], r["n"])
            elif nm.startswith("VIX/VIX3M < 0.85") and r.get("pass"):
                P["vix_ct"] = (r["hit"], r["n"])
            elif nm == "prognoza zasięgu dnia: HAR + VIX" and r.get("coef"):
                P["har"] = {"coef": r["coef"], "cols": r.get("cols"), "acc": r.get("acc_big"), "r2": r.get("r2")}
            elif nm.startswith("luka") and "hit" in r:
                k = 0 if "mała" in nm else 1 if "średnia" in nm else 2
                P["gap"][k] = (P["gap"][k][0], r["hit"], r["n"])
        except Exception:
            pass
    return P


def is_opex(d: dt.date) -> bool:
    return d.weekday() == 4 and 15 <= d.day <= 21


def vix_term(data: dict, d: dt.date):
    v, v3 = _upto(data["vixD"], d), _upto(data["vix3D"], d)
    if v.empty or v3.empty:
        return None
    return float(v["Close"].iloc[-1]) / float(v3["Close"].iloc[-1])


def har_forecast(data: dict, d: dt.date, P: dict, px):
    """Prognoza zasięgu dnia RTH (Nasdaq-100) modelem HAR + VIX z research2.json."""
    H = P.get("har") or {}
    if not H.get("coef") or px is None:
        return None
    N = _upto(data.get("ndxD", pd.DataFrame()), d)
    V = _upto(data["vixD"], d)
    if len(N) < 30 or V.empty:
        return None
    lr = np.log(N["High"].astype(float) / N["Low"].astype(float))
    x = {"d1": float(lr.iloc[-1]), "w": float(lr.iloc[-5:].mean()), "m": float(lr.iloc[-22:].mean()),
         "vix": float(V["Close"].iloc[-1]) / 100 / math.sqrt(252)}
    cols = H.get("cols") or ["d1", "w", "m", "vix"]
    b = H["coef"]
    y = b[0] + sum(bi * x[c] for bi, c in zip(b[1:], cols))
    med = float(lr.iloc[-250:].median())
    return {"pts": round(y * px), "pct": round(y * 100, 2), "typ_pts": round(med * px), "big": bool(y > med),
            "acc": H.get("acc"), "r2": H.get("r2")}


# ───────────── EDGE v3 (research3.py): czynniki, które poprawiają prognozę zasięgu ponad HAR+VIX ─────────────
R3_KEYS = {  # klucz → początek nazwy testu w research3.json
    "fomc": "dzień FOMC → zasięg dnia powyżej", "inside": "inside day wczoraj → zasięg",
    "vrp_hi": "VRP w górnych 20% wczoraj → zasięg", "vvix_hi": "VVIX/VIX w górnych 20% wczoraj → zasięg",
    "v9_lo": "VIX9D/VIX < 0.85 wczoraj → zasięg", "nr7": "po NR7 → zasięg > mediany",
    "asia_narrow": "wąska Azja (dolne 30%) → zasięg Londynu"}
R3_LABEL = {"fomc": "dzień FOMC", "inside": "wczoraj inside day", "vrp_hi": "premia za zmienność (VRP) wysoko",
            "vvix_hi": "VVIX/VIX wysoko", "v9_lo": "VIX9D/VIX nisko (spokój na krótko)", "nr7": "wczoraj najwęższy dzień z 7 (NR7)"}


def r3_params(R3: dict | None) -> dict:
    """Tylko testy ZALICZONE w research3 (|z|≥3 w całości, ten sam znak w obu połowach)."""
    P = {}
    for r in (R3 or {}).get("results", []):
        if not r.get("pass") or "hit" not in r:
            continue
        for k, pre in R3_KEYS.items():
            if r.get("name", "").startswith(pre):
                P[k] = {"hit": r["hit"], "base": r.get("base"), "n": r["n"]}
    return P


def r3_day_factors(data: dict, d: dt.date, EV: list, P3: dict) -> list:
    """Które zaliczone czynniki są dziś aktywne → korekta „zasięg większy/mniejszy niż prognoza HAR”."""
    if not P3:
        return []
    act = {}
    N = _upto(data.get("ndxD", pd.DataFrame()), d)
    N = N[N.index.date < d] if len(N) else N
    if DOD.fomc(EV):
        act["fomc"] = True
    if len(N) >= 8:
        H, L = N["High"].astype(float), N["Low"].astype(float)
        act["inside"] = bool(H.iloc[-1] < H.iloc[-2] and L.iloc[-1] > L.iloc[-2])
        lr = np.log(H / L)
        act["nr7"] = bool(lr.iloc[-1] <= lr.iloc[-7:].min())
    V = _upto(data["vixD"], d)
    V = V[V.index.date < d] if len(V) else V
    if len(N) >= 150 and len(V) >= 150:
        c = N["Close"].astype(float)
        rv = np.log(c).diff().rolling(21).std() * math.sqrt(252) * 100
        vx = V["Close"].astype(float).reindex(c.index).ffill()
        vrp = (vx ** 2 - rv ** 2).dropna().iloc[-252:]
        if len(vrp) > 120:
            act["vrp_hi"] = bool((vrp.iloc[:-1] < vrp.iloc[-1]).mean() > 0.8)
    for key, sym in (("vvix_hi", "vvixD"), ("v9_lo", "vix9D")):
        X = _upto(data.get(sym, pd.DataFrame()), d)
        X = X[X.index.date < d] if len(X) else X
        if len(X) and len(V):
            r = (X["Close"].astype(float) / V["Close"].astype(float).reindex(X.index).ffill()).dropna()
            if key == "v9_lo" and len(r):
                act[key] = bool(r.iloc[-1] < 0.85)
            elif len(r) > 120:
                r = r.iloc[-252:]
                act[key] = bool((r.iloc[:-1] < r.iloc[-1]).mean() > 0.8)
    out = []
    for k, on in act.items():
        if on and k in P3 and k != "asia_narrow":
            h = P3[k]
            out.append({"k": k, "label": R3_LABEL[k], "hit": h["hit"], "base": h["base"], "n": h["n"],
                        "up": bool(h["base"] is not None and h["hit"] > h["base"])})
    return out


def asia_narrow(nq5: pd.DataFrame, d: dt.date, P3: dict):
    """Wąska Azja (dolne 30% z 40 dni) → Londyn zwykle spokojny (research3 B3). Liczone, gdy Azja się skończyła."""
    h = P3.get("asia_narrow")
    if not h or nq5.empty:
        return None
    ra, rl = [], []
    dd = d
    for _ in range(70):
        W_ = {w[0]: w for w in windows(dd)}
        a, l_ = W_["asia"], W_["lon"]
        xa, xl = seg(nq5, a[2], a[3]), seg(nq5, l_[2], l_[3])
        ra.append(float((xa["High"].max() - xa["Low"].min()) / xa["Open"].iloc[0]) if len(xa) > 30 else None)
        rl.append(float((xl["High"].max() - xl["Low"].min()) / xl["Open"].iloc[0]) if len(xl) > 20 else None)
        dd = prev_trading_day(dd)
    if ra[0] is None:
        return None
    pa = [x for x in ra[1:41] if x is not None]; pl = [x for x in rl[1:41] if x is not None]
    if len(pa) < 20 or len(pl) < 20:
        return None
    if ra[0] >= float(np.quantile(pa, 0.3)):
        return None
    xa = seg(nq5, *windows(d)[0][2:4])
    px = float(xa["Close"].iloc[-1])
    return {"p": round(h["hit"], 3), "hist": {"hit": round(1 - h["hit"], 3), "n": h["n"]}, "base": h["base"],
            "typical": round(float(np.median(pl)) * px), "asia_pts": round(ra[0] * px)}


# ───────────── v8: bias na żywo, rozkład sesji (quant), setup luki [TEST] ─────────────
LB_SID = {"asia": "asia", "lon": "london", "nyam": "ny_am", "nypm": "ny_pm"}
LB_HRS = {"asia": [18, 19, 20, 21, 22, 23], "london": [2, 3, 4], "ny_am": [9, 10, 11], "ny_pm": [13, 14, 15],
          "ny_day": [9, 10, 11, 12, 13, 14, 15]}


def live_levels(nq5: pd.DataFrame, d: dt.date):
    """Bary dnia handlowego d (od 18:00 dnia poprzedniego, czas NY bez strefy) + PDH/PDL/PDC + typowe zasięgi sesji."""
    if nq5.empty:
        return None, {}
    h = QL.hourly(nq5)
    pdd = prev_trading_day(d)
    t0 = dt.datetime(pdd.year, pdd.month, pdd.day, 18, 0, tzinfo=NY)
    bars = nq5[nq5.index >= t0][["Open", "High", "Low", "Close"]].copy()
    bars.index = bars.index.tz_localize(None)
    lv = {}
    prv = h[h["tdate"] == pd.Timestamp(pdd)]
    if len(prv):
        lv["pdh"], lv["pdl"] = float(prv.High.max()), float(prv.Low.min())
        c15 = prv[prv.hour == 15]
        if len(c15):
            lv["pdc"] = float(c15.Close.iloc[-1])
    typ = {}
    for k, hrs in LB_HRS.items():
        x = h[(h.hour.isin(hrs)) & (h["tdate"] < pd.Timestamp(d))]
        g = x.groupby("tdate").agg(hi=("High", "max"), lo=("Low", "min"), n=("hour", "nunique"))
        g = g[g.n == len(hrs)]
        if len(g) >= 10:
            typ[k] = float((g.hi - g.lo).iloc[-20:].median())
    lv["_typ"] = typ
    return bars, lv


def gap_test(nq5: pd.DataFrame, d: dt.date, now: dt.datetime):
    """Setup [TEST] agenta strategii: o 9:00 ET luka do zamknięcia 16:00 wczoraj = 0.15–0.40 ATR14 (zasięg 9–16)
    → gra w stronę zamknięcia, cel = zamknięcie, stop = wielkość luki, wyjście 10:00 ET. Statystycznie nieistotny (t=1.5)."""
    if nq5.empty:
        return None
    t9 = dt.datetime(d.year, d.month, d.day, 9, 0, tzinfo=NY)
    t10 = t9 + dt.timedelta(hours=1)
    if now < t9 - dt.timedelta(hours=3) or now > dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=NY):
        return None
    pdd = prev_trading_day(d)
    pc_x = seg(nq5, dt.datetime(pdd.year, pdd.month, pdd.day, 15, 55, tzinfo=NY), dt.datetime(pdd.year, pdd.month, pdd.day, 16, 0, tzinfo=NY))
    if pc_x.empty:
        return None
    pc = float(pc_x["Close"].iloc[-1])
    rngs, dd = [], pdd
    for _ in range(25):
        x = seg(nq5, dt.datetime(dd.year, dd.month, dd.day, 9, 0, tzinfo=NY), dt.datetime(dd.year, dd.month, dd.day, 16, 0, tzinfo=NY))
        if len(x) > 50:
            rngs.append(float(x["High"].max() - x["Low"].min()))
        if len(rngs) >= 14:
            break
        dd = prev_trading_day(dd)
    if len(rngs) < 8:
        return None
    atr = float(np.mean(rngs))
    stats = {"win": 0.55, "avg_win": 77, "avg_loss": 71, "exp": 10, "pf": 1.3, "n": 160, "t": 1.5}
    if now < t9:
        px = float(nq5["Close"].iloc[-1])
        r = abs(px - pc) / atr
        return {"state": "pre", "gap": round(px - pc), "ratio": round(r, 2), "pc": round(pc * 4) / 4,
                "ok_now": bool(0.15 <= r < 0.40), "stats": stats}
    o_x = seg(nq5, t9, t9 + dt.timedelta(minutes=5))
    if o_x.empty:
        return None
    op = float(o_x["Open"].iloc[0])
    gap = op - pc
    r = abs(gap) / atr
    if not (0.15 <= r < 0.40):
        return {"state": "none", "gap": round(gap), "ratio": round(r, 2), "stats": stats}
    side = "long" if gap < 0 else "short"
    stop = op - abs(gap) if side == "long" else op + abs(gap)
    out = {"state": "active" if now < t10 else "done", "side": side, "entry": round(op * 4) / 4, "target": round(pc * 4) / 4,
           "stop": round(stop * 4) / 4, "gap": round(gap), "ratio": round(r, 2), "stats": stats}
    z = seg(nq5, t9, min(now, t10) + dt.timedelta(minutes=1))
    res = None
    for _, b in z.iterrows():
        hit_t = b["High"] >= pc if side == "long" else b["Low"] <= pc
        hit_s = b["Low"] <= stop if side == "long" else b["High"] >= stop
        if hit_s:
            res = "stop"; break
        if hit_t:
            res = "cel"; break
    if res is None and now >= t10 and len(z):
        last = float(z["Close"].iloc[-1])
        res = f"wyjście 10:00 ({round((last - op) if side == 'long' else (op - last)):+d} pkt)"
    out["result"] = res
    return out


def gap_pred(nq5: pd.DataFrame, d: dt.date, now: dt.datetime, status: str, P: dict):
    """Szansa domknięcia luki do wczorajszego zamknięcia 16:00 w trakcie NY (do 16:00)."""
    if nq5.empty or status == "done" or now >= dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=NY):
        return None
    pd_ = prev_trading_day(d)
    if KAL.krotki(d):                            # częstości liczone do 16:00, a dziś handel kończy się ok. 13:15
        return None
    kr = KAL.koniec_rth(pd_)
    pc_x = seg(nq5, dt.datetime(pd_.year, pd_.month, pd_.day, kr - 1, 0, tzinfo=NY), dt.datetime(pd_.year, pd_.month, pd_.day, kr, 0, tzinfo=NY))
    if not len(pc_x):
        return None
    pc = float(pc_x["Close"].iloc[-1])
    o_t = dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY)
    if status == "live":
        x = seg(nq5, o_t, o_t + dt.timedelta(minutes=5))
        op = float(x["Open"].iloc[0]) if len(x) else float(nq5["Close"].iloc[-1])
    else:
        op = float(nq5["Close"].iloc[-1])
    rngs = []
    for k in range(1, 25):
        dd = d - dt.timedelta(days=k)
        if dd.weekday() >= 5:
            continue
        y = seg(nq5, dt.datetime(dd.year, dd.month, dd.day, 9, 0, tzinfo=NY), dt.datetime(dd.year, dd.month, dd.day, 16, 0, tzinfo=NY))
        if len(y) > 20:
            rngs.append(float(y["High"].max() - y["Low"].min()))
        if len(rngs) == 14:
            break
    if len(rngs) < 8 or op == pc:
        return None
    atr = float(np.mean(rngs))
    r = abs(op - pc) / atr
    th, p, n = next(g for g in P["gap"] if r < g[0])
    hist = {"hit": round(max(p, 1 - p), 3), "n": n}
    done = False
    end_t = dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=NY)
    if status == "live":
        z = seg(nq5, o_t, now + dt.timedelta(minutes=1))
        done = bool(len(z) and ((op > pc and float(z["Low"].min()) <= pc) or (op < pc and float(z["High"].max()) >= pc)))
        if not done and now > o_t + dt.timedelta(minutes=15):
            # AUDIT FIX: statyczna częstość z research2 dotyczy chwili otwarcia. Gdy luka nie domknęła się do 10:00,
            # w archiwum 5m domyka się już tylko ~22% (n=27), do 10:30 ~19%. Liczymy szansę z ceny teraz i czasu do 16:00.
            px = float(nq5["Close"].iloc[-1])
            r_left = max(0.0, (end_t - now).total_seconds() / (end_t - o_t).total_seconds())
            if r_left > 0:
                sd = 0.65 * atr * math.sqrt(r_left)
                p = clip(0.82 * 2 * (1 - 0.5 * (1 + math.erf(abs(px - pc) / sd / math.sqrt(2)))), 0.01, 0.97)
                hist = None  # brak walidacji tej wartości na dużej próbce — nie pokazujemy „trafności”
    return {"p": round(p, 3), "hist": hist, "lvl": round(pc * 4) / 4, "done": done,
            "dist": round(abs(float(nq5["Close"].iloc[-1]) - pc)), "atr": round(r, 2), "pre": status == "next"}


def build(data: dict, now_utc: dt.datetime, history: dict) -> dict:
    now = now_utc.astimezone(NY)
    d = target_date(now)
    W = windows(d)
    nq5, nqD = data["nq5"], data["nqD"]
    SW = KAL.stan_swiec(nq5.index if not nq5.empty else None, now)
    STARE = SW["stan"] in ("stare", "brak")
    KROTKI = KAL.krotki(d)
    META = data.get("meta_nq") if STARE else None   # {"px", "t"}: sama cena, bez świec
    rozlicz(history, nq5, now)
    T, RG = session_tables(nq5)
    MK = markov_tables(T) if len(T) >= 10 else None
    TR = trend_z(nqD, d)
    if data["dxD"].empty or data["dx5"].empty:  # zapas: indeks DXY zamiast kontraktu DX
        data["dxD"], data["dx5"] = data.get("dxyD", pd.DataFrame()), data.get("dxy5", pd.DataFrame())
    RM = rates_model(nqD, data["znD"], data["dxD"])
    ok_ = lambda x: not x.empty and KAL.stan_swiec(x.index, now, 60)["stan"] != "stare"
    zn_now = last_vs_prev(data["zn5"], data["znD"], d) if ok_(data["zn5"]) else None
    dx_now = last_vs_prev(data["dx5"], data["dxD"], d) if ok_(data["dx5"]) else None
    EV = events_for(data.get("events"), d)
    LW = learn_weights(history, data.get("bt"))
    nq_last = float(META["px"]) if META else float(nq5["Close"].iloc[-1]) if not nq5.empty else None
    GX = gamma_levels(data.get("chain"), nq_dla_opcji(nq5, nq_last, now))
    XR = expected_ranges(RG, data["vixD"])
    P2 = r2_params(data.get("r2"))
    P3 = r3_params(data.get("r3"))
    LP = data.get("lp") or {}
    try:
        LBARS, LLV = live_levels(nq5, d)
    except Exception as ex:
        print(f"[warn] live levels: {ex}", file=sys.stderr); LBARS, LLV = None, {}
    QF = {}
    try:
        _op = {}
        for sid_, _n, s_, e_ in W:
            qs = {"asia": s_, "lon": s_, "nyam": s_.replace(hour=9, minute=0), "nypm": s_.replace(hour=13, minute=0)}[sid_]
            x_ = seg(nq5, qs, qs + dt.timedelta(minutes=5))
            _op[sid_] = float(x_["Open"].iloc[0]) if len(x_) else nq_last
        QF = QL.all_forecasts(nq5, d, data["vixD"], data.get("vix9D"), LP.get("quant") or {}, _op, now)
    except Exception as ex:
        print(f"[warn] quant: {ex}", file=sys.stderr)
    VTS = vix_term(data, d)
    OPEX = is_opex(d)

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
    CURVE = curve_info(y10_bp, y2_bp)

    # nowe dane: Fed (ZQ), ropa, kredyt, szerokość rynku
    fed_bp = None
    if not data["zqD"].empty and len(data["zqD"]) >= 2:
        z = data["zqD"]["Close"].astype(float)
        fed_bp = ((100 - float(z.iloc[-1])) - (100 - float(z.iloc[-2]))) * 100
        fed_lvl = 100 - float(z.iloc[-1])
        if abs(fed_bp) > 15:  # skok > 15 pb w 1 dzień = zmiana kontraktu / błąd danych, nie sygnał
            print(f"[warn] ZQ: pominięto skok {fed_bp:+.1f} pb", file=sys.stderr)
            fed_bp = None
    oil = daily_chg(data["clD"])
    credit = None
    if not data["hygD"].empty and not data["lqdD"].empty:
        rr = (data["hygD"]["Close"] / data["lqdD"]["Close"]).dropna()
        if len(rr) >= 2:
            credit = (float(rr.iloc[-1]) / float(rr.iloc[-2]) - 1) * 100
    breadth = None
    q5, r5 = daily_chg(data["qqqD"], 5), daily_chg(data["rspD"], 5)
    if q5 is not None and r5 is not None:
        breadth = (r5 - q5, q5)
    WF = walk_forward(T, nqD) if len(T) >= 30 else {}
    COT = cot_signal(data.get("cot"))
    FNG = data.get("fng")
    PC = (data.get("chain") or {}).get("pc")
    EARN = data.get("earn") or []
    MDL = data.get("model") or {}
    FROWS, FROWS_M = {}, {}
    if MDL.get("dir"):
        try:
            aux5 = {"zn": data["zn5"], "dx": data["dx5"]}
            # poziomy (P high/low, „inside”, odległości) — z prawdziwych świec 5m, tak jak widzi je trader
            FROWS = {r["s"]: r for r in feat_rows(nq5, nqD, data["vixD"], None, windows, only=d, now=now, aux=aux5)}
            # AUDIT FIX (train/serve parity): wejście do MODELU liczone na świecach 1h, tak jak w research.py
            aux1 = {k: to_research_bars(v) for k, v in aux5.items() if v is not None and len(v)}
            FROWS_M = {r["s"]: r for r in feat_rows(to_research_bars(nq5), nqD, data["vixD"], None, windows, only=d, now=now, aux=aux1)}
        except Exception as e:
            print(f"[warn] cechy modelu: {e}", file=sys.stderr)

    sessions = []
    p_prev = None
    prev_day_nypm = None
    if not T.empty:
        before = T[T.index < d]
        if len(before):
            prev_day_nypm = before["nypm"].iloc[-1]

    for j, (sid, name, s, e) in enumerate(W):
        status = "done" if now >= e else "live" if now >= s else "next"
        zamk = KROTKI and sid == "nypm"           # skrócony dzień: handel kończy się przed startem NY PM
        realized = seg_return(nq5, s, min(e, now + dt.timedelta(minutes=1))) if status != "next" else None
        if status == "done" and not KAL.pelna(seg(nq5, s, e), s, e) or status == "live" and STARE:
            realized = None
        rng_now = seg_range(nq5, s, min(e, now + dt.timedelta(minutes=1))) if status != "next" else None
        why, f = [], {g: 0.0 for g in GROUPS + ["cal"]}
        wk = [0.5, 0.7, 1.0, 0.8][j]

        def add(sc, txt, sub, g, cls=None, pin=False):
            f[g] += sc
            why.append({"sc": round(sc, 3), "txt": txt, "sub": sub, "pin": pin, "g": g,
                        "cls": cls or ("p" if sc > 0.02 else "n" if sc < -0.02 else "w")})

        # 1) ŁAŃCUCH MARKOWA
        if MK:
            m = MK[sid]
            prev_name = "NY PM (wczoraj)" if sid == "asia" else W[j - 1][1]
            pp = (None if prev_day_nypm is None or pd.isna(prev_day_nypm) else (1.0 if prev_day_nypm > 0 else 0.0)) if sid == "asia" else p_prev
            if pp is not None:
                p = pp * m["p_up_after_up"] + (1 - pp) * m["p_up_after_dn"]
                sc = logit(p) * m["n"] / (m["n"] + 20)
                if pp in (0.0, 1.0):
                    cond = "rosła" if pp == 1.0 else "spadała"
                    k_, n_ = (m["k_up"], m["n_up"]) if pp == 1.0 else (m["k_dn"], m["n_dn"])
                    txt = f"Statystyka sesji: gdy {prev_name} {cond}, {name} rosła w {k_}/{n_} dni ({k_ / n_ * 100 if n_ else 50:.0f}%)"
                else:
                    txt = f"Statystyka sesji: łańcuch z {prev_name} (P wzrostu poprzedniej {pp * 100:.0f}%) → {p * 100:.0f}% dla {name}"
                add(sc, txt, f"łańcuch Markowa na {m['n']} dniach danych 5m · bazowo {name} rośnie w {m['base'] * 100:.0f}% dni", "markov")

        # 2) MOMENTUM + 3) MEAN REVERSION
        if TR:
            tz = clip(TR["tz"], -3, 3)
            add([0.15, 0.12, 0.12, 0.10][j] * tz, f"Momentum 20 dni: {pct(TR['r20'], 1)} ({TR['tz']:+.2f}σ), cena {'nad' if TR['above_ema'] else 'pod'} EMA50",
                "trend dzienny (time-series momentum) — przewaga po stronie trendu" if abs(tz) > 0.5 else "brak wyraźnego trendu dziennego", "trend")
            if abs(TR["bz"]) > 2:
                add(-0.12 * math.copysign(abs(TR["bz"]) - 1.5, TR["bz"]), f"Cena {TR['bz']:+.1f}σ od średniej 20-dniowej",
                    "rynek mocno rozciągnięty — rośnie szansa na cofnięcie (mean reversion)", "meanrev")

        if status != "done":
            # 4) OBLIGACJE + DOLAR
            if RM:
                conf = 1.0 if max(abs(RM["t_zn"]), abs(RM["t_dx"])) >= 2 else 0.5
                if zn_now is not None:
                    exp_zn = RM["b_zn"] * zn_now
                    y_bp = -zn_now / 6.5 * 100
                    add(clip(1.6 * exp_zn / RM["sd"], -1.2, 1.2) * wk * conf,
                        f"Obligacje 10Y (ZN) {pct(zn_now)} od wczoraj ≈ rentowności {'+' if y_bp > 0 else ''}{y_bp:.1f} pb",
                        (f"{'wyższe rentowności = droższy kapitał = presja na wyceny tech' if y_bp > 0 else 'niższe rentowności = tańszy kapitał = wsparcie dla tech'} · "
                         if RM["b_zn"] > 0 else
                         f"uwaga: ostatnio NQ rośnie razem z rentownościami (rynek gra wzrost gospodarczy, nie stopy), więc ten ruch {'wspiera' if exp_zn > 0 else 'obciąża'} NQ · ") +
                        f"model: NQ {RM['b_zn']:+.2f}% na każdy 1% ZN (t={RM['t_zn']:.1f}, {RM['n']} dni)", "rates")
                if dx_now is not None:
                    exp_dx = RM["b_dx"] * dx_now
                    add(clip(1.6 * exp_dx / RM["sd"], -0.8, 0.8) * wk * conf, f"Dolar (DX) {pct(dx_now)} od wczoraj",
                        (f"{'silny dolar zacieśnia warunki finansowe' if dx_now > 0 else 'słabszy dolar luzuje warunki finansowe'} · "
                         if RM["b_dx"] < 0 else
                         f"uwaga: ostatnio NQ i dolar rosną razem, więc ten ruch {'wspiera' if exp_dx > 0 else 'obciąża'} NQ · ") +
                        f"model: NQ {RM['b_dx']:+.2f}% na każdy 1% DX (t={RM['t_dx']:.1f})", "dollar")
            # 4b) KRZYWA
            if CURVE:
                add(CURVE[0] * wk, CURVE[1], CURVE[2] + f" · 10Y {y10_lvl:.2f}% ({y10_bp:+.1f} pb), 2Y {y2_lvl:.2f}% ({y2_bp:+.1f} pb)", "curve")
            # 4c) FED (ZQ)
            if fed_bp is not None and abs(fed_bp) >= 0.5:
                add(clip(-fed_bp * 0.05, -0.4, 0.4) * wk, f"Oczekiwana stopa Fed (ZQ) {fed_bp:+.1f} pb → {fed_lvl:.2f}%",
                    "rynek wycenia więcej cięć stóp — wsparcie dla tech" if fed_bp < 0 else "rynek wycenia mniej cięć stóp — presja na tech", "fed")
            # 4d) ROPA
            if oil is not None and abs(oil) >= 1.0:
                add(clip(-oil * 0.05, -0.25, 0.25) * wk, f"Ropa (CL) {pct(oil, 1)}",
                    "drożejąca ropa podbija oczekiwania inflacyjne" if oil > 0 else "tańsza ropa studzi inflację", "oil")
            # 4e) KREDYT
            if credit is not None and abs(credit) >= 0.1:
                add(clip(credit * 0.8, -0.3, 0.3) * wk, f"Spready kredytowe (HYG/LQD) {pct(credit)}",
                    "obligacje śmieciowe drożeją względem bezpiecznych — apetyt na ryzyko" if credit > 0 else "ucieczka z ryzykownego długu — ostrzeżenie risk-off", "credit")
            # 4f) SZEROKOŚĆ
            if breadth is not None and abs(breadth[0]) >= 1.0:
                add(0.05 if breadth[0] > 0 else -0.05, f"Szerokość rynku: RSP vs QQQ {breadth[0]:+.1f}% (5 dni)",
                    "rośnie szeroki rynek — zdrowy trend" if breadth[0] > 0 else "rosną głównie giganci, reszta zostaje w tyle — trend kruchy", "breadth")
            # 4g) SENTYMENT: COT + Fear & Greed
            if COT and abs(COT["sc"]) >= 0.01:
                part = []
                if abs(COT["z_lev"]) > 1.5:
                    part.append(f"fundusze lewarowane {'mocno na longu' if COT['z_lev'] > 0 else 'mocno na shorcie'} ({COT['z_lev']:+.1f}σ) — paliwo na ruch w drugą stronę")
                if abs(COT["z_am"]) > 0.3:
                    part.append(f"asset managerowie {'dokładają longi' if COT['z_am'] > 0 else 'redukują longi'} ({COT['am_4w']:+.1f} pp OI w 4 tyg.)")
                add(COT["sc"] * wk, f"COT (CFTC, {COT['date']}): pozycje dużych graczy na NQ", " · ".join(part) or "pozycje bez skrajności", "sent")
            if FNG and fng_score(FNG):
                add(fng_score(FNG) * wk, f"Fear & Greed {FNG['score']:.0f} ({FNG_PL.get(FNG['rating'].lower(), FNG['rating'])})",
                    "skrajny strach często poprzedza odbicie (kontrarianie)" if fng_score(FNG) > 0 else "skrajna chciwość — rynek przegrzany, rośnie ryzyko korekty", "sent")

        # 5) REŻIM ZMIENNOŚCI + GAMMA
        vixD, v3D = data["vixD"], data["vix3D"]
        vol_flag = 0
        if not vixD.empty:
            vix = float(vixD["Close"].iloc[-1])
            vz = (vix - float(vixD["Close"].iloc[-60:].mean())) / float(vixD["Close"].iloc[-60:].std() or 1)
            ratio = vix / float(v3D["Close"].iloc[-1]) if not v3D.empty else None
            if ratio is not None and ratio > 1.0:
                add(-0.25, f"VIX {vix:.1f} > VIX3M (struktura odwrócona, {ratio:.2f})", "rynek płaci więcej za ochronę krótkoterminową — reżim risk-off, większe ruchy", "vol")
                vol_flag += 2
            elif ratio is not None and ratio < 0.9 and j == 0:
                add(0.06, f"VIX {vix:.1f}, contango ({ratio:.2f})", "spokojny reżim zmienności — lekki dryf w górę typowy dla risk-on", "vol")
            if vz > 1.5:
                vol_flag += 1
        if GX and j >= 2 and status != "done":
            if GX["positive"]:
                add(0, "Gamma dealerów dodatnia (opcje QQQ)", "dealerzy tłumią ruchy — częstsze odbicia od leveli, mniejsze rozszerzenia", "vol", "w")
            else:
                add(0, "Gamma dealerów ujemna (opcje QQQ)", "dealerzy wzmacniają ruchy — częstsze kontynuacje i wybicia", "vol", "w")
                vol_flag += 1

        # 5b) WYNIKI MAG 7
        for ev in EARN:
            t = dt.datetime.fromisoformat(ev["t"])
            if t < W[0][2] - dt.timedelta(hours=26) or t >= W[-1][3]:
                continue
            si = next((i for i, w in enumerate(W) if t < w[3]), None)
            if si is None or j < si or status == "done":
                continue
            when_pl = t.astimezone(PL).strftime("%d.%m %H:%M")
            if ev.get("move") is not None and now >= t:
                impact = ev["move"] * ev["w"]
                decay = 1.0 if j == si else 0.6 if j == si + 1 else 0.35
                if abs(impact) >= 0.05:
                    add(clip(impact * 1.2, -0.5, 0.5) * decay, f"Wyniki {ev['sym']}: akcje {pct(ev['move'], 1)} po publikacji",
                        f"waga w NQ ~{ev['w'] * 100:.0f}% → wpływ na indeks ≈ {pct(impact)}" +
                        (f" · oczekiwano ±{ev['exp_move']:.1f}%" if ev.get("exp_move") else "") +
                        (" · efekt wygasa" if j > si else ""), "earn")
            elif j == si:
                vol_flag += 2 if ev["w"] >= 0.08 else 1
                em = ev.get("exp_move")
                add(0, f"Czeka na wyniki {ev['sym']} ({when_pl} PL, {ev['when']})",
                    (f"opcje wyceniają ruch ±{em:.1f}% → dla NQ ≈ ±{em * ev['w']:.2f}%" if em else "publikacja dużej spółki z NQ") +
                    " · możliwa luka i zmiana kierunku", "earn", "w", pin=True)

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
                        add(0, f"{label}: {ev['act_raw']} vs prognoza {ev['fc_raw']}", "zgodnie z oczekiwaniami — brak impulsu", "macro", "w")
                    continue
                up = (ev["act"] < ev["fc"]) if inv else (ev["act"] > ev["fc"])
                add(sign * sur * imp * 0.35 * decay, f"{label}: {ev['act_raw']} vs prognoza {ev['fc_raw']}",
                    KIND_TXT[kind][0 if up else 1] + (" · efekt wygasa" if j > si else ""), "macro")
            elif j == si:
                vol_flag += 2 if ev["impact"] == "High" else 1
                if ev["fc"] is not None and sign:
                    cond = f"prognoza {ev['fc_raw']}: wyżej → {'byczo' if sign > 0 else 'niedźwiedzio'}, niżej → {'niedźwiedzio' if sign > 0 else 'byczo'}"
                else:
                    cond = "publikacja o dużej wadze — możliwy gwałtowny ruch"
                add(0, f"Czeka na {label}", cond + " · nie otwieraj pozycji tuż przed publikacją", "macro", "w", pin=True)

        # 6b) KALENDARZ (research2): dzień wygaśnięcia opcji — sprawdzone na Nasdaq-100 od 1990
        if OPEX and sid in ("nyam", "nypm"):
            hit, base, n = P2["opex"]
            sh = (logit(hit) - logit(base)) * 0.55
            add(sh, f"Dzień wygaśnięcia opcji (3. piątek)", f"od 1990 Nasdaq-100 rósł tylko w {hit:.0%} takich dni (zwykle {base:.0%}), {n} przypadków, stabilnie w obu połowach historii", "cal")
        # 7) MODEL v4 (z badania): zastępuje ręczne czynniki, które nie dodawały trafności poza próbką
        p_m, hist, first = None, None, None
        row = FROWS.get(sid)
        row_m = FROWS_M.get(sid) or row
        if row_m and MDL.get("dir"):
            try:
                p_m, contrib = apply_model(MDL["dir"], row_m)
                pl_ = MDL["dir"].get("platt")
                if p_m is not None and pl_:  # AUDIT FIX: kalibracja na prognozach poza próbką
                    p_m = sigm(pl_[0] * logit(p_m) + pl_[1])
            except Exception as e:
                print(f"[warn] model {sid}: {e}", file=sys.stderr)
                p_m, contrib = None, []
        if p_m is not None:
            f["model"] = logit(p_m)
            for w_ in why:
                if w_["g"] not in LIVE_GROUPS:
                    w_["ctx"] = True
            NEUTRAL = {"inny", "środek", "normalny", "brak", "płasko", "średni", "środek nocy"}
            for fn, cat, c in [x for x in contrib if abs(x[2]) >= 0.03 and x[1] not in NEUTRAL][:4]:
                cat = cat.replace("P ", "poprzednia sesja ", 1) if cat.startswith("P ") else cat
                if fn == "sweep poprzedniej sesji":   # to zdarzenie sprzed godzin, więc podajemy której sesji dotyczy i kiedy się skończyła
                    pn, pe = ("NY PM wczoraj", None) if j == 0 else (W[j - 1][1], W[j - 1][3].astimezone(PL).strftime("%H:%M"))
                    cat = cat.replace("poprzednia sesja", pn, 1) + (f" (sesja do {pe}, to nie jest świeże zebranie)" if pe else "")
                why.append({"sc": round(c, 3), "txt": f"{fn[0].upper() + fn[1:]}: {cat}", "plain": f"{fn}: {cat}",
                            "sub": "cecha z modelu statystycznego (2 lata danych, sprawdzony poza próbką)", "pin": False, "g": "model",
                            "cls": "p" if c > 0.02 else "n" if c < -0.02 else "w"})
            score = f["model"] + f.get("cal", 0.0) + LW["mult"]["earn"] * f["earn"]
        else:
            score = sum(LW["mult"][g] * f[g] for g in GROUPS if g != "model")
        if row and MDL.get("first") and row.get("P") and row.get("p0") is not None and status != "done":
            try:
                row_f = row
                if status == "live" and len(nq5):
                    _px = float(nq5["Close"].iloc[-1]); _P = row["P"]
                    if _P["h"] > _P["l"]:
                        row_f = dict(row, p0=min(max((_px - _P["l"]) / (_P["h"] - _P["l"]), 0.02), 0.98))
                p_hi, _ = apply_model(MDL["first"], dict(row_m, p0=row_f["p0"]))
                P_ = row["P"]
                taken = None
                if status == "live":
                    xs = seg(nq5, s, now + dt.timedelta(minutes=1))
                    if len(xs):
                        th, tl = float(xs["High"].max()) >= P_["h"], float(xs["Low"].min()) <= P_["l"]
                        taken = "oba" if th and tl else "hi" if th else "lo" if tl else None
                first = {"prev": "NY PM (wczoraj)" if j == 0 else W[j - 1][1], "hi": round(P_["h"] * 4) / 4, "lo": round(P_["l"] * 4) / 4,
                         "p_hi": None if p_hi is None else round(p_hi, 3), "taken": taken,
                         "base": (MDL["first"].get("baseline_hit")), "partial": status == "next" and (j > 0 and now < W[j - 1][3])}
            except Exception as e:
                print(f"[warn] first {sid}: {e}", file=sys.stderr)
        # 8) PROGNOZY POZIOMÓW (z badania: wybicie high/low poprzedniej sesji, duży zasięg)
        preds = {}
        if row and status != "done":
            P_ = row.get("P")
            xs = seg(nq5, s, now + dt.timedelta(minutes=1)) if status == "live" else nq5.iloc[0:0]
            for k in ("brk_hi", "brk_lo", "exp"):
                m_ = MDL.get(k)
                if not m_ or (k != "exp" and not (P_ and row.get("inside"))):
                    continue
                try:
                    pk, _ = apply_model(m_, row_m if row_m.get("p0") is not None else row)
                except Exception as e:
                    print(f"[warn] {k} {sid}: {e}", file=sys.stderr)
                    continue
                if pk is None:
                    continue
                it = {"p": round(pk, 3), "hist": calib_lookup(m_.get("calib"), sid, pk)}
                if k == "brk_hi":
                    it["lvl"] = round(P_["h"] * 4) / 4
                    it["done"] = bool(len(xs) and float(xs["High"].max()) > P_["h"])
                elif k == "brk_lo":
                    it["lvl"] = round(P_["l"] * 4) / 4
                    it["done"] = bool(len(xs) and float(xs["Low"].min()) < P_["l"])
                else:
                    it["typical"] = (XR.get(sid) or {}).get("typical")
                if k != "exp" and j > 0:               # high/low poprzedniej sesji zebrany jeszcze przed startem tej sesji
                    y = seg(nq5, W[j - 1][3], min(s, now + dt.timedelta(minutes=1)))
                    y = y[y["High"] > P_["h"]] if k == "brk_hi" else y[y["Low"] < P_["l"]]
                    it["zebrany"] = y.index[0].isoformat() if len(y) else None
                it["partial"] = status == "next" and j > 0 and now < W[j - 1][3]  # AUDIT FIX: level poprzedniej sesji jeszcze się zmienia
                preds[k] = it
        # 8b) NA ŻYWO: szansa dotknięcia levelu z aktualnej ceny i pozostałego czasu (model błądzenia losowego,
        #     skalibrowany na archiwum 5m: sd = 0.65 × typowy zasięg × √(pozostała część sesji), korekta 0.82)
        if preds and P_ and status in ("live", "next"):
            px_now = float(nq5["Close"].iloc[-1]) if len(nq5) else None
            t_rng = (XR.get(sid) or {}).get("today") or (XR.get(sid) or {}).get("typical")
            tot = (e - s).total_seconds()
            r_left = 1.0 if status == "next" else max(0.0, (e - now).total_seconds() / tot)
            for k, lvl, sgn in (("brk_hi", P_["h"], 1), ("brk_lo", P_["l"], -1)):
                it = preds.get(k)
                if not it or it.get("done") or px_now is None:
                    continue
                dist = (lvl - px_now) * sgn
                it["dist"] = round(dist)
                Fq = QF.get(sid)
                if Fq and sid == "nypm" and DOD.fomc(EV):   # decyzja Fed: zwykły wzór mocno zaniżał (26% vs 56%)
                    Fq = {**Fq, "sigma_pts": Fq["sigma_pts"] * DOD.FOMC_SIGMA}
                    it["fomc"] = True
                pq = QL.p_touch(Fq, dist, sgn > 0, r_left) if dist > 0 else None
                if pq is not None:  # v8: wzór agenta quant (σ z modelu HAR, Brier −5% vs stary; przy otwarciu stary zaniżał 44% vs 57%)
                    it["p_open"] = it["p"]
                    it["p"] = round(min(max(pq, 0.01), 0.97), 3)
                    it["live"] = status == "live"
                    it["min_left"] = round((e - now).total_seconds() / 60) if status == "live" else None
                    it["hist"] = {"hit": round(max(it["p"], 1 - it["p"]), 3), "n": 3395, "src": "quant"}
                    continue
                if status == "live" and t_rng and r_left > 0 and dist > 0:
                    sd = 0.65 * t_rng * math.sqrt(r_left)
                    pl = 0.82 * 2 * (1 - 0.5 * (1 + math.erf(dist / sd / math.sqrt(2))))
                    it["p_open"] = it["p"]
                    it["p"] = round(min(max(pl, 0.01), 0.97), 3)
                    it["live"] = True
                    it["min_left"] = round((e - now).total_seconds() / 60)
                    # AUDIT FIX: częstość dojścia do levelu w archiwum 5m dla danego przedziału p (audit/scripts/calib8b.py,
                    # 37 dni, checkpointy co 30 min) — z liczebnością PRZEDZIAŁU, nie całej próbki (było n=965 wszędzie)
                    q = it["p"]
                    reach, nb = next(v for t_, *v in L8B if q <= t_)
                    it["hist"] = None if reach is None else {"hit": round(reach if q >= 0.5 else 1 - reach, 3), "n": nb,
                                                             "reach": reach, "src": "5m"}
        # 8d) EDGE v3: wąska Azja → spokojny Londyn
        if sid == "lon" and status != "done" and now >= W[0][3]:
            try:
                an = asia_narrow(nq5, d, P3)
                if an:
                    preds["asiaq"] = an
            except Exception as ex:
                print(f"[warn] asiaq: {ex}", file=sys.stderr)
        # 8c) EDGE v2: luka do wczorajszego zamknięcia (NY AM) i struktura VIX → zasięg NY
        if sid == "nyam" or (sid == "nypm" and now >= W[2][3]):  # AUDIT FIX: horyzont luki to 16:00, nie koniec NY AM
            try:
                gp = gap_pred(nq5, d, now, "live" if sid == "nypm" else status, P2)
                if gp:
                    preds["gap"] = gp
            except Exception as ex:
                print(f"[warn] gap: {ex}", file=sys.stderr)
        if sid in ("nyam", "nypm") and status != "done" and VTS is not None and not KROTKI:
            if VTS > 1.0:
                hit, n = P2["vix_bw"]
                # AUDIT FIX: test dotyczył zasięgu CAŁEGO NY 9:00–16:00, próbki są skorelowane (n_eff≈21) → bez „trafności”
                preds["vixr"] = {"p": round(hit, 3), "hist": None, "n_raw": n, "ratio": round(VTS, 2), "big": True, "scope": "day"}
            elif VTS < 0.85:
                hit, n = P2["vix_ct"]
                preds["vixr"] = {"p": round(1 - hit, 3), "hist": None, "n_raw": n, "ratio": round(VTS, 2), "big": False, "scope": "day"}
        p_up = sigm(score)
        edge = abs(p_up - 0.5)
        # AUDIT FIX: model kierunku poza próbką nie bije „zawsze w górę” (53.9% vs 53.1%, n=1389; przy |p-0.5|≥0.1: 55.0% vs 57.6%).
        # Kierunek pokazujemy tylko, gdy model.json potwierdza przewagę (beats_base) albo trafność ≥ baza + 2 pp.
        dm = MDL.get("dir") or {}
        oos0 = (dm.get("oos") or [{}])[0]
        dir_ok = dm.get("beats_base") if "beats_base" in dm else \
            (oos0.get("hit") is not None and dm.get("baseline_hit") is not None and oos0["hit"] - dm["baseline_hit"] >= 0.02)
        if p_m is not None:
            # decyzja użytkownika: kierunek zawsze widoczny, ale z PRAWDZIWYM (skalibrowanym) prawdopodobieństwem
            bias = "bull" if p_up >= 0.5 else "bear"
        else:
            bias = "bull" if p_up > 0.55 else "bear" if p_up < 0.45 else "neu"
        strength = 0 if (bias == "neu" or edge < 0.05) else 1 if edge < 0.08 else 2 if edge < 0.12 else 3
        vol = "wysoka" if vol_flag >= 3 else "podwyższona" if vol_flag >= 1 else "normalna"
        why.sort(key=lambda w: (not w["pin"], bool(w.get("ctx")), -abs(w["sc"])))

        key = f"{d.isoformat()}|{sid}"
        if STARE or zamk:                         # bez świeżych świec nie ma stanu sesji ani szans
            preds, first = {}, None
        if zamk:
            history.pop(key, None)
        elif status == "next" and not (STARE and key in history):   # stare świece nie nadpisują prognozy
            history[key] = {"bias": bias, "p_up": round(p_up, 3), "f": {g: round(v, 4) for g, v in f.items() if v}}
        frozen = history.get(key)
        if frozen and STARE and status == "next":
            bias_show, p_show, note = frozen["bias"], frozen["p_up"], "prognoza z ostatnich świeżych świec"
        elif frozen and status != "next":
            bias_show, p_show, note = frozen["bias"], frozen["p_up"], "prognoza sprzed startu sesji"
        else:
            bias_show, p_show, note = bias, round(p_up, 3), None if status == "next" else ("brak prognozy sprzed startu — przeliczone po fakcie, nie liczy się do trafności" if status == "done" else "wyliczona w trakcie sesji")

        xr = XR.get(sid)
        if xr:
            xr = dict(xr)
            if vol_flag >= 3:
                xr["today"] = round(xr["today"] * 1.15)
            if rng_now is not None and not (status == "live" and STARE) and (status == "live" or realized is not None):
                xr["so_far"] = round(rng_now)

        LBv = None
        if LIVE_BIAS and status == "live" and not STARE and LBARS is not None and LP.get("live") and len(seg(nq5, s, e)):
            try:
                lsid = LB_SID[sid]
                lvv = {k_: v_ for k_, v_ in LLV.items() if not k_.startswith("_")}
                lvv["typ_range"] = LLV.get("_typ", {}).get(lsid)
                nn = now.astimezone(NY).replace(tzinfo=None)
                LBv = LIVE_BIAS(lsid, nn, LBARS, lvv, LP["live"])
                LBv.pop("features", None)
                LBv["od_pl"] = {"nyam": s.replace(hour=9, minute=0), "nypm": s.replace(hour=13, minute=0)}.get(sid, s).astimezone(PL).strftime("%H:%M")
            except Exception as ex:
                print(f"[warn] live bias {sid}: {ex}", file=sys.stderr)
        sessions.append({
            "id": sid, "name": name, "status": status, "live_bias": LBv, "quant": None if zamk else QF.get(sid),
            "zamk": zamk, "brak": bool(status == "done" and realized is None), "stare": bool(STARE and status == "live"),
            "realized_pts": None if realized is None else round(float(seg(nq5, s, e)["Close"].iloc[-1] - seg(nq5, s, e)["Open"].iloc[0])),
            "start": s.isoformat(), "end": e.isoformat(),
            "bias": bias_show, "p_up": p_show, "vol": vol, "note": note, "rowno": DOD.rowno(p_show),
            "wstepny": bool(status == "next" and j > 0 and now < W[j - 1][3]),
            "strength": (0 if abs(p_show - 0.5) < 0.05 else 1 if abs(p_show - 0.5) < 0.08 else 2 if abs(p_show - 0.5) < 0.12 else 3),
            "realized": None if realized is None else round(realized, 3),
            "range": xr, "why": why[:12], "model": p_m is not None,
            "hist": calib_lookup((MDL.get("dir") or {}).get("calib"), sid, p_show) if p_m is not None else None,
            "first": first, "pred": preds,
        })

        if status == "done" and realized is not None:
            p_prev = 1.0 if realized > 0 else 0.0
        elif status == "live" and realized is not None and MK:
            z = realized / (MK[sid]["sd"] or 0.3)
            p_prev = clip(0.5 + 0.5 * math.tanh(1.2 * z) * 0.9 + (p_up - 0.5) * 0.3, 0.02, 0.98)
        else:
            p_prev = p_up

    # dzień
    try:
        HAR = None if KROTKI else har_forecast(data, d, P2, nq_last)   # model liczony na pełnych dniach 9:30–16:00
        if HAR is not None:
            HAR["adj"] = r3_day_factors(data, d, EV, P3)
            # v8 (agent makro): FOMC — zasięg sesji kasowej ×1.25 prognozy HAR (n=95, z=5.0); dzień po FOMC ×1.25 (z=5.1)
            is_f = DOD.fomc
            fm = "dzień FOMC" if is_f(EV) else "dzień po FOMC" if is_f(events_for(data.get("events"), prev_trading_day(d))) else None
            if fm:
                HAR["pts_base"] = HAR["pts"]
                HAR["pts"] = round(HAR["pts"] * 1.2)
                HAR["big"] = bool(HAR["pts"] > HAR["typ_pts"])
                HAR["fomc"] = {"label": fm, "mult": 1.2, "n": 95}
    except Exception as ex:
        print(f"[warn] har: {ex}", file=sys.stderr); HAR = None
    LB_DAY, GAPT = None, None
    try:
        GEXS = gex_signal(data.get("dix"), d)
    except Exception as ex:
        print(f"[warn] gex: {ex}", file=sys.stderr); GEXS = None
    try:
        t9, t16 = dt.datetime(d.year, d.month, d.day, 9, 0, tzinfo=NY), dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=NY)
        if LIVE_BIAS and LBARS is not None and LP.get("live") and t9 <= now < t16 and not STARE and not KROTKI:
            lvv = {k_: v_ for k_, v_ in LLV.items() if not k_.startswith("_")}
            lvv["typ_range"] = LLV.get("_typ", {}).get("ny_day")
            LB_DAY = LIVE_BIAS("ny_day", now.replace(tzinfo=None), LBARS, lvv, LP["live"])
            LB_DAY.pop("features", None)
    except Exception as ex:
        print(f"[warn] live bias dzień: {ex}", file=sys.stderr)
    try:
        GAPT = None if STARE or KROTKI else gap_test(nq5, d, now)
    except Exception as ex:
        print(f"[warn] gap test: {ex}", file=sys.stderr)
    wts = [0.15, 0.2, 0.4, 0.25]
    wts = [0 if s["zamk"] else w for w, s in zip(wts, sessions)]
    day_p = sigm(sum(w * logit(s["p_up"]) for w, s in zip(wts, sessions)) / sum(wts) * 1.3)
    drivers, seen = [], set()
    for w in sorted([w for s in sessions for w in s["why"]], key=lambda w: -abs(w["sc"])):
        if abs(w["sc"]) > 0.03 and w["txt"] not in seen and not w.get("ctx"):
            seen.add(w["txt"])
            drivers.append(w["txt"])
        if len(drivers) == 3:
            break
    day_bias = "bull" if day_p >= 0.5 else "bear"  # decyzja użytkownika: zawsze kierunek, z prawdziwym %

    # levele: odległość od ceny i zgodność z biasem kluczowej sesji
    lv = key_levels(nq5, d, now)
    if GX:
        for nm, k in (("Call wall (gamma)", "call_wall"), ("Put wall (gamma)", "put_wall"), ("Gamma flip", "flip")):
            if GX.get(k):
                lv.append({"name": nm, "price": GX[k], "kind": "gex"})
    act = next((s for s in sessions if s["status"] != "done"), sessions[-1])
    for L in lv:
        L["dist"] = round(L["price"] - nq_last, 2) if nq_last else None
        if L["dist"] is not None:
            above = L["dist"] > 0
            L["side"] = "nad ceną" if above else "pod ceną"
            L["with_bias"] = (act["bias"] == "bull" and above) or (act["bias"] == "bear" and not above)
    lv.sort(key=lambda x: -x["price"])

    # trafność na żywo
    live = {k: [0, 0] for k in SIDS}
    brak = {k: sum(1 for q, v in history.items() if q.endswith("|" + k) and v.get("brak")) for k in SIDS}
    for k, v in sorted(history.items())[-200:]:
        sid = k.split("|")[1]
        if v.get("realized") is not None and v["bias"] != "neu":
            live[sid][1] += 1
            live[sid][0] += int((v["bias"] == "bull") == (v["realized"] > 0))

    market = {}
    if nq_last: market["NQ"] = round(nq_last, 2)
    if not data["tnxD"].empty:
        tnx = float(data["tnxD"]["Close"].iloc[-1]); tnx = tnx / 10 if tnx > 20 else tnx
        market["US10Y"] = round(tnx, 3)
    if not data["twoD"].empty: market["US2Y"] = round(float(data["twoD"]["Close"].iloc[-1]), 3)
    if not data["vixD"].empty: market["VIX"] = round(float(data["vixD"]["Close"].iloc[-1]), 2)
    if not data["zqD"].empty: market["Stopa Fed (ZQ)"] = f"{100 - float(data['zqD']['Close'].iloc[-1]):.2f}%"
    if zn_now is not None: market["ZN od wczoraj"] = f"{zn_now:+.2f}%"
    if dx_now is not None: market["DX od wczoraj"] = f"{dx_now:+.2f}%"
    if oil is not None: market["Ropa"] = f"{oil:+.1f}%"
    if credit is not None: market["HYG/LQD"] = f"{credit:+.2f}%"
    if FNG: market["Fear&Greed"] = f"{FNG['score']:.0f}"

    return {
        "generated_utc": now_utc.isoformat(),
        "date": d.isoformat(),
        "dane": {**SW, "krotki": KROTKI, "cena": None if nq_last is None else round(nq_last, 2),
                 "cena_t": (META["t"] if META else SW["do"]), "cena_zrodlo": "meta" if META else "swieca"},
        "sessions": sessions,
        "day": {"bias": day_bias, "p_up": round(day_p, 3), "rowno": DOD.rowno(round(day_p, 3)), "drivers": drivers, "har": HAR, "opex": OPEX, "vix_ts": None if VTS is None else round(VTS, 3),
                "live_bias": LB_DAY, "gap_test": GAPT, "gex": GEXS},
        "market": market,
        "levels": lv,
        "gamma": None if not GX else {"positive": GX["positive"], "qqq": GX["qqq"]},
        "events": [{"title": e["title"], "time_pl": e["t"].astimezone(PL).strftime("%H:%M"), "t": e["t"].isoformat(),
                    "impact": e["impact"], "forecast": e["fc_raw"], "actual": e["act_raw"], "ruch": DOD.ruch(e["title"], nq_last),
                    "dir": (None if not e["spec"] or e["act"] is None or e["fc"] is None or e["act"] == e["fc"] else
                            ("bull" if (e["spec"][1] > 0) == ((e["act"] < e["fc"]) if e["spec"][4] else (e["act"] > e["fc"])) else "bear"))}
                   for e in EV],
        "learning": {**LW, "groups": GROUP_PL},
        "model": None if not MDL.get("dir") else {"generated": MDL.get("generated"), "from": MDL.get("from"), "to": MDL.get("to"),
                                                  "oos": MDL["dir"].get("oos"), "first_base": (MDL.get("first") or {}).get("baseline_hit"),
                                                  "first_oos": (MDL.get("first") or {}).get("oos")},
        "sentiment": {"fng": FNG, "cot": COT, "pc": PC},
        "earnings": [{**e, "time_pl": dt.datetime.fromisoformat(e["t"]).astimezone(PL).strftime("%d.%m %H:%M")} for e in EARN],
        "validation": {"walk_forward": WF, "walk_forward_note": "stary predyktor Markov+momentum — NIE model, który daje bias",
                       "model_oos": {s_: v for s_, v in ((MDL.get("dir") or {}).get("by_session") or {}).items()},
                       "model_base": (MDL.get("dir") or {}).get("baseline_hit"),
                       "live": {k: {"hit": (h / n if n else None), "n": n, "brak": brak[k]} for k, (h, n) in live.items()},
                       "rates_model": RM},
    }


# ═══════════════════════════ POWIADOMIENIA (Discord) ═══════════════════════════
NAME_PL = {"bull": "BYCZY 🟢", "bear": "NIEDŹWIEDZI 🔴", "neu": "NEUTRALNY 🟡", "rowno": "PRAWIE 50/50 ⚪"}


def build_messages(out: dict, state: dict, now_utc: dt.datetime) -> list:
    msgs = []
    d = out["date"]
    for s in out["sessions"]:
        if s["status"] == "done" or s.get("zamk"):
            continue
        k = f"{d}|{s['id']}"
        old = state.get("bias", {}).get(k)
        nowy = "rowno" if s.get("rowno") else s["bias"]
        if nowy == "rowno" and old:               # wejście w pas 48–52% to nie zmiana kierunku
            nowy = old
        if live_io.should_notify(state, k, old, nowy, now_utc):
            why = "; ".join(w["txt"] for w in s["why"][:3])
            rng = f" · typowy zasięg ±{s['range']['today'] // 2} pkt" if s.get("range") else ""
            head = f"**{s['name']}** ({d}): bias {NAME_PL[nowy]}{' (wstępny)' if s.get('wstepny') else ''} · P(wzrost) {round(s['p_up'] * 100)}%{rng}"
            if old:
                head = f"**Zmiana biasu {s['name']}**: {NAME_PL[old]} → {NAME_PL[nowy]} · P(wzrost) {round(s['p_up'] * 100)}%"
            msgs.append(f"{head}\n> {why}")
            state.setdefault("bias", {})[k] = nowy
    for e in out["events"]:
        if e["impact"] != "High":
            continue
        t = dt.datetime.fromisoformat(e["t"])
        k = f"{e['t']}|{e['title']}"
        mins = (t - now_utc).total_seconds() / 60
        ile = f" NQ zwykle rusza się wtedy o ok. {e['ruch']['m5']} pkt w 5 min." if e.get("ruch") else ""
        if 0 < mins <= 40 and not state.get("pre", {}).get(k):
            msgs.append(f"⏰ Za ~{round(mins)} min: **{e['title']}** ({e['time_pl']} PL), prognoza {e['forecast'] or '—'}.{ile} Nie otwieraj pozycji tuż przed publikacją.")
            state.setdefault("pre", {})[k] = 1
        if e["actual"] and not state.get("post", {}).get(k):
            dirtxt = {"bull": "byczo dla NQ 🟢", "bear": "niedźwiedzio dla NQ 🔴"}.get(e["dir"], "w linii z prognozą")
            msgs.append(f"📊 **{e['title']}**: {e['actual']} vs prognoza {e['forecast'] or '—'} → {dirtxt}")
            state.setdefault("post", {})[k] = 1
    sw = (out.get("plan") or {}).get("swieca")
    if sw and now_utc < dt.datetime.fromisoformat(sw["wazne_do"]) and not state.get("swieca", {}).get(d):
        msgs.append(f"🕯️ **Mocna świeca 15:00–16:00 {'w górę' if sw['up'] else 'w dół'}** (cena {sw['cena']}). W takie dni o 22:00 NQ było {'wyżej' if sw['up'] else 'niżej'} w ok. "
                    f"{round(sw['p'] * 100)} na 100 przypadków (zwykle {round(sw['baza'] * 100)}). To mała przewaga, nie sygnał wejścia.")
        state.setdefault("swieca", {})[d] = 1
    for e in out.get("earnings", []):
        k = f"{e['sym']}|{e['t']}"
        if e.get("move") is not None and not state.get("earn", {}).get(k):
            imp = e["move"] * e["w"]
            msgs.append(f"🏢 **Wyniki {e['sym']}**: akcje {e['move']:+.1f}% po publikacji"
                        + (f" (opcje wyceniały ±{e['exp_move']:.1f}%)" if e.get("exp_move") else "")
                        + f" → wpływ na NQ ≈ {imp:+.2f}% {'🟢' if imp > 0 else '🔴'}")
            state.setdefault("earn", {})[k] = 1
    # sprzątanie starych wpisów
    for part in ("bias", "pre", "post", "earn", "swieca"):
        if part in state and len(state[part]) > 300:
            state[part] = dict(sorted(state[part].items())[-200:])
    return msgs


def send_discord(msgs: list):
    url = os.environ.get("DISCORD_WEBHOOK", "").strip()
    if not url or not msgs:
        return
    import requests
    page = os.environ.get("SITE_URL", "").strip()
    for m in msgs:
        try:
            requests.post(url, json={"content": (m + (f"\n{page}" if page else ""))[:1900]}, timeout=15)
        except Exception as e:
            print(f"[warn] discord: {e}", file=sys.stderr)


def archive_5m(nq5: pd.DataFrame):
    """Własna baza świec 5m (Yahoo trzyma tylko 60 dni) — dopisuje nowe świece do data/nq5m.csv."""
    try:
        if nq5.empty:
            return
        os.makedirs(os.path.dirname(ARCH_PATH), exist_ok=True)
        last = None
        if os.path.exists(ARCH_PATH):
            with open(ARCH_PATH, "rb") as fh:
                fh.seek(max(0, os.path.getsize(ARCH_PATH) - 300))
                tail = fh.read().decode(errors="ignore").strip().splitlines()
            if tail and tail[-1][:4].isdigit():
                last = pd.Timestamp(tail[-1].split(",")[0])
        x = nq5[["Open", "High", "Low", "Close", "Volume"]].copy()
        x.index = x.index.tz_convert("UTC")
        x = x[x.index < x.index[-1]]  # bez ostatniej, niezamkniętej świecy
        if last is not None:
            x = x[x.index > last]
        if len(x):
            x.round(2).to_csv(ARCH_PATH, mode="a", header=not os.path.exists(ARCH_PATH), index_label="time")
            print(f"[info] archiwum 5m: +{len(x)} świec", file=sys.stderr)
    except Exception as e:
        print(f"[warn] archiwum 5m: {e}", file=sys.stderr)


def main():
    def load(p):
        try:
            return json.load(open(p)) if os.path.exists(p) else {}
        except Exception:
            return {}
    history, state, bt = load(HIST_PATH), load(NOTIFY_PATH), load(BT_PATH)
    model = load(MODEL_PATH)
    now = dt.datetime.now(dt.timezone.utc)
    data = live_io.fetch_all(sys.modules[__name__])
    fresh = bt.get("version") == BT_VERSION and bt.get("generated") and \
        now - dt.datetime.fromisoformat(bt["generated"]) < dt.timedelta(hours=20)
    if not fresh:
        try:
            nb = run_backtest(fetch_bt(), data)
            if nb:
                bt = nb
                json.dump(bt, open(BT_PATH, "w"), separators=(",", ":"))
                print(f"[info] backtest: {bt['n']} sesji {bt['from']}→{bt['to']}, trafność wag ręcznych {bt['hit_manual']}", file=sys.stderr)
        except Exception as e:
            print(f"[warn] backtest: {e}", file=sys.stderr)
    data["bt"] = bt if bt.get("samples") else None
    data["model"] = model if model.get("dir") else None
    data["r2"] = load(R2_PATH)
    data["r3"] = load(R3_PATH)
    data["lp"] = load(LP_PATH)
    archive_5m(data["nq5"])
    if KAL.stan_swiec(data["nq5"].index if not data["nq5"].empty else None, now)["stan"] in ("stare", "brak"):
        data["meta_nq"] = live_io.cena_meta(data["nq5"], now)
    poprzednie = load(DATA_PATH)
    raw5 = data["nq5"]
    try:                                          # zmiana kontraktu w Yahoo (skok ok. 280 pkt w środku sesji) psuła zasięgi i levele
        import plan_dnia
        data["nq5"] = plan_dnia.roluj(raw5, data.get("ndxD"))
    except Exception as e:
        print(f"[warn] rolowanie: {e!r}", file=sys.stderr)
    out = build(data, now, history)
    if bt.get("samples"):
        out["backtest"] = {k: v for k, v in bt.items() if k != "samples"}
    try:
        import now_live
        now_live.attach(out, data, now, poprzednie)
    except Exception as e:
        print(f"[warn] now_live: {e!r}", file=sys.stderr)
    try:
        import plan_dnia
        plan_dnia.attach(out, {**data, "nq5": raw5}, now, poprzednie, ARCH_PATH)
        plan_dnia.zapisz_tropy(state, out.pop("tropy", None))
    except Exception as e:
        print(f"[warn] plan dnia: {e!r}", file=sys.stderr)
    DOD.dopisz(state, out.pop("cien", None) or [])
    json.dump(out, open(DATA_PATH, "w"), ensure_ascii=False, separators=(",", ":"), default=str)
    keys = sorted(history)[-600:]
    json.dump({k: history[k] for k in keys}, open(HIST_PATH, "w"), indent=1)
    msgs = build_messages(out, state, now) if os.environ.get("DISCORD_WEBHOOK", "").strip() else []
    send_discord(msgs)
    json.dump(state, open(NOTIFY_PATH, "w"), indent=1)
    print("OK", out["date"], [(s["name"], s["bias"], s["p_up"]) for s in out["sessions"]], f"{len(msgs)} powiadomień")


if __name__ == "__main__":
    main()
