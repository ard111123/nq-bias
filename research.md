# Badanie edge NQ — 2026-12-23T08:45 UTC

2300 sesji, 2024-08-05 → 2026-12-23. Test poza próbką od 2026-04-08.

## Najmocniejsze stabilne cechy — kierunek sesji

| sesja | cecha | wartość | P(wzrost) nauka | P(wzrost) test | baza | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|

## Najmocniejsze stabilne cechy — która strona zebrana pierwsza (P = high)

| sesja | cecha | wartość | P(high) nauka | P(high) test | oczekiwane z odległości | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|
| wszystkie | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 92% | 92% | 84% | 282/110 | 3.51/2.42 |
| Londyn | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 96% | 96% | 86% | 92/26 | 2.85/1.85 |
| Azja | otwarcie w zakresie poprzedniej sesji | dolna 1/3 | 4% | 7% | 16% | 67/29 | -2.65/-1.83 |
| NY PM | otwarcie w zakresie poprzedniej sesji | środek | 29% | 25% | 50% | 38/12 | -2.62/-1.81 |

## Modele walk-forward (trafność poza próbką)

- **up|logit|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.8%): pewność ≥0.00: 53.6% vs 52.8% (n=1394), pewność ≥0.03: 53.1% vs 53.6% (n=1141), pewność ≥0.05: 53.4% vs 54.8% (n=966), pewność ≥0.08: 54.0% vs 56.2% (n=763), pewność ≥0.10: 54.7% vs 56.7% (n=612), pewność ≥0.15: 58.0% vs 59.8% (n=338)
- **up|logit|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.8%): pewność ≥0.00: 53.1% vs 52.8% (n=1394), pewność ≥0.03: 53.5% vs 53.6% (n=1138), pewność ≥0.05: 52.8% vs 54.0% (n=974), pewność ≥0.08: 53.6% vs 55.6% (n=752), pewność ≥0.10: 54.1% vs 56.5% (n=619), pewność ≥0.15: 56.0% vs 58.4% (n=339)
- **up|gbm|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.8%): pewność ≥0.00: 50.4% vs 52.8% (n=1394), pewność ≥0.03: 50.9% vs 54.0% (n=1045), pewność ≥0.05: 52.1% vs 53.9% (n=852), pewność ≥0.08: 54.2% vs 56.2% (n=585), pewność ≥0.10: 53.1% vs 57.2% (n=418), pewność ≥0.15: 52.8% vs 59.5% (n=163)
- **up|gbm|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 52.8%): pewność ≥0.00: 50.0% vs 52.8% (n=1394), pewność ≥0.03: 49.9% vs 53.6% (n=1037), pewność ≥0.05: 49.9% vs 53.5% (n=830), pewność ≥0.08: 49.5% vs 54.6% (n=566), pewność ≥0.10: 50.4% vs 57.0% (n=407), pewność ≥0.15: 47.9% vs 52.7% (n=169)
- **first|logit|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.8%): pewność ≥0.00: 81.9% vs 82.8% (n=576), pewność ≥0.03: 82.9% vs 83.5% (n=545), pewność ≥0.05: 84.4% vs 84.8% (n=525), pewność ≥0.08: 85.6% vs 85.4% (n=506), pewność ≥0.10: 86.4% vs 86.4% (n=492), pewność ≥0.15: 88.6% vs 88.9% (n=449)
- **first|gbm|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.8%): pewność ≥0.00: 80.7% vs 82.8% (n=576), pewność ≥0.03: 82.8% vs 83.9% (n=554), pewność ≥0.05: 84.4% vs 84.6% (n=538), pewność ≥0.08: 85.0% vs 85.4% (n=521), pewność ≥0.10: 86.2% vs 85.9% (n=502), pewność ≥0.15: 87.3% vs 87.1% (n=481)
- **exp|logit|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 54.2%): pewność ≥0.00: 66.6% vs 54.2% (n=1322), pewność ≥0.03: 67.8% vs 54.0% (n=1203), pewność ≥0.05: 68.6% vs 54.1% (n=1135), pewność ≥0.08: 70.4% vs 54.6% (n=1027), pewność ≥0.10: 71.2% vs 55.1% (n=948), pewność ≥0.15: 73.4% vs 55.8% (n=787)
- **exp|gbm|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 54.2%): pewność ≥0.00: 66.7% vs 54.2% (n=1322), pewność ≥0.03: 68.7% vs 54.1% (n=1190), pewność ≥0.05: 69.3% vs 54.2% (n=1109), pewność ≥0.08: 70.8% vs 55.1% (n=1003), pewność ≥0.10: 71.7% vs 55.5% (n=934), pewność ≥0.15: 73.8% vs 57.8% (n=737)
- **brk_hi|logit|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.7%): pewność ≥0.00: 73.1% vs 52.7% (n=810), pewność ≥0.03: 74.8% vs 53.1% (n=755), pewność ≥0.05: 75.8% vs 53.7% (n=723), pewność ≥0.08: 77.3% vs 53.2% (n=664), pewność ≥0.10: 77.9% vs 53.5% (n=624), pewność ≥0.15: 80.4% vs 54.2% (n=535)
- **brk_hi|gbm|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.7%): pewność ≥0.00: 73.2% vs 52.7% (n=810), pewność ≥0.03: 75.0% vs 52.7% (n=753), pewność ≥0.05: 76.1% vs 53.2% (n=724), pewność ≥0.08: 77.8% vs 53.3% (n=677), pewność ≥0.10: 79.2% vs 53.4% (n=648), pewność ≥0.15: 80.5% vs 54.0% (n=570)
- **brk_lo|logit|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.6%): pewność ≥0.00: 72.2% vs 60.6% (n=810), pewność ≥0.03: 74.6% vs 61.9% (n=756), pewność ≥0.05: 75.1% vs 62.2% (n=720), pewność ≥0.08: 76.1% vs 62.9% (n=674), pewność ≥0.10: 76.2% vs 63.3% (n=640), pewność ≥0.15: 79.7% vs 65.5% (n=537)
- **brk_lo|gbm|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.6%): pewność ≥0.00: 74.1% vs 60.6% (n=810), pewność ≥0.03: 75.1% vs 60.9% (n=772), pewność ≥0.05: 75.8% vs 61.5% (n=751), pewność ≥0.08: 76.7% vs 61.4% (n=709), pewność ≥0.10: 77.5% vs 61.9% (n=675), pewność ≥0.15: 78.3% vs 61.7% (n=595)
- **średni wynik grania z biasem (punkty NQ na sesję, bez kosztów)**: pewność ≥0.00: +4.0 pkt (wygrana śr. 88.6, strata śr. -93.3, n=1394), pewność ≥0.05: +4.7 pkt (wygrana śr. 89.2, strata śr. -91.8, n=966), pewność ≥0.10: +5.4 pkt (wygrana śr. 87.3, strata śr. -93.6, n=612), pewność ≥0.15: +5.6 pkt (wygrana śr. 82.3, strata śr. -100.1, n=338)
- **obecny silnik**: pewność ≥0.00: 51.1% (n=2137), pewność ≥0.03: 51.9% (n=1577), pewność ≥0.05: 52.9% (n=1234), pewność ≥0.08: 52.6% (n=811), pewność ≥0.10: 52.5% (n=583), pewność ≥0.15: 56.6% (n=221)
