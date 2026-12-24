"""
live_io.py — obsługa częstych aktualizacji (co 5 minut).
1) pamięć podręczna wolnych źródeł (dane dzienne, COT, opcje…): mniej zapytań do Yahoo,
   a przy chwilowym błędzie pobierania używamy ostatniej dobrej wartości zamiast pustej;
2) powiadomienie o ZMIANIE biasu dopiero, gdy nowy kierunek utrzyma się 15 minut.
"""
import os
import pickle
import sys
import time

import pandas as pd

CACHE_DIR = os.environ.get("BIAS_CACHE", ".cache_bias")
MIN, H = 60, 3600
DAILY_TTL = 25 * MIN
STALE_MAX = 24 * H            # najdłużej tyle używamy starej wartości po błędzie
FN_TTL = {"fetch_calendar": 10 * MIN, "fetch_chain": 25 * MIN, "fetch_cot": 6 * H,
          "fetch_fng": 1 * H, "fetch_dix": 3 * H, "fetch_earnings": 1 * H}
EMPTY_OK = {"fetch_earnings"}  # pusta lista = po prostu brak wyników w oknie
HOLD_MIN = 15


def _good(v, key):
    if v is None:
        return False
    if isinstance(v, pd.DataFrame):
        return not v.empty
    return key in EMPTY_OK or bool(v)


def _path(key):
    return os.path.join(CACHE_DIR, "".join(c if c.isalnum() else "_" for c in key) + ".pkl")


def cached(key, ttl, fn, now=None):
    now = now or time.time()
    old = None
    try:
        with open(_path(key), "rb") as fh:
            old = pickle.load(fh)
        if now - old["t"] < ttl:
            return old["v"]
    except Exception:
        old = None
    v = fn()
    if _good(v, key):
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(_path(key), "wb") as fh:
                pickle.dump({"t": now, "v": v}, fh)
        except Exception as e:
            print(f"[warn] cache {key}: {e}", file=sys.stderr)
        return v
    if old is not None and now - old["t"] < STALE_MAX:
        print(f"[warn] {key}: pobieranie nieudane, używam danych sprzed {round((now - old['t']) / 60)} min", file=sys.stderr)
        return old["v"]
    return v


def fetch_all(be):
    """be = moduł bias_engine. Te same dane co be.fetch_all(), ale wolne źródła idą przez pamięć podręczną."""
    orig = {n: getattr(be, n) for n in ["dl", *FN_TTL]}

    def dl(sym, period, interval):
        if interval == "1d":
            return cached(f"dl_{sym}_{period}_{interval}", DAILY_TTL, lambda: orig["dl"](sym, period, interval))
        d = orig["dl"](sym, period, interval)      # świece 5m zawsze świeże
        if d.empty:
            time.sleep(5)
            d = orig["dl"](sym, period, interval)
        return d

    try:
        be.dl = dl
        for n, ttl in FN_TTL.items():
            setattr(be, n, lambda n=n, ttl=ttl: cached(n, ttl, orig[n]))
        return be.fetch_all()
    finally:
        for n, f in orig.items():
            setattr(be, n, f)


def meta_ok(m, nq5, now, max_min=30):
    """Cena bieżąca z metadanych Yahoo → {"px", "t"} albo None (gdy starsza niż świece, stara lub oderwana od rynku)."""
    try:
        px, t = float(m["regularMarketPrice"]), m["regularMarketTime"]
        t = pd.Timestamp(t, unit="s", tz="UTC") if isinstance(t, (int, float)) else pd.Timestamp(t).tz_convert("UTC")
        now = pd.Timestamp(now)
        if not px > 0 or t > now + pd.Timedelta(minutes=2) or now - t > pd.Timedelta(minutes=max_min):
            return None
        if nq5 is not None and len(nq5):
            if t <= nq5.index[-1] or abs(px / float(nq5["Close"].iloc[-1]) - 1) > 0.08:
                return None
        return {"px": px, "t": t.isoformat()}
    except Exception:
        return None


def cena_meta(nq5, now, sym="NQ=F"):
    """Awaria świec (np. Yahoo nie daje 5m od 00:00 do 9:30 NY w dni skrócone): sama cena z odpowiedzi chart → meta."""
    try:
        import yfinance as yf
        t = yf.Ticker(sym)
        t.history(period="1d", interval="5m", prepost=True)
        m = dict(t.get_history_metadata() or {})
    except Exception as e:
        print(f"[warn] cena z meta: {e}", file=sys.stderr)
        return None
    r = meta_ok(m, nq5, now)
    print(f"[warn] świece {sym} stoją; meta: {m.get('regularMarketPrice')} z {m.get('regularMarketTime')}, użyta: {bool(r)}", file=sys.stderr)
    return r


def should_notify(state, k, old, new, now_utc):
    """Pierwszy bias sesji → od razu. Zmiana → dopiero po HOLD_MIN minutach w nowym kierunku."""
    pend = state.setdefault("pend", {})
    if old is None or old == new:
        pend.pop(k, None)
        return old is None
    p = pend.get(k)
    if not p or p["bias"] != new:
        pend[k] = {"bias": new, "t": now_utc.timestamp()}
        for x in sorted(pend)[:-20]:
            pend.pop(x)
        return False
    if now_utc.timestamp() - p["t"] >= HOLD_MIN * 60:
        pend.pop(k, None)
        return True
    return False
