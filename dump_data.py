"""Zrzut surowych danych do data/raw/ — żeby badania (i agenci) mogli testować offline na prawdziwych danych."""
import os
from bias_engine import dl

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw")
os.makedirs(OUT, exist_ok=True)
JOBS = [
    ("NQ=F", "730d", "1h", "nq_1h"), ("ES=F", "730d", "1h", "es_1h"),
    ("NQ=F", "max", "1d", "nq_1d"), ("^NDX", "max", "1d", "ndx_1d"), ("QQQ", "max", "1d", "qqq_1d"),
    ("ES=F", "max", "1d", "es_1d"), ("^VIX", "max", "1d", "vix_1d"), ("^VIX3M", "max", "1d", "vix3m_1d"),
    ("^VIX9D", "max", "1d", "vix9d_1d"), ("^VVIX", "max", "1d", "vvix_1d"), ("DX-Y.NYB", "max", "1d", "dxy_1d"),
    ("ZN=F", "max", "1d", "zn_1d"), ("ZN=F", "730d", "1h", "zn_1h"), ("DX=F", "730d", "1h", "dx_1h"),
    ("NQ=F", "59d", "5m", "nq_5m"), ("ES=F", "59d", "5m", "es_5m"),
]
for sym, per, iv, name in JOBS:
    try:
        d = dl(sym, per, iv)
        if d is not None and len(d):
            d.to_csv(os.path.join(OUT, name + ".csv"))
            print(name, len(d), d.index[0], d.index[-1])
        else:
            print(name, "PUSTE")
    except Exception as e:
        print(name, "BŁĄD", e)

# ── MAKRO z FRED (darmowe CSV, bez klucza) ──
import pandas as pd
FRED = ["DGS2", "DGS10", "T10Y2Y", "T10Y3M", "DFII10", "T10YIE", "DFF", "SOFR", "BAMLH0A0HYM2", "BAMLC0A0CM",
        "NFCI", "STLFSI4", "WALCL", "WTREGEN", "RRPONTSYD", "M2SL", "CPIAUCSL", "CPILFESL", "PCEPILFE", "UNRATE",
        "PAYEMS", "ICSA", "UMCSENT", "INDPRO", "RSAFS", "DTWEXBGS", "DCOILWTICO", "VIXCLS"]
MD = os.path.join(OUT, "macro")
os.makedirs(MD, exist_ok=True)
for sid in FRED:
    try:
        d = pd.read_csv(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")
        d.to_csv(os.path.join(MD, sid + ".csv"), index=False)
        print("FRED", sid, len(d), d.iloc[0, 0], d.iloc[-1, 0])
    except Exception as e:
        print("FRED", sid, "BŁĄD", e)

# ── Mag 7 + AVGO: 1h z premarketem (730 dni) i dzienne; GEX/DIX (SqueezeMetrics, darmowe) ──
for t in ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO"]:
    for per, iv in (("730d", "1h"), ("max", "1d")):
        try:
            d = dl(t, per, iv)
            if d is not None and len(d):
                d.to_csv(os.path.join(OUT, f"{t.lower()}_{iv}.csv"))
                print(t, iv, len(d))
        except Exception as e:
            print(t, iv, "BŁĄD", e)
try:
    g = pd.read_csv("https://squeezemetrics.com/monitor/static/DIX.csv")
    g.to_csv(os.path.join(OUT, "dix_gex.csv"), index=False)
    print("DIX/GEX", len(g), g.iloc[0, 0], g.iloc[-1, 0])
except Exception as e:
    print("DIX/GEX BŁĄD", e)
