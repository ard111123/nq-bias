# Badanie edge v3 — nowe hipotezy (patrz SURVEY.md)

_2026-12-23T08:46:43 UTC_ · zaliczona = |z|≥3 i ten sam kierunek z |z|≥1.5 w obu połowach historii · testów: 80 · zaliczonych: 9 · oczekiwane fałszywe przy H0 ≈ 0.16


## A1 IBS (Pagonidis)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| IBS < 0.10 dziś → NDX rośnie jutro | 1324 | 56.5% (baza 54.7%) | 52.7% | 60.3% | 1.33 (-1.01/2.89) [1.25] |  |
| IBS < 0.20 dziś → NDX rośnie jutro | 2038 | 55.4% (baza 54.7%) | 53.0% | 57.8% | 0.65 (-1.08/2.0) [0.61] |  |
| IBS > 0.80 dziś → NDX rośnie jutro | 2996 | 54.7% (baza 54.7%) | 53.7% | 55.6% | -0.01 (-0.73/0.72) [-0.01] |  |
| IBS > 0.90 dziś → NDX rośnie jutro | 1957 | 54.8% (baza 54.7%) | 53.7% | 56.0% | 0.13 (-0.63/0.82) [0.13] |  |
| IBS < 0.20 i close > SMA200 → rośnie jutro | 1383 | 55.8% (baza 54.7%) | 53.3% | 58.4% | 0.85 (-0.75/1.96) [0.8] |  |

## A2 RSI(2) (Connors)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| RSI2 < 10 i close > SMA200 → rośnie jutro | 569 | 58.9% (baza 54.7%) | 60.6% | 57.2% | 2.01 (1.99/0.85) [2.19] |  |
| RSI2 < 10 i close < SMA200 → rośnie jutro | 356 | 58.7% (baza 54.7%) | 61.8% | 55.6% | 1.53 (1.91/0.25) [1.53] |  |
| RSI2 > 90 i close < SMA200 → rośnie jutro (oczek. mniej) | 213 | 53.5% (baza 54.7%) | 53.8% | 53.3% | -0.34 (-0.19/-0.29) [-0.37] |  |
| RSI2 < 10 → średni zwrot jutro % vs pozostałe dni | 967 | 0.3245 (ref 0.0356) | 0.3426 | 0.3066 | 3.88 (2.64/2.93) | ✓ |

## A3 VRP

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| VRP (VIX²−RV²) w górnych 20% roku → NDX rośnie jutro | 2016 | 56.6% (baza 54.7%) | 54.7% | 58.5% | 1.73 (-0.01/2.46) [1.82] |  |
| VRP w dolnych 20% (RV > implikowana) → NDX rośnie jutro | 2135 | 53.9% (baza 54.7%) | 53.9% | 53.8% | -0.76 (-0.52/-0.55) [-0.78] |  |
| VRP < 0 → średni zwrot jutro % vs reszta | 5789 | 0.0433 (ref 0.1058) | 0.0736 | 0.0129 | -1.88 (-0.22/-2.64) |  |

## A4 VIX struktura

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| VIX/VIX3M > 1 (backwardation) → NDX rośnie jutro | 563 | 56.1% (baza 54.7%) | 53.4% | 58.9% | 0.69 (-0.44/1.41) [0.77] |  |
| VIX/VIX3M < 0.80 (głębokie contango) → NDX rośnie jutro | 284 | 59.5% (baza 54.7%) | 63.4% | 55.6% | 1.63 (2.08/0.23) [1.68] |  |
| skok VIX/VIX3M w górnych 10% (nagły strach) → rośnie jutro | 518 | 56.2% (baza 54.7%) | 54.0% | 58.3% | 0.69 (-0.2/1.17) [0.76] |  |
| VIX9D/VIX > 1.1 → NDX rośnie jutro | 227 | 59.0% (baza 54.7%) | 59.3% | 58.8% | 1.32 (0.99/0.88) [1.47] |  |
| VIX9D/VIX < 0.85 → NDX rośnie jutro | 619 | 56.1% (baza 54.7%) | 57.3% | 54.8% | 0.69 (0.92/0.06) [0.67] |  |

