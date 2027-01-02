# Badanie edge NQ — 2027-01-02T08:11 UTC

2288 sesji, 2024-08-12 → 2026-12-31. Test poza próbką od 2026-04-13.

## Najmocniejsze stabilne cechy — kierunek sesji

| sesja | cecha | wartość | P(wzrost) nauka | P(wzrost) test | baza | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|

## Najmocniejsze stabilne cechy — która strona zebrana pierwsza (P = high)

| sesja | cecha | wartość | P(high) nauka | P(high) test | oczekiwane z odległości | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|
| wszystkie | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 92% | 90% | 84% | 283/116 | 3.55/2.17 |
| Londyn | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 96% | 96% | 86% | 92/28 | 2.85/1.97 |
| NY PM | otwarcie w zakresie poprzedniej sesji | środek | 29% | 27% | 50% | 38/11 | -2.62/-1.68 |
| Azja | otwarcie w zakresie poprzedniej sesji | dolna 1/3 | 4% | 7% | 16% | 67/28 | -2.65/-1.65 |
| wszystkie | sweep poprzedniej sesji | P wybiła high i utrzymała | 71% | 67% | 64% | 192/84 | 2.51/1.57 |

## Modele walk-forward (trafność poza próbką)

- **up|logit|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.7%): pewność ≥0.00: 53.0% vs 52.7% (n=1386), pewność ≥0.03: 52.8% vs 53.5% (n=1151), pewność ≥0.05: 53.7% vs 54.0% (n=994), pewność ≥0.08: 54.4% vs 56.7% (n=753), pewność ≥0.10: 54.8% vs 56.6% (n=615), pewność ≥0.15: 57.3% vs 57.3% (n=356)
- **up|logit|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.7%): pewność ≥0.00: 52.7% vs 52.7% (n=1386), pewność ≥0.03: 52.7% vs 53.1% (n=1135), pewność ≥0.05: 52.9% vs 53.9% (n=981), pewność ≥0.08: 53.6% vs 55.9% (n=753), pewność ≥0.10: 54.5% vs 56.1% (n=615), pewność ≥0.15: 56.0% vs 56.3% (n=341)
- **up|gbm|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.7%): pewność ≥0.00: 49.7% vs 52.7% (n=1386), pewność ≥0.03: 51.5% vs 54.9% (n=1047), pewność ≥0.05: 51.5% vs 54.8% (n=838), pewność ≥0.08: 52.7% vs 57.1% (n=571), pewność ≥0.10: 51.1% vs 58.4% (n=421), pewność ≥0.15: 53.1% vs 59.9% (n=147)
- **up|gbm|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.7%): pewność ≥0.00: 51.8% vs 52.7% (n=1386), pewność ≥0.03: 50.5% vs 52.6% (n=1029), pewność ≥0.05: 51.5% vs 53.6% (n=808), pewność ≥0.08: 50.8% vs 54.9% (n=559), pewność ≥0.10: 51.0% vs 54.9% (n=390), pewność ≥0.15: 47.2% vs 55.3% (n=161)
- **first|logit|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.5%): pewność ≥0.00: 81.3% vs 82.5% (n=583), pewność ≥0.03: 82.6% vs 83.7% (n=557), pewność ≥0.05: 84.0% vs 84.5% (n=537), pewność ≥0.08: 85.2% vs 85.6% (n=515), pewność ≥0.10: 85.9% vs 86.8% (n=498), pewność ≥0.15: 87.8% vs 88.1% (n=461)
- **first|gbm|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.5%): pewność ≥0.00: 81.7% vs 82.5% (n=583), pewność ≥0.03: 83.1% vs 83.8% (n=561), pewność ≥0.05: 83.8% vs 84.1% (n=548), pewność ≥0.08: 84.6% vs 84.8% (n=533), pewność ≥0.10: 85.3% vs 85.5% (n=523), pewność ≥0.15: 86.8% vs 87.0% (n=493)
- **exp|logit|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 54.2%): pewność ≥0.00: 67.3% vs 54.2% (n=1314), pewność ≥0.03: 68.8% vs 54.7% (n=1198), pewność ≥0.05: 69.5% vs 54.8% (n=1142), pewność ≥0.08: 71.1% vs 55.1% (n=1037), pewność ≥0.10: 72.7% vs 56.3% (n=956), pewność ≥0.15: 74.8% vs 56.9% (n=792)
- **exp|gbm|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 54.2%): pewność ≥0.00: 66.5% vs 54.2% (n=1314), pewność ≥0.03: 68.1% vs 54.1% (n=1177), pewność ≥0.05: 69.5% vs 54.2% (n=1115), pewność ≥0.08: 71.1% vs 54.8% (n=993), pewność ≥0.10: 72.2% vs 55.1% (n=931), pewność ≥0.15: 74.4% vs 57.6% (n=759)
- **brk_hi|logit|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.4%): pewność ≥0.00: 72.5% vs 52.4% (n=813), pewność ≥0.03: 74.9% vs 53.5% (n=765), pewność ≥0.05: 75.6% vs 53.6% (n=730), pewność ≥0.08: 77.0% vs 52.8% (n=673), pewność ≥0.10: 78.5% vs 53.1% (n=642), pewność ≥0.15: 81.0% vs 54.0% (n=541)
- **brk_hi|gbm|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.4%): pewność ≥0.00: 72.9% vs 52.4% (n=813), pewność ≥0.03: 74.5% vs 52.7% (n=765), pewność ≥0.05: 76.3% vs 53.3% (n=730), pewność ≥0.08: 77.4% vs 53.5% (n=690), pewność ≥0.10: 78.8% vs 53.5% (n=651), pewność ≥0.15: 80.6% vs 53.6% (n=588)
- **brk_lo|logit|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.6%): pewność ≥0.00: 72.9% vs 60.6% (n=813), pewność ≥0.03: 73.6% vs 61.5% (n=769), pewność ≥0.05: 74.2% vs 62.2% (n=738), pewność ≥0.08: 75.5% vs 62.6% (n=687), pewność ≥0.10: 76.6% vs 63.4% (n=640), pewność ≥0.15: 79.9% vs 65.2% (n=557)
- **brk_lo|gbm|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.6%): pewność ≥0.00: 74.1% vs 60.6% (n=813), pewność ≥0.03: 74.7% vs 60.9% (n=782), pewność ≥0.05: 75.2% vs 60.9% (n=759), pewność ≥0.08: 76.1% vs 61.2% (n=717), pewność ≥0.10: 77.0% vs 61.5% (n=691), pewność ≥0.15: 78.4% vs 61.7% (n=616)
- **średni wynik grania z biasem (punkty NQ na sesję, bez kosztów)**: pewność ≥0.00: +1.8 pkt (wygrana śr. 88.2, strata śr. -95.1, n=1386), pewność ≥0.05: +3.7 pkt (wygrana śr. 87.9, strata śr. -94.0, n=994), pewność ≥0.10: +5.2 pkt (wygrana śr. 88.6, strata śr. -95.9, n=615), pewność ≥0.15: +0.2 pkt (wygrana śr. 80.8, strata śr. -108.0, n=356)
- **obecny silnik**: pewność ≥0.00: 50.1% (n=2134), pewność ≥0.03: 51.6% (n=1575), pewność ≥0.05: 52.6% (n=1194), pewność ≥0.08: 52.2% (n=760), pewność ≥0.10: 52.0% (n=554), pewność ≥0.15: 55.8% (n=217)
