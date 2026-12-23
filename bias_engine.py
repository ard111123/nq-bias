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

NY = ZoneInfo("America/New_York")
PL = ZoneInfo("Europe/Warsaw")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(OUT_DIR, "data.json")
HIST_PATH = os.path.join(OUT_DIR, "history.json")
NOTIFY_PATH = os.path.join(OUT_DIR, "notify_state.json")

SESS = [
    # id, nazwa, start (offset dni, h, m), koniec (offset dni, h, m) – czas NY
    ("asia", "Azja",   (-1, 18, 0), (0, 0, 0)),
    ("lon",  "Londyn", (0, 2, 0),   (0, 5, 0)),
    ("nyam", "NY AM",  (0, 9, 30),  (0, 12, 0)),
    ("nypm", "NY PM",  (0, 13, 30), (0, 16, 0)),
]
SIDS = [s[0] for s in SESS]
GROUPS = ["markov", "trend", "meanrev", "rates", "dollar", "curve", "fed", "oil", "credit", "breadth", "vol", "macro"]
GROUP_PL = {"markov": "statystyka sesji", "trend": "momentum", "meanrev": "mean reversion", "rates": "obligacje 10Y",
            "dollar": "dolar", "curve": "krzywa rentowności", "fed": "oczekiwania Fed", "oil": "ropa",
            "credit": "spready kredytowe", "breadth": "szerokość rynku", "vol": "zmienność", "macro": "dane makro"}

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
        "zqD":   dl("ZQ=F", "1mo", "1d"),
        "clD":   dl("CL=F", "1mo", "1d"),
        "hygD":  dl("HYG", "3mo", "1d"),
        "lqdD":  dl("LQD", "3mo", "1d"),
        "qqqD":  dl("QQQ", "3mo", "1d"),
        "rspD":  dl("RSP", "3mo", "1d"),
        "events": fetch_calendar(),
        "chain": fetch_chain(),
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
        return {"spot": spot, "rows": rows}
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
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def prev_trading_day(d: dt.date) -> dt.date:
    p = d - dt.timedelta(days=1)
    while p.weekday() >= 5:
        p -= dt.timedelta(days=1)
    return p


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


# ═══════════════════════════ GAMMA (opcje QQQ) ═══════════════════════════
def _bs_gamma(S, K, T, iv):
    if S <= 0 or K <= 0 or T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + 0.5 * iv * iv * T) / (iv * math.sqrt(T))
    return math.exp(-0.5 * d1 * d1) / (math.sqrt(2 * math.pi) * S * iv * math.sqrt(T))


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
    L = []

    def add(name, price, kind):
        if price is not None and not (isinstance(price, float) and math.isnan(price)):
            L.append({"name": name, "price": round(float(price) * 4) / 4, "kind": kind})

    rth = seg(nq5, dt.datetime(pd_.year, pd_.month, pd_.day, 9, 30, tzinfo=NY), dt.datetime(pd_.year, pd_.month, pd_.day, 16, 0, tzinfo=NY))
    if len(rth):
        add("High wczoraj (RTH)", rth["High"].max(), "liq")
        add("Low wczoraj (RTH)", rth["Low"].min(), "liq")
        add("Zamknięcie wczoraj 16:00", rth["Close"].iloc[-1], "ref")
    on_s = dt.datetime(pd_.year, pd_.month, pd_.day, 18, 0, tzinfo=NY) if pd_.weekday() < 4 else windows(d)[0][2]
    on_e = min(dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY), now)
    on = seg(nq5, on_s, on_e)
    if len(on):
        add("High nocy (ON)", on["High"].max(), "liq")
        add("Low nocy (ON)", on["Low"].min(), "liq")
    for sid, name, s, e in windows(d)[:2]:
        x = seg(nq5, s, min(e, now))
        if len(x) and now >= e:
            add(f"High {name}", x["High"].max(), "liq")
            add(f"Low {name}", x["Low"].min(), "liq")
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
def learn_weights(history: dict):
    """Regresja logistyczna (L2) na rozliczonych sesjach: kierunek sesji ~ wkłady czynników."""
    X, y = [], []
    for v in history.values():
        f, r = v.get("f"), v.get("realized")
        if f is None or r is None or r == 0:
            continue
        X.append([f.get(g, 0.0) for g in GROUPS])
        y.append(1.0 if r > 0 else 0.0)
    n = len(y)
    if n < 30:
        return {"n": n, "active": False, "mult": {g: 1.0 for g in GROUPS}}
    X, y = np.array(X), np.array(y)
    w, b, lam = np.ones(len(GROUPS)), 0.0, 2.0
    for _ in range(300):  # Newton/gradient na L2-logistycznej, start od wag ręcznych (=1)
        p = 1 / (1 + np.exp(-(X @ w + b)))
        gw = X.T @ (p - y) / n + lam * (w - 1) / n
        gb = float(np.mean(p - y))
        w -= 0.5 * gw
        b -= 0.5 * gb
    a = min(0.8, n / 150)  # im więcej danych, tym bardziej ufamy wagom wyuczonym
    mult = {g: round(float((1 - a) * 1.0 + a * clip(w[i], -1.0, 3.0)), 3) for i, g in enumerate(GROUPS)}
    acc = float(np.mean(((X @ w + b) > 0) == (y > 0.5)))
    return {"n": n, "active": True, "mult": mult, "trust": round(a, 2), "in_sample_hit": round(acc, 3)}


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


