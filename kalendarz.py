"""kalendarz.py — święta i skrócone dni (czas NY) oraz ocena, czy świece są świeże. Bez sieci."""
import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd

NY = ZoneInfo("America/New_York")
STARE_MIN = 20                      # Yahoo ma ok. 10 min opóźnienia; codzienna dziura 00:00 NY daje najwyżej ok. 16 min


def _nty(y, m, wd, n):
    d = dt.date(y, m, 1)
    return d + dt.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))


def _wielki_piatek(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    h = (19 * a + b - d - (b - f + 1) // 3 + 15) % 30
    k = (32 + 2 * e + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    x = h + k - 7 * m + 114
    return dt.date(y, x // 31, x % 31 + 1) - dt.timedelta(days=2)


def _obs(d):
    return d + dt.timedelta(days={5: -1, 6: 1}.get(d.weekday(), 0))


def zamkniete(d):
    """Cały dzień bez handlu na CME: Nowy Rok, Wielki Piątek, Boże Narodzenie."""
    ny = dt.date(d.year, 1, 1)
    ny = ny + dt.timedelta(days=1) if ny.weekday() == 6 else ny          # NYSE nie przenosi soboty na 31.12
    return d in (ny, _wielki_piatek(d.year), _obs(dt.date(d.year, 12, 25)))


def swieto_usa(d):
    """Giełda w USA zamknięta, kontrakty CME krótko (do ok. 13:00 NY)."""
    y = d.year
    maj = dt.date(y, 5, 31)
    return d in (_nty(y, 1, 0, 3), _nty(y, 2, 0, 3), maj - dt.timedelta(days=maj.weekday()), _obs(dt.date(y, 6, 19)),
                 _obs(dt.date(y, 7, 4)), _nty(y, 9, 0, 1), _nty(y, 11, 3, 4))


def polowka(d):
    """Dzień skrócony: giełda do 13:00 NY, kontrakty do 13:15."""
    if d.weekday() >= 5 or zamkniete(d) or swieto_usa(d):
        return False
    return (d.month, d.day) in ((12, 24), (7, 3)) or d == _nty(d.year, 11, 3, 4) + dt.timedelta(days=1)


def krotki(d):
    return polowka(d) or swieto_usa(d)


def koniec_handlu(d):
    """Koniec handlu NQ w dniu d (czas NY) albo None."""
    if d.weekday() >= 5 or zamkniete(d):
        return None
    h, m = (13, 15) if polowka(d) else (13, 0) if swieto_usa(d) else (17, 0)
    return dt.datetime(d.year, d.month, d.day, h, m, tzinfo=NY)


def koniec_rth(d):
    return 13 if polowka(d) else 16


def otwarcie(now):
    """Początek trwającego handlu (18:00 NY poprzedniego dnia) albo None, gdy rynek jest zamknięty."""
    n = pd.Timestamp(now).tz_convert("America/New_York").to_pydatetime().astimezone(NY)
    d = n.date() + dt.timedelta(days=int(n.hour >= 18))
    k = koniec_handlu(d)
    if k is None or n >= k:
        return None
    p = d - dt.timedelta(days=1)
    return dt.datetime(p.year, p.month, p.day, 18, 0, tzinfo=NY)


def stan_swiec(ix, now, limit=STARE_MIN):
    """{'stan': ok|stare|zamkniete|brak, 'do': koniec ostatniej świecy, 'wiek_min'}. ix = starty świec 5m."""
    now, o = pd.Timestamp(now), otwarcie(now)
    if ix is None or len(ix) == 0:
        return {"stan": "brak", "do": None, "wiek_min": None}
    k = pd.DatetimeIndex(ix)
    k = (k.tz_localize("UTC") if k.tz is None else k.tz_convert("UTC")).max() + pd.Timedelta(minutes=5)
    if o is None:
        return {"stan": "zamkniete", "do": k.isoformat(), "wiek_min": None}
    w = (now - max(k, pd.Timestamp(o).tz_convert("UTC"))) / pd.Timedelta(minutes=1)
    return {"stan": "stare" if w > limit else "ok", "do": k.isoformat(), "wiek_min": int(max(0, w))}


def pelna(x, s, e):
    """Czy świece x pokrywają całą sesję [s, e): brak dziury na początku i końcu, min. 80% świec."""
    m5 = pd.Timedelta(minutes=5)
    return bool(len(x) and x.index[0] <= s + 2 * m5 and x.index[-1] >= e - 2 * m5 and len(x) >= 0.8 * ((e - s) / m5))
