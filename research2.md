# Badanie edge v2 — hipotezy z literatury

_2026-12-23T08:46:03 UTC_ · zaliczona = |z|≥3 i ten sam kierunek z |z|≥1.5 w obu połowach historii


## kalendarz

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| dzień przed świętem (sesja przed przerwą) | 329 | 57.5% (baza 54.7%) | 51.2% | 63.6% | 1.01 |  |
| dzień tygodnia: pon | 1756 | 56.1% (baza 54.7%) | 55.4% | 56.8% | 1.18 |  |
| dzień tygodnia: wt | 1910 | 53.3% (baza 54.7%) | 51.1% | 55.6% | -1.16 |  |
| dzień tygodnia: śr | 1908 | 57.6% (baza 54.7%) | 57.6% | 57.6% | 2.52 |  |
| dzień tygodnia: czw | 1873 | 53.5% (baza 54.7%) | 53.1% | 53.9% | -0.96 |  |
| dzień tygodnia: pt | 1863 | 52.9% (baza 54.7%) | 52.4% | 53.4% | -1.46 |  |
| okno Santa (5 ostatnich sesji XII + 2 pierwsze I) | 257 | 52.1% (baza 54.7%) | 56.2% | 48.1% | -0.79 |  |
| 22 grudnia | 25 | za mało danych | | | | |
| 23 grudnia | 26 | za mało danych | | | | |
| 24 grudnia | 21 | za mało danych | | | | |
| 26 grudnia | 21 | za mało danych | | | | |
| przełom miesiąca (ostatnia + 3 pierwsze sesje) | 1776 | 56.1% (baza 54.7%) | 56.3% | 55.9% | 1.14 |  |
| środek miesiąca (pozostałe) | 7534 | 54.3% (baza 54.7%) | 53.2% | 55.4% | -0.58 |  |
| dzień wygaśnięcia opcji (3. piątek) | 435 | 45.5% (baza 54.7%) | 46.5% | 44.5% | -3.71 | ✓ |
| tydzień po wygaśnięciu opcji | 2171 | 54.0% (baza 54.7%) | 51.4% | 56.6% | -0.6 |  |

## po dużym ruchu

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| dzień po spadku > 2.5% | 518 | 56.2% (baza 54.7%) | 56.8% | 55.6% | 0.69 |  |
| dzień po wzroście > 2.5% | 477 | 53.7% (baza 54.7%) | 55.9% | 51.5% | -0.44 |  |
| dzień po 3 spadkach z rzędu | 830 | 58.4% (baza 54.7%) | 56.1% | 60.7% | 2.13 |  |

## zasięg

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| prognoza zasięgu dnia: średnia 22 dni (naiwnie) | 2714 | R² 0.459 · trafność duży/mały 0.679 | | | | |
| prognoza zasięgu dnia: HAR (1/5/22 dni) | 2714 | R² 0.582 · trafność duży/mały 0.703 | | | | |
| prognoza zasięgu dnia: HAR + VIX | 2714 | R² 0.592 · trafność duży/mały 0.712 | | | | |

## intraday momentum

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| ruch wczoraj 16:00→10:00 przewiduje kierunek ostatniej godziny (15–16) | 582 | 50.7% (baza 50.0%) | 51.2% | 50.2% | 0.33 |  |
| ruch wczoraj 16:00→10:00 przewiduje kierunek reszty dnia (10–16) | 582 | 51.0% (baza 50.0%) | 50.2% | 51.9% | 0.5 |  |
| godzina 14–15 przewiduje ostatnią godzinę 15–16 | 582 | 47.6% (baza 50.0%) | 47.1% | 48.1% | -1.16 |  |
| jak wyżej, tylko dni z dużym ruchem do 10:00 (górne 30%) → ostatnia godzina | 181 | 48.1% (baza 50.0%) | 46.7% | 49.5% | -0.52 |  |

## noise area

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| o 11:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 241 | 48.5% (baza 50.0%) | 56.7% | 40.5% | -0.45 |  |
| o 11:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 331 | 53.2% (baza 50.0%) | 55.1% | 51.2% | 1.1 |  |
| o 12:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 244 | 48.8% (baza 50.0%) | 57.4% | 40.2% | -0.36 |  |
| o 12:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 328 | 44.8% (baza 50.0%) | 49.4% | 40.2% | -1.85 |  |
| o 13:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 234 | 50.0% (baza 50.0%) | 51.3% | 48.7% | 0.0 |  |
| o 13:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 338 | 52.4% (baza 50.0%) | 53.2% | 51.5% | 0.87 |  |
| o 14:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 229 | 45.9% (baza 50.0%) | 47.4% | 44.4% | -1.22 |  |
| o 14:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 343 | 44.6% (baza 50.0%) | 43.9% | 45.4% | -2.0 |  |

## noc

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| noc (16:00→8:00) rośnie | 571 | 55.9% (baza 50.0%) | 58.2% | 53.5% | 2.79 |  |
| po spadku w ostatniej godzinie wczoraj noc rośnie | 285 | 59.7% (baza 50.0%) | 57.8% | 61.5% | 3.05 |  |
| po wzroście w ostatniej godzinie wczoraj noc rośnie | 286 | 52.1% (baza 50.0%) | 57.3% | 46.9% | 0.71 |  |
| otwarcie Europy 3:00→8:00 rośnie | 575 | 54.1% (baza 50.0%) | 55.8% | 52.4% | 1.96 |  |
| kierunek 3:00→8:00 (Londyn) = kierunek NY 10:00→16:00 | 575 | 51.0% (baza 50.0%) | 48.8% | 53.1% | 0.43 |  |

## luka

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| luka (wczoraj 16:00 → dziś 9:00) mała <0.15 ATR domknięta do 16:00 | 160 | 88.1% (baza 50.0%) | 87.5% | 88.7% |  |  |
| luka (wczoraj 16:00 → dziś 9:00) średnia 0.15–0.4 ATR domknięta do 16:00 | 163 | 63.2% (baza 50.0%) | 64.2% | 62.2% |  |  |
| luka (wczoraj 16:00 → dziś 9:00) duża >0.4 ATR domknięta do 16:00 | 249 | 34.1% (baza 50.0%) | 39.5% | 28.8% |  |  |

## VIX

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| VIX > VIX3M (strach) wczoraj → dzisiejszy zasięg NY powyżej mediany | 53 | 84.9% (baza 49.6%) | 84.6% | 85.2% | 4.44 | ✓ |
| VIX/VIX3M < 0.85 (spokój) wczoraj → zasięg NY poniżej mediany | 158 | 67.7% (baza 50.4%) | 68.3% | 67.1% | 3.3 | ✓ |
| VIX > VIX3M wczoraj → NY rośnie (10→16) | 57 | 50.9% (baza 50.0%) | 50.0% | 51.7% | 0.13 |  |

## intraday momentum

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| mocny ruch 9:00→11:00 (górne 25%) → reszta dnia w tę stronę | 151 | 55.6% (baza 50.0%) | 58.7% | 52.6% | 1.34 |  |