# ═══════════════════════════ GŁÓWNY SILNIK ═══════════════════════════
def build(data: dict, now_utc: dt.datetime, history: dict) -> dict:
    now = now_utc.astimezone(NY)
    d = target_date(now)
    W = windows(d)
    nq5, nqD = data["nq5"], data["nqD"]
    T, RG = session_tables(nq5)
    MK = markov_tables(T) if len(T) >= 10 else None
    TR = trend_z(nqD, d)
    if data["dxD"].empty or data["dx5"].empty:  # zapas: indeks DXY zamiast kontraktu DX
        data["dxD"], data["dx5"] = data.get("dxyD", pd.DataFrame()), data.get("dxy5", pd.DataFrame())
    RM = rates_model(nqD, data["znD"], data["dxD"])
    zn_now = last_vs_prev(data["zn5"], data["znD"], d)
    dx_now = last_vs_prev(data["dx5"], data["dxD"], d)
    EV = events_for(data.get("events"), d)
    LW = learn_weights(history)
    nq_last = float(nq5["Close"].iloc[-1]) if not nq5.empty else None
    GX = gamma_levels(data.get("chain"), nq_last)
    XR = expected_ranges(RG, data["vixD"])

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

    sessions = []
    p_prev = None
    prev_day_nypm = None
    if not T.empty:
        before = T[T.index < d]
        if len(before):
            prev_day_nypm = before["nypm"].iloc[-1]

    for j, (sid, name, s, e) in enumerate(W):
        status = "done" if now >= e else "live" if now >= s else "next"
        realized = seg_return(nq5, s, min(e, now + dt.timedelta(minutes=1))) if status != "next" else None
        rng_now = seg_range(nq5, s, min(e, now + dt.timedelta(minutes=1))) if status != "next" else None
        why, f = [], {g: 0.0 for g in GROUPS}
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

        score = sum(LW["mult"][g] * f[g] for g in GROUPS)
        p_up = sigm(score)
        edge = abs(p_up - 0.5)
        bias = "bull" if p_up > 0.55 else "bear" if p_up < 0.45 else "neu"
        strength = 0 if edge < 0.05 else 1 if edge < 0.08 else 2 if edge < 0.12 else 3
        vol = "wysoka" if vol_flag >= 3 else "podwyższona" if vol_flag >= 1 else "normalna"
        why.sort(key=lambda w: (not w["pin"], -abs(w["sc"])))

        key = f"{d.isoformat()}|{sid}"
        if status == "next":
            history[key] = {"bias": bias, "p_up": round(p_up, 3), "f": {g: round(v, 4) for g, v in f.items() if v}}
        frozen = history.get(key)
        if frozen and status != "next":
            bias_show, p_show, note = frozen["bias"], frozen["p_up"], "prognoza sprzed startu sesji"
        else:
            bias_show, p_show, note = bias, round(p_up, 3), None if status == "next" else "wyliczona w trakcie sesji"
        if status == "done" and realized is not None and frozen:
            history[key]["realized"] = round(realized, 3)

        xr = XR.get(sid)
        if xr:
            xr = dict(xr)
            if vol_flag >= 3:
                xr["today"] = round(xr["today"] * 1.15)
            if rng_now is not None:
                xr["so_far"] = round(rng_now)

        sessions.append({
            "id": sid, "name": name, "status": status,
            "start": s.isoformat(), "end": e.isoformat(),
            "bias": bias_show, "p_up": p_show, "strength": strength, "vol": vol, "note": note,
            "realized": None if realized is None else round(realized, 3),
            "range": xr, "why": why[:8],
        })

        if status == "done" and realized is not None:
            p_prev = 1.0 if realized > 0 else 0.0
        elif status == "live" and realized is not None and MK:
            z = realized / (MK[sid]["sd"] or 0.3)
            p_prev = clip(0.5 + 0.5 * math.tanh(1.2 * z) * 0.9 + (p_up - 0.5) * 0.3, 0.02, 0.98)
        else:
            p_prev = p_up

    # dzień
    wts = [0.15, 0.2, 0.4, 0.25]
    day_p = sigm(sum(w * logit(s["p_up"]) for w, s in zip(wts, sessions)) / sum(wts) * 1.3)
    drivers, seen = [], set()
    for w in sorted([w for s in sessions for w in s["why"]], key=lambda w: -abs(w["sc"])):
        if abs(w["sc"]) > 0.03 and w["txt"] not in seen:
            seen.add(w["txt"])
            drivers.append(w["txt"])
        if len(drivers) == 3:
            break
    day_bias = "bull" if day_p > 0.55 else "bear" if day_p < 0.45 else "neu"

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

    return {
        "generated_utc": now_utc.isoformat(),
        "date": d.isoformat(),
        "sessions": sessions,
        "day": {"bias": day_bias, "p_up": round(day_p, 3), "drivers": drivers},
        "market": market,
        "levels": lv,
        "gamma": None if not GX else {"positive": GX["positive"], "qqq": GX["qqq"]},
        "events": [{"title": e["title"], "time_pl": e["t"].astimezone(PL).strftime("%H:%M"), "t": e["t"].isoformat(),
                    "impact": e["impact"], "forecast": e["fc_raw"], "actual": e["act_raw"],
                    "dir": (None if not e["spec"] or e["act"] is None or e["fc"] is None or e["act"] == e["fc"] else
                            ("bull" if (e["spec"][1] > 0) == ((e["act"] < e["fc"]) if e["spec"][4] else (e["act"] > e["fc"])) else "bear"))}
                   for e in EV],
        "learning": {**LW, "groups": GROUP_PL},
        "validation": {"walk_forward": WF,
                       "live": {k: {"hit": (h / n if n else None), "n": n} for k, (h, n) in live.items()},
                       "rates_model": RM},
    }