## A4 VVIX (Park)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| VVIX/VIX w górnych 20% → NDX rośnie jutro | 1330 | 57.5% (baza 54.7%) | 57.3% | 57.7% | 2.08 (1.35/1.59) [2.1] |  |
| skok VVIX w górnych 10% → NDX rośnie jutro | 507 | 58.0% (baza 54.7%) | 56.9% | 59.1% | 1.5 (0.72/1.4) [1.6] |  |
| VVIX/VIX górne 20% → zwrot 5 dni % vs reszta (co 5. sesja) | 273 | 0.319 (ref 0.3015) | 0.1999 | 0.4371 | 0.11 (-0.22/0.38) |  |

## A5 zasięg ponad HAR+VIX

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| baza: odsetek dni z zasięgiem powyżej prognozy HAR+VIX (rolling refit) | 7296 | 39.6% | 0.0% | 0.0% | stat |  |
| VIX9D/VIX > 1 wczoraj → zasięg dnia powyżej prognozy HAR+VIX | 1063 | 42.4% (baza 39.6%) | 42.8% | 42.1% | 1.87 (1.47/1.17) [1.86] |  |
| VIX9D/VIX < 0.85 wczoraj → zasięg dnia powyżej prognozy HAR+VIX | 619 | 31.8% (baza 39.6%) | 28.8% | 34.8% | -3.97 (-3.89/-1.72) [-4.17] | ✓ |
| VIX/VIX3M > 1 wczoraj → zasięg dnia powyżej prognozy HAR+VIX | 563 | 44.0% (baza 39.6%) | 43.1% | 45.0% | 2.15 (1.18/1.86) [1.92] |  |
| VVIX/VIX w górnych 20% wczoraj → zasięg dnia powyżej prognozy HAR+VIX | 1330 | 33.8% (baza 39.6%) | 31.4% | 36.2% | -4.32 (-4.32/-1.78) [-4.56] | ✓ |
| VRP < 0 wczoraj (RV > IV) → zasięg dnia powyżej prognozy HAR+VIX | 4268 | 37.9% (baza 39.6%) | 43.7% | 32.1% | -2.29 (3.82/-7.06) [-2.29] |  |
| VRP w górnych 20% wczoraj → zasięg dnia powyżej prognozy HAR+VIX | 1654 | 46.1% (baza 39.6%) | 46.8% | 45.5% | 5.41 (4.22/3.43) [5.57] | ✓ |
| NR7 wczoraj (Crabel) → zasięg dnia powyżej prognozy HAR+VIX | 1131 | 41.4% (baza 39.6%) | 46.6% | 36.2% | 1.21 (3.36/-1.66) [1.17] |  |
| inside day wczoraj → zasięg dnia powyżej prognozy HAR+VIX | 724 | 50.4% (baza 39.6%) | 51.4% | 49.5% | 5.94 (4.57/3.82) [5.86] | ✓ |
| dzień FOMC → zasięg dnia powyżej prognozy HAR+VIX | 135 | 58.5% (baza 39.6%) | 50.7% | 66.2% | 4.49 (1.86/4.48) [4.1] | ✓ |
| dzień po FOMC → zasięg dnia powyżej prognozy HAR+VIX | 135 | 41.5% (baza 39.6%) | 38.8% | 44.1% | 0.44 (-0.14/0.76) [0.46] |  |
| dzień NFP (przybl.) → zasięg dnia powyżej prognozy HAR+VIX | 327 | 47.4% (baza 39.6%) | 49.1% | 45.7% | 2.87 (2.47/1.6) [2.99] |  |
| OPEX (3. piątek) → zasięg dnia powyżej prognozy HAR+VIX | 341 | 30.8% (baza 39.6%) | 27.1% | 34.5% | -3.33 (-3.35/-1.37) [-3.85] |  |
| poniedziałek → zasięg dnia powyżej prognozy HAR+VIX | 1371 | 36.7% (baza 39.6%) | 39.4% | 34.0% | -2.22 (-0.11/-3.03) [-2.25] |  |
| |zwrot wczoraj| > 2% (szok) → zasięg dnia powyżej prognozy HAR+VIX | 1298 | 38.0% (baza 39.6%) | 44.4% | 31.6% | -1.21 (2.47/-4.19) [-1.08] |  |
| dzień FOMC → średnia reszta log-zasięgu vs pozostałe | 135 | 0.0025 (ref -0.0004) | 0.001 | 0.0039 | 4.42 (2.0/4.13) | ✓ |
| dzień NFP → średnia reszta log-zasięgu vs pozostałe | 327 | 0.0006 (ref -0.0004) | 0.0004 | 0.0007 | 2.15 (0.98/2.27) |  |

