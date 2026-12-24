"""dodatki.py — ostrzeżenie przed danymi, dzień FOMC, „prawie 50/50” i cichy test nowych szans (nic z testu nie trafia na stronę).

Liczby: kontrola z 24.12.2026 (NAS100 1m 2022–11.2026, sprawdzone na NQ). Test cichy: nowe wzory szansy dojścia do high/low
poprzedniej sesji w NY AM (nowcast) i NY PM (wzór boxów) zapisywane obok obecnych; ocena po 40–60 dniach.
"""
import math
import re

import pandas as pd

ROWNO = 0.02             # P(wzrost) 48–52% = „prawie 50/50”
FOMC_SIGMA = 2.8         # NY PM w dzień FOMC: σ × 2,8 (30 dni testu; strona dawała 26%, cena dochodziła w 56%)
TYPY = (("CPI", r"(core )?cpi [my]/[my]"), ("NFP", r"non-farm employment change"),
        ("FOMC", r"(federal funds rate|fomc statement|fomc economic projections)"), ("PCE", r"core pce price index m/m"))
# mediana ruchu w 5 min i 1 h, % ceny, z 12 ostatnich publikacji (do 11.2026)
RUCH = {"CPI": (0.511, 0.519), "NFP": (0.370, 0.503), "FOMC": (0.200, 0.693), "PCE": (0.166, 0.436)}
ZWYKLE = 0.080           # to samo okno w dzień bez danych
OBIE_FOMC = 0.71         # FOMC: 10 pkt w górę i w dół w 5 min (38 decyzji)

# nowcast NY AM: stałe i typowy rozkład wariancji w sesji (30 okien po 5 min od 9:30), nauka do 11.2026
NOW_TH = [1.0384, 0.9499, 0.3114, 0.8361]
NOW_PROF = [0.076844, 0.050125, 0.046599, 0.047367, 0.041011, 0.032307, 0.049405, 0.035787, 0.035576, 0.030929, 0.031141, 0.028404, 0.029552, 0.027683, 0.025007, 0.024489, 0.024864, 0.020615, 0.023018, 0.021609, 0.019526, 0.017711, 0.01782, 0.016504, 0.017086, 0.016628, 0.01606, 0.014837, 0.015585, 0.01372]


def typ(title):
    t = str(title or "").strip().lower()
    return next((k for k, r in TYPY if re.fullmatch(r, t)), None)


def rowno(p):
    return p is not None and abs(p - 0.5) <= ROWNO + 1e-9


def fomc(ev):
    """Dzień decyzji Fed (nie: protokół FOMC ani wystąpienia członków)."""
    return any(typ(e.get("title")) == "FOMC" for e in ev or [])


def ruch(title, cena):
    k = typ(title)
    if not k or not cena:
        return None
    a, b = RUCH[k]
    z = lambda x: int(round(x / 100 * cena))
    return {"typ": k, "m5": z(a), "h1": z(b), "zwykle": z(ZWYKLE), "n": 12, "obie": OBIE_FOMC if k == "FOMC" else None}


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def nowcast(F, dist, up, r, k):
    """P(dojścia do końca NY AM). r = suma wariancji Parkinsona dotąd / (σ/cena)², k = liczba zamkniętych świec 5m od 9:30."""
    if not F or not F.get("sigma_pts") or dist <= 0 or not 1 <= k < len(NOW_PROF):
        return None
    a, b = F["touch_up"] if up else F["touch_dn"]
    E, tot = sum(NOW_PROF[:k]), sum(NOW_PROF)
    w = (tot - E) / tot
    lr = min(max(0.5 * math.log(max(r, 1e-4) / E), -1.5), 1.5)
    s = b * NOW_TH[1] * F["sigma_pts"] * math.sqrt(w) * math.exp((NOW_TH[2] + NOW_TH[3] * (1 - w)) * lr)
    return min(max(a * NOW_TH[0] * 2 * (1 - _phi(dist / s)), 0.01), 0.97)


def cien(out, d, now, szansa):
    """Prognozy starym i nowym wzorem dla tej samej chwili. d = zamknięte świece 5m (czas NY)."""
    s = next((x for x in out["sessions"] if x["status"] == "live" and x["id"] in ("nyam", "nypm") and not x.get("zamk")), None)
    if s is None or d is None or not len(d):
        return []
    now = pd.Timestamp(now)
    st, px, rows = pd.Timestamp(s["start"]).tz_convert(d.index.tz), float(d["Close"].iloc[-1]), []
    x = d[d.index >= st]
    if not len(x) or now.tz_convert(d.index.tz) - d.index[-1] > pd.Timedelta(minutes=25):
        return []
    for k in ("brk_hi", "brk_lo"):
        it = (s.get("pred") or {}).get(k)
        if not it or it.get("done") or not it.get("live"):
            continue
        up = k == "brk_hi"
        dist = (it["lvl"] - px) * (1 if up else -1)
        if dist <= 0:
            continue
        if s["id"] == "nyam":
            F = s.get("quant") or {}
            if not F.get("sigma_pts"):
                continue
            pk = sum(math.log(h / l) ** 2 for h, l in zip(x["High"], x["Low"])) / (4 * math.log(2))
            p = nowcast(F, dist, up, pk / (F["sigma_pts"] / px) ** 2, int((x.index[-1] - st) / pd.Timedelta(minutes=5)) + 1)
        else:
            p = szansa(it["lvl"], px)
        if p is not None:
            rows.append([now.tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ"), s["id"], k, it["lvl"], round(px, 2),
                         it["p"], round(float(p), 3), int(fomc(out.get("events")))])
    return rows


def dopisz(state, rows):
    """Jeden wpis na pół godziny sesji i level; zostaje ok. 90 dni."""
    L = state.setdefault("cien", [])
    kl = lambda r: (r[0][:14] + str(int(r[0][14:16]) // 30), r[1], r[2])
    ma = {kl(r) for r in L[-60:]}
    L += [r for r in rows if kl(r) not in ma]
    state["cien"] = L[-1800:]
