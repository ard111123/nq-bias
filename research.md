# Badanie edge NQ — 2026-12-23T07:10 UTC

2291 sesji, 2024-08-05 → 2026-12-23. Test poza próbką od 2026-04-06.

## Najmocniejsze stabilne cechy — kierunek sesji

| sesja | cecha | wartość | P(wzrost) nauka | P(wzrost) test | baza | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|

## Najmocniejsze stabilne cechy — która strona zebrana pierwsza (P = high)

| sesja | cecha | wartość | P(high) nauka | P(high) test | oczekiwane z odległości | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|
| wszystkie | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 91% | 91% | 84% | 280/115 | 3.44/2.43 |
| Londyn | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 96% | 96% | 86% | 91/27 | 2.8/1.94 |
| NY PM | otwarcie w zakresie poprzedniej sesji | środek | 29% | 27% | 50% | 38/11 | -2.62/-1.68 |
| Azja | otwarcie w zakresie poprzedniej sesji | dolna 1/3 | 4% | 7% | 16% | 66/29 | -2.65/-1.66 |

## Modele walk-forward (trafność poza próbką)

- **up|logit|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.1%): pewność ≥0.00: 53.8% vs 53.1% (n=1389), pewność ≥0.03: 53.4% vs 53.9% (n=1129), pewność ≥0.05: 53.8% vs 54.4% (n=962), pewność ≥0.08: 54.8% vs 56.0% (n=761), pewność ≥0.10: 55.0% vs 57.6% (n=611), pewność ≥0.15: 59.5% vs 59.2% (n=338)
- **up|logit|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.1%): pewność ≥0.00: 52.8% vs 53.1% (n=1389), pewność ≥0.03: 53.8% vs 53.6% (n=1129), pewność ≥0.05: 53.3% vs 54.1% (n=977), pewność ≥0.08: 53.9% vs 56.2% (n=747), pewność ≥0.10: 54.8% vs 56.9% (n=622), pewność ≥0.15: 57.1% vs 57.4% (n=343)
- **up|gbm|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.1%): pewność ≥0.00: 51.0% vs 53.1% (n=1389), pewność ≥0.03: 51.2% vs 53.5% (n=1057), pewność ≥0.05: 51.8% vs 53.1% (n=844), pewność ≥0.08: 52.8% vs 54.7% (n=578), pewność ≥0.10: 54.5% vs 56.9% (n=413), pewność ≥0.15: 54.4% vs 60.1% (n=158)
- **up|gbm|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.1%): pewność ≥0.00: 50.7% vs 53.1% (n=1389), pewność ≥0.03: 51.2% vs 53.3% (n=1046), pewność ≥0.05: 50.4% vs 54.1% (n=833), pewność ≥0.08: 50.5% vs 54.7% (n=576), pewność ≥0.10: 50.8% vs 57.7% (n=421), pewność ≥0.15: 48.4% vs 56.6% (n=159)
- **first|logit|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.4%): pewność ≥0.00: 81.9% vs 82.4% (n=580), pewność ≥0.03: 83.0% vs 83.2% (n=552), pewność ≥0.05: 84.0% vs 84.8% (n=533), pewność ≥0.08: 85.1% vs 85.9% (n=511), pewność ≥0.10: 85.8% vs 86.8% (n=499), pewność ≥0.15: 88.1% vs 88.1% (n=455)
- **first|gbm|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.4%): pewność ≥0.00: 82.2% vs 82.4% (n=580), pewność ≥0.03: 82.8% vs 84.0% (n=557), pewność ≥0.05: 83.4% vs 85.1% (n=549), pewność ≥0.08: 84.6% vs 85.1% (n=531), pewność ≥0.10: 85.5% vs 85.5% (n=516), pewność ≥0.15: 87.1% vs 87.1% (n=488)
- **exp|logit|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 53.2%): pewność ≥0.00: 65.7% vs 53.2% (n=1389), pewność ≥0.03: 67.0% vs 52.9% (n=1273), pewność ≥0.05: 67.8% vs 52.4% (n=1200), pewność ≥0.08: 70.0% vs 52.4% (n=1098), pewność ≥0.10: 71.2% vs 52.1% (n=1025), pewność ≥0.15: 72.7% vs 52.0% (n=846)
- **exp|gbm|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 53.2%): pewność ≥0.00: 66.3% vs 53.2% (n=1389), pewność ≥0.03: 67.5% vs 52.8% (n=1287), pewność ≥0.05: 68.6% vs 52.3% (n=1214), pewność ≥0.08: 69.7% vs 52.7% (n=1104), pewność ≥0.10: 70.9% vs 52.6% (n=1015), pewność ≥0.15: 72.9% vs 52.8% (n=853)
- **brk_hi|logit|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.4%): pewność ≥0.00: 72.8% vs 52.4% (n=813), pewność ≥0.03: 74.7% vs 52.6% (n=764), pewność ≥0.05: 75.6% vs 53.2% (n=727), pewność ≥0.08: 77.6% vs 53.3% (n=670), pewność ≥0.10: 78.6% vs 53.6% (n=632), pewność ≥0.15: 81.5% vs 54.3% (n=534)
- **brk_hi|gbm|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.4%): pewność ≥0.00: 73.1% vs 52.4% (n=813), pewność ≥0.03: 75.5% vs 52.4% (n=759), pewność ≥0.05: 76.5% vs 52.8% (n=723), pewność ≥0.08: 78.5% vs 53.4% (n=669), pewność ≥0.10: 79.2% vs 53.2% (n=643), pewność ≥0.15: 80.6% vs 54.7% (n=572)
- **brk_lo|logit|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.8%): pewność ≥0.00: 72.7% vs 60.8% (n=813), pewność ≥0.03: 74.2% vs 61.9% (n=762), pewność ≥0.05: 74.6% vs 62.6% (n=728), pewność ≥0.08: 75.9% vs 62.8% (n=677), pewność ≥0.10: 76.1% vs 63.3% (n=640), pewność ≥0.15: 79.3% vs 65.1% (n=547)
- **brk_lo|gbm|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.8%): pewność ≥0.00: 73.7% vs 60.8% (n=813), pewność ≥0.03: 74.4% vs 61.1% (n=784), pewność ≥0.05: 74.8% vs 61.3% (n=757), pewność ≥0.08: 76.4% vs 61.9% (n=713), pewność ≥0.10: 76.5% vs 61.7% (n=689), pewność ≥0.15: 77.8% vs 61.8% (n=613)
- **średni wynik grania z biasem (punkty NQ na sesję, bez kosztów)**: pewność ≥0.00: +4.4 pkt (wygrana śr. 88.3, strata śr. -93.6, n=1389), pewność ≥0.05: +5.0 pkt (wygrana śr. 89.2, strata śr. -93.2, n=962), pewność ≥0.10: +6.1 pkt (wygrana śr. 88.1, strata śr. -94.1, n=611), pewność ≥0.15: +7.9 pkt (wygrana śr. 85.9, strata śr. -106.5, n=338)
- **obecny silnik**: pewność ≥0.00: 51.0% (n=2138), pewność ≥0.03: 51.8% (n=1578), pewność ≥0.05: 52.8% (n=1234), pewność ≥0.08: 52.5% (n=811), pewność ≥0.10: 52.3% (n=583), pewność ≥0.15: 56.4% (n=220)