## A6 FOMC

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| dzień FOMC → NDX rośnie (close→close) | 135 | 58.5% (baza 54.7%) | 56.7% | 60.3% | 0.9 (0.34/0.93) [1.03] |  |
| dzień przed FOMC → NDX rośnie | 135 | 57.0% (baza 54.7%) | 58.2% | 55.9% | 0.55 (0.58/0.2) [0.61] |  |
| dzień FOMC → średni zwrot % vs inne dni | 135 | 0.2412 (ref 0.0629) | 0.1883 | 0.2934 | 1.51 (0.97/1.14) |  |
| dzień NFP → NDX rośnie | 371 | 56.9% (baza 54.7%) | 60.5% | 53.2% | 0.85 (1.6/-0.4) [0.81] |  |

## A10 NR7/inside (Crabel)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| baza: dzień wybija high LUB low wczoraj | 9310 | 90.0% | 90.2% | 89.8% | stat |  |
| [mech.] po NR7 → wybicie high lub low wczoraj | 1430 | 97.5% (baza 90.0%) | 97.5% | 97.6% | stat, z=9.51 |  |
| [mech.] po NR7 → wybicie OBU stron (outside day) | 1430 | 22.2% (baza 10.1%) | 23.4% | 21.1% | stat, z=15.28 |  |
| [mech.] po inside day → wybicie OBU stron | 921 | 19.0% (baza 10.1%) | 18.7% | 19.3% | stat, z=9.0 |  |
| po NR7 → NDX rośnie (kierunek) | 1430 | 54.0% (baza 54.7%) | 51.6% | 56.4% | -0.52 (-1.65/0.91) [-0.52] |  |
| po NR7 → zasięg > mediany 20 dni | 1430 | 41.5% (baza 49.0%) | 43.1% | 39.9% | -5.66 (-3.14/-4.87) [-5.48] | ✓ |

## A7 rebalans miesięczny

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| duża różnica akcje−obligacje MTD → 3 ostatnie sesje odwrotnie (trafność) | 146 | 60.3% (baza 50.0%) | 60.3% | 60.3% | 2.48 (1.76/1.76) [2.84] |  |
| sygnał × zwrot (−sign(MTD spread)·zwrot 3 ost. sesji, %) | 293 | 0.1729 | 0.1149 | 0.2306 | 1.42 (0.67/1.32) [1.51] |  |
| odbicie: −sign(spread)·zwrot 3 pierwszych sesji nowego miesiąca (oczek. <0) | 292 | -0.2295 | -0.1452 | -0.3138 | -1.62 (-0.7/-1.6) [-1.68] |  |

## A8 noc/dzień (QQQ)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| baza: noc (close→open) rośnie | 6973 | 55.1% | 53.7% | 56.5% | stat |  |
| po spadku dnia (close→close) noc rośnie | 3148 | 57.1% (baza 55.1%) | 57.2% | 57.1% | 2.31 (1.66/1.61) [2.48] |  |
| po spadku > 1% noc rośnie | 1318 | 57.1% (baza 55.1%) | 55.5% | 58.6% | 1.43 (0.23/1.79) [1.46] |  |
| po spadku dnia → średni zwrot nocy % vs po wzroście | 3148 | 0.0715 (ref 0.0356) | 0.0791 | 0.0638 | 1.62 (1.38/0.88) |  |
| luka > +0.5% → sesja open→close spada (odwrócenie) | 1539 | 46.4% (baza 46.9%) | 48.9% | 43.9% | -0.38 (1.12/-1.66) [-0.41] |  |
| luka < −0.5% → sesja open→close rośnie (odwrócenie) | 1261 | 50.3% (baza 52.3%) | 48.1% | 52.5% | -1.47 (-2.14/0.05) [-1.43] |  |
| wszystkie dni: znak dnia przeciwny do znaku nocy | 6841 | 50.0% (baza 50.0%) | 50.0% | 50.0% | 0.04 (0.0/0.05) [0.04] |  |
| znak nocy wczoraj = znak nocy dziś | 6972 | 46.7% (baza 50.0%) | 44.7% | 48.8% | -5.44 (-6.3/-1.39) [-5.33] |  |
| znak sesji dziennej wczoraj = znak sesji dziś | 6973 | 48.9% (baza 50.0%) | 48.8% | 49.0% | -1.81 (-1.39/-1.17) [-1.82] |  |

