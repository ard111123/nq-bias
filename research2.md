# Badanie edge v2 — hipotezy z literatury

_2026-12-23T08:09:31 UTC_ · zaliczona = |z|≥3 i ten sam kierunek z |z|≥1.5 w obu połowach historii


## kalendarz

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| dzień przed świętem (sesja przed przerwą) | 329 | 57.5% (baza 54.7%) | 51.2% | 63.6% | 1.01 |  |
| dzień tygodnia: pon | 1756 | 56.1% (baza 54.7%) | 55.4% | 56.8% | 1.2 |  |
| dzień tygodnia: wt | 1910 | 53.3% (baza 54.7%) | 51.1% | 55.6% | -1.16 |  |
| dzień tygodnia: śr | 1908 | 57.6% (baza 54.7%) | 57.6% | 57.6% | 2.52 |  |
| dzień tygodnia: czw | 1873 | 53.5% (baza 54.7%) | 53.1% | 53.9% | -1.02 |  |
| dzień tygodnia: pt | 1863 | 52.9% (baza 54.7%) | 52.4% | 53.4% | -1.51 |  |
| okno Santa (5 ostatnich sesji XII + 2 pierwsze I) | 257 | 52.1% (baza 54.7%) | 56.2% | 48.1% | -0.82 |  |
| 22 grudnia | 25 | za mało danych | | | | |
| 23 grudnia | 26 | za mało danych | | | | |
| 24 grudnia | 21 | za mało danych | | | | |
| 26 grudnia | 21 | za mało danych | | | | |
| przełom miesiąca (ostatnia + 3 pierwsze sesje) | 1776 | 56.1% (baza 54.7%) | 56.3% | 55.9% | 1.19 |  |
| środek miesiąca (pozostałe) | 7534 | 54.3% (baza 54.7%) | 53.2% | 55.4% | -0.58 |  |
| dzień wygaśnięcia opcji (3. piątek) | 435 | 45.5% (baza 54.7%) | 46.5% | 44.5% | -3.84 | ✓ |
| tydzień po wygaśnięciu opcji | 2171 | 54.0% (baza 54.7%) | 51.4% | 56.6% | -0.6 |  |

## po dużym ruchu

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| dzień po spadku > 2.5% | 518 | 56.2% (baza 54.7%) | 56.8% | 55.6% | 0.69 |  |
| dzień po wzroście > 2.5% | 477 | 53.7% (baza 54.7%) | 55.9% | 51.5% | -0.44 |  |
| dzień po 3 spadkach z rzędu | 830 | 58.4% (baza 54.7%) | 56.1% | 60.7% | 2.18 |  |

## zasięg

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| prognoza zasięgu dnia: średnia 22 dni (naiwnie) | 2714 | R² 0.459 · trafność duży/mały 0.752 | | | | |
| prognoza zasięgu dnia: HAR (1/5/22 dni) | 2714 | R² 0.582 · trafność duży/mały 0.775 | | | | |
| prognoza zasięgu dnia: HAR + VIX | 2714 | R² 0.592 · trafność duży/mały 0.777 | | | | |

## intraday momentum

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| ruch wczoraj 16:00→10:00 przewiduje kierunek ostatniej godziny (15–16) | 470 | 51.9% (baza 50.0%) | 52.8% | 51.1% | 0.83 |  |
| ruch wczoraj 16:00→10:00 przewiduje kierunek reszty dnia (10–16) | 470 | 51.3% (baza 50.0%) | 50.2% | 52.3% | 0.55 |  |
| godzina 14–15 przewiduje ostatnią godzinę 15–16 | 470 | 47.7% (baza 50.0%) | 47.2% | 48.1% | -1.01 |  |
| jak wyżej, tylko dni z dużym ruchem do 10:00 (górne 30%) → ostatnia godzina | 146 | 49.3% (baza 50.0%) | 49.3% | 49.3% | -0.17 |  |

## noise area

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| o 11:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 190 | 50.0% (baza 50.0%) | 59.0% | 41.0% | 0.0 |  |
| o 11:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 270 | 54.8% (baza 50.0%) | 59.3% | 50.4% | 1.58 |  |
| o 12:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 200 | 51.5% (baza 50.0%) | 58.0% | 45.0% | 0.42 |  |
| o 12:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 260 | 45.4% (baza 50.0%) | 50.8% | 40.0% | -1.49 |  |
| o 13:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 190 | 52.6% (baza 50.0%) | 53.7% | 51.6% | 0.73 |  |
| o 13:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 270 | 53.0% (baza 50.0%) | 56.3% | 49.6% | 0.97 |  |
| o 14:00 cena poza typowym ruchem od 10:00 → dalej w tę stronę do 16:00 | 180 | 47.2% (baza 50.0%) | 47.8% | 46.7% | -0.75 |  |
| o 14:00 cena W typowym ruchu → kierunek reszty dnia (kontrola) | 280 | 43.6% (baza 50.0%) | 45.0% | 42.1% | -2.15 |  |

## noc

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| noc (16:00→8:00) rośnie | 462 | 55.0% (baza 50.0%) | 58.9% | 51.1% | 2.14 |  |
| po spadku w ostatniej godzinie wczoraj noc rośnie | 225 | 58.7% (baza 50.0%) | 56.2% | 61.1% | 2.6 |  |
| po wzroście w ostatniej godzinie wczoraj noc rośnie | 237 | 51.5% (baza 50.0%) | 59.3% | 43.7% | 0.45 |  |
| otwarcie Europy 3:00→8:00 rośnie | 463 | 54.9% (baza 50.0%) | 56.7% | 53.0% | 2.09 |  |
| kierunek 3:00→8:00 (Londyn) = kierunek NY 10:00→16:00 | 463 | 49.5% (baza 50.0%) | 45.5% | 53.4% | -0.23 |  |

## luka

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| luka (wczoraj 16:00 → dziś 9:00) mała <0.15 ATR domknięta do 16:00 | 143 | 87.4% (baza 50.0%) | 85.9% | 88.9% |  |  |
| luka (wczoraj 16:00 → dziś 9:00) średnia 0.15–0.4 ATR domknięta do 16:00 | 135 | 62.2% (baza 50.0%) | 64.2% | 60.3% |  |  |
| luka (wczoraj 16:00 → dziś 9:00) duża >0.4 ATR domknięta do 16:00 | 182 | 34.1% (baza 50.0%) | 41.8% | 26.4% |  |  |

## VIX

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| VIX > VIX3M (strach) wczoraj → dzisiejszy zasięg NY powyżej mediany | 45 | 77.8% (baza 50.0%) | 81.8% | 73.9% | 3.73 | ✓ |
| VIX/VIX3M < 0.85 (spokój) wczoraj → zasięg NY poniżej mediany | 121 | 66.9% (baza 50.0%) | 70.0% | 63.9% | 3.73 | ✓ |
| VIX > VIX3M wczoraj → NY rośnie (10→16) | 48 | 50.0% (baza 50.0%) | 50.0% | 50.0% | 0.0 |  |

## intraday momentum

| hipoteza | n | wynik | 1. połowa | 2. połowa | z | ✓ |
|---|---|---|---|---|---|---|
| mocny ruch 9:00→11:00 (górne 25%) → reszta dnia w tę stronę | 124 | 57.3% (baza 50.0%) | 59.7% | 54.8% | 1.62 |  |
