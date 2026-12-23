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