## A9 lead-lag → QQQ jutro open→close

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| HYG (kredyt HY): reszta wzgl. QQQ w górnych 20% dziś → QQQ rośnie jutro | 904 | 55.5% (baza 52.4%) | 55.5% | 55.5% | 1.91 (1.35/1.35) [1.87] |  |
| HYG (kredyt HY): reszta wzgl. QQQ w dolnych 20% dziś → QQQ rośnie jutro | 964 | 51.0% (baza 52.4%) | 50.0% | 52.1% | -0.82 (-1.04/-0.13) [-0.88] |  |
| TLT (obligacje): reszta wzgl. QQQ w górnych 20% dziś → QQQ rośnie jutro | 1176 | 52.8% (baza 52.4%) | 53.6% | 52.0% | 0.31 (0.59/-0.15) [0.31] |  |
| TLT (obligacje): reszta wzgl. QQQ w dolnych 20% dziś → QQQ rośnie jutro | 1195 | 51.6% (baza 52.4%) | 53.1% | 50.2% | -0.5 (0.36/-1.07) [-0.51] |  |
| DXY (dolar): reszta wzgl. QQQ w górnych 20% dziś → QQQ rośnie jutro | 1306 | 48.7% (baza 52.4%) | 47.6% | 49.8% | -2.65 (-2.42/-1.32) [-2.8] |  |
| DXY (dolar): reszta wzgl. QQQ w dolnych 20% dziś → QQQ rośnie jutro | 1445 | 53.1% (baza 52.4%) | 51.2% | 54.9% | 0.55 (-0.6/1.37) [0.57] |  |
| VIX: reszta wzgl. QQQ w górnych 20% dziś → QQQ rośnie jutro | 1364 | 51.5% (baza 52.4%) | 52.2% | 50.7% | -0.66 (-0.08/-0.85) [-0.7] |  |
| VIX: reszta wzgl. QQQ w dolnych 20% dziś → QQQ rośnie jutro | 1382 | 51.2% (baza 52.4%) | 47.8% | 54.6% | -0.89 (-2.42/1.16) [-0.87] |  |
| NQ silniejszy od ES (górne 20%) dziś → QQQ rośnie jutro | 1238 | 53.8% (baza 52.4%) | 52.7% | 54.9% | 1.01 (0.15/1.28) [1.06] |  |
| NQ słabszy od ES (dolne 20%) dziś → QQQ rośnie jutro | 1267 | 52.5% (baza 52.4%) | 50.4% | 54.6% | 0.09 (-0.99/1.12) [0.09] |  |

## B1 periodyczność sesji (HKS 2010)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| Azja: znak wczoraj = znak dziś | 572 | 47.4% (baza 50.0%) | 45.1% | 49.6% | -1.25 (-1.66/-0.12) [-1.28] |  |
| Azja: znak sumy 5 poprzednich dni = znak dziś | 583 | 48.7% (baza 50.0%) | 49.8% | 47.6% | -0.62 (-0.06/-0.82) [-0.6] |  |
| Londyn: znak wczoraj = znak dziś | 575 | 50.1% (baza 50.0%) | 49.8% | 50.3% | 0.04 (-0.06/0.12) [0.04] |  |
| Londyn: znak sumy 5 poprzednich dni = znak dziś | 578 | 49.5% (baza 50.0%) | 47.8% | 51.2% | -0.25 (-0.76/0.41) [-0.25] |  |
| NY AM: znak wczoraj = znak dziś | 579 | 51.3% (baza 50.0%) | 52.6% | 50.0% | 0.62 (0.88/0.0) [0.63] |  |
| NY AM: znak sumy 5 poprzednich dni = znak dziś | 593 | 49.8% (baza 50.0%) | 54.7% | 44.8% | -0.12 (1.63/-1.8) [-0.12] |  |
| NY PM: znak wczoraj = znak dziś | 567 | 47.6% (baza 50.0%) | 48.4% | 46.8% | -1.13 (-0.53/-1.07) [-1.03] |  |
| NY PM: znak sumy 5 poprzednich dni = znak dziś | 562 | 49.8% (baza 50.0%) | 48.4% | 51.2% | -0.08 (-0.54/0.42) [-0.09] |  |