# ═══════════════════════════ POWIADOMIENIA (Discord) ═══════════════════════════
NAME_PL = {"bull": "BYCZY 🟢", "bear": "NIEDŹWIEDZI 🔴", "neu": "NEUTRALNY 🟡"}


def build_messages(out: dict, state: dict, now_utc: dt.datetime) -> list:
    msgs = []
    d = out["date"]
    for s in out["sessions"]:
        if s["status"] == "done":
            continue
        k = f"{d}|{s['id']}"
        old = state.get("bias", {}).get(k)
        if old != s["bias"]:
            why = "; ".join(w["txt"] for w in s["why"][:3])
            rng = f" · typowy zasięg ±{s['range']['today'] // 2} pkt" if s.get("range") else ""
            head = f"**{s['name']}** ({d}): bias {NAME_PL[s['bias']]} · P(wzrost) {round(s['p_up'] * 100)}%{rng}"
            if old:
                head = f"**Zmiana biasu {s['name']}**: {NAME_PL[old]} → {NAME_PL[s['bias']]} · P(wzrost) {round(s['p_up'] * 100)}%"
            msgs.append(f"{head}\n> {why}")
            state.setdefault("bias", {})[k] = s["bias"]
    for e in out["events"]:
        if e["impact"] != "High":
            continue
        t = dt.datetime.fromisoformat(e["t"])
        k = f"{e['t']}|{e['title']}"
        mins = (t - now_utc).total_seconds() / 60
        if 0 < mins <= 40 and not state.get("pre", {}).get(k):
            msgs.append(f"⏰ Za ~{round(mins)} min: **{e['title']}** ({e['time_pl']} PL), prognoza {e['forecast'] or '—'}. Nie otwieraj pozycji tuż przed publikacją.")
            state.setdefault("pre", {})[k] = 1
        if e["actual"] and not state.get("post", {}).get(k):
            dirtxt = {"bull": "byczo dla NQ 🟢", "bear": "niedźwiedzio dla NQ 🔴"}.get(e["dir"], "w linii z prognozą")
            msgs.append(f"📊 **{e['title']}**: {e['actual']} vs prognoza {e['forecast'] or '—'} → {dirtxt}")
            state.setdefault("post", {})[k] = 1
    # sprzątanie starych wpisów
    for part in ("bias", "pre", "post"):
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


def main():
    def load(p):
        try:
            return json.load(open(p)) if os.path.exists(p) else {}
        except Exception:
            return {}
    history, state = load(HIST_PATH), load(NOTIFY_PATH)
    now = dt.datetime.now(dt.timezone.utc)
    out = build(fetch_all(), now, history)
    json.dump(out, open(DATA_PATH, "w"), ensure_ascii=False, indent=1, default=str)
    keys = sorted(history)[-600:]
    json.dump({k: history[k] for k in keys}, open(HIST_PATH, "w"), indent=1)
    msgs = build_messages(out, state, now) if os.environ.get("DISCORD_WEBHOOK", "").strip() else []
    send_discord(msgs)
    json.dump(state, open(NOTIFY_PATH, "w"), indent=1)
    print("OK", out["date"], [(s["name"], s["bias"], s["p_up"]) for s in out["sessions"]], f"{len(msgs)} powiadomień")


if __name__ == "__main__":
    main()