## B2 momentum × gamma (Baltussen 2021)

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| wszystkie dni: 16:00→15:00 przewiduje 15–16 | 583 | 49.1% (baza 50.0%) | 50.2% | 47.9% | -0.46 (0.06/-0.7) [-0.45] |  |
| „ujemna gamma” (VIX/VIX3M wczoraj > 0.95) → kontynuacja w 15–16 | 133 | 51.1% (baza 50.0%) | 51.5% | 50.7% | 0.26 (0.25/0.12) [0.26] |  |
| „dodatnia gamma” (VIX/VIX3M wczoraj < 0.85) → kontynuacja w 15–16 | 158 | 47.5% (baza 50.0%) | 48.1% | 46.8% | -0.64 (-0.34/-0.56) [-0.58] |  |
| duży ruch do 15:00 (górne 25%) → kontynuacja 15–16 (LETF rebalans) | 153 | 47.7% (baza 50.0%) | 46.1% | 49.4% | -0.57 (-0.69/-0.11) [-0.54] |  |

## B3 Azja → Londyn

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| wąska Azja (dolne 30%) → zasięg Londynu > mediany | 163 | 20.9% (baza 50.1%) | 16.1% | 25.6% | -7.46 (-6.13/-4.43) [-10.68] | ✓ |
| baza: Londyn wybija high lub low Azji | 579 | 82.4% | 84.8% | 80.0% | stat |  |
| [mech.] wąska Azja → Londyn wybija high/low Azji | 163 | 95.7% (baza 82.4%) | 95.1% | 96.3% | stat, z=4.46 |  |
| [mech.] Azja rosła → Londyn wybija high Azji | 306 | 69.0% (baza 49.0%) | 66.7% | 71.2% | stat, z=6.96 |  |
| kierunek Londynu = kierunek Azji | 578 | 51.7% (baza 50.0%) | 51.6% | 51.9% | 0.83 (0.53/0.65) [0.8] |  |
| Azja zamknięta w górnych 20% zakresu → Londyn rośnie | 169 | 55.6% (baza 50.0%) | 53.6% | 57.6% | 1.46 (0.65/1.41) [1.41] |  |

## B4 dni makro → zasięg sesji

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| dzień FOMC → zasięg NY AM > mediany 40 dni | 19 | 15.8% (baza 49.1%) | 22.2% | 10.0% | stat, z=-2.91 |  |
| dzień NFP → zasięg NY AM > mediany 40 dni | 26 | 69.2% (baza 49.1%) | 69.2% | 69.2% | stat, z=2.05 |  |
| dzień NFP → średni zasięg NY AM / mediana (×) | 26 | 131.5% | 138.7% | 124.3% | stat |  |
| dzień FOMC → średni zasięg NY AM / mediana (×) | 19 | 81.8% | 85.8% | 78.2% | stat |  |
| dzień FOMC → zasięg NY PM > mediany 40 dni | 19 | 84.2% (baza 48.1%) | 88.9% | 80.0% | stat, z=3.15 |  |
| dzień NFP → zasięg NY PM > mediany 40 dni | 25 | 64.0% (baza 48.1%) | 66.7% | 61.5% | stat, z=1.59 |  |
| dzień NFP → średni zasięg NY PM / mediana (×) | 25 | 135.3% | 120.1% | 149.3% | stat |  |
| dzień FOMC → średni zasięg NY PM / mediana (×) | 19 | 242.6% | 261.2% | 226.0% | stat |  |

## B5 Londyn → NY AM

| hipoteza | n | wynik | 1. połowa | 2. połowa | z (z1/z2) [z_NW] | ✓ |
|---|---|---|---|---|---|---|
| mocny Londyn (górne 30%) → NY AM w tę samą stronę | 177 | 49.7% (baza 50.0%) | 45.5% | 53.9% | -0.08 (-0.85/0.74) [-0.08] |  |
| wszystkie dni: Londyn → NY AM w tę samą stronę | 588 | 50.0% (baza 50.0%) | 49.7% | 50.3% | 0.0 (-0.12/0.12) [0.0] |  |
