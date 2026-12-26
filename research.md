# Badanie edge NQ — 2026-12-26T08:09 UTC

2290 sesji, 2024-08-06 → 2026-12-24. Test poza próbką od 2026-04-07.

## Najmocniejsze stabilne cechy — kierunek sesji

| sesja | cecha | wartość | P(wzrost) nauka | P(wzrost) test | baza | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|

## Najmocniejsze stabilne cechy — która strona zebrana pierwsza (P = high)

| sesja | cecha | wartość | P(high) nauka | P(high) test | oczekiwane z odległości | n nauka/test | z nauka/test |
|---|---|---|---|---|---|---|---|
| wszystkie | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 91% | 91% | 84% | 280/114 | 3.45/2.37 |
| Londyn | otwarcie w zakresie poprzedniej sesji | górna 1/3 | 96% | 96% | 86% | 92/26 | 2.85/1.85 |
| NY PM | otwarcie w zakresie poprzedniej sesji | środek | 29% | 27% | 50% | 38/11 | -2.62/-1.68 |
| Azja | otwarcie w zakresie poprzedniej sesji | dolna 1/3 | 4% | 7% | 16% | 67/28 | -2.65/-1.65 |

## Modele walk-forward (trafność poza próbką)

- **up|logit|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.0%): pewność ≥0.00: 54.3% vs 53.0% (n=1388), pewność ≥0.03: 52.8% vs 53.9% (n=1128), pewność ≥0.05: 53.8% vs 54.9% (n=967), pewność ≥0.08: 55.0% vs 56.1% (n=756), pewność ≥0.10: 55.0% vs 56.7% (n=614), pewność ≥0.15: 57.5% vs 58.1% (n=348)
- **up|logit|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.0%): pewność ≥0.00: 53.5% vs 53.0% (n=1388), pewność ≥0.03: 53.7% vs 54.0% (n=1131), pewność ≥0.05: 53.3% vs 54.2% (n=964), pewność ≥0.08: 54.3% vs 55.9% (n=744), pewność ≥0.10: 54.4% vs 56.8% (n=625), pewność ≥0.15: 57.1% vs 57.4% (n=345)
- **up|gbm|same cechy** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.0%): pewność ≥0.00: 50.1% vs 53.0% (n=1388), pewność ≥0.03: 50.6% vs 54.6% (n=1049), pewność ≥0.05: 52.2% vs 54.5% (n=855), pewność ≥0.08: 53.0% vs 55.4% (n=572), pewność ≥0.10: 54.5% vs 57.0% (n=426), pewność ≥0.15: 51.3% vs 59.0% (n=156)
- **up|gbm|z silnikiem** — kierunek sesji (zamknięcie > otwarcie) (punkt odniesienia: 53.0%): pewność ≥0.00: 50.2% vs 53.0% (n=1388), pewność ≥0.03: 50.2% vs 53.7% (n=1059), pewność ≥0.05: 50.6% vs 53.8% (n=859), pewność ≥0.08: 48.5% vs 55.5% (n=557), pewność ≥0.10: 47.6% vs 57.3% (n=403), pewność ≥0.15: 51.9% vs 57.0% (n=156)
- **first|logit|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.4%): pewność ≥0.00: 81.7% vs 82.4% (n=579), pewność ≥0.03: 82.9% vs 83.3% (n=551), pewność ≥0.05: 84.0% vs 84.6% (n=533), pewność ≥0.08: 85.1% vs 85.7% (n=510), pewność ≥0.10: 85.9% vs 86.9% (n=497), pewność ≥0.15: 88.0% vs 88.2% (n=457)
- **first|gbm|same cechy** — która strona poprzedniej sesji zebrana pierwsza (punkt odniesienia: 82.4%): pewność ≥0.00: 81.2% vs 82.4% (n=579), pewność ≥0.03: 82.4% vs 83.7% (n=558), pewność ≥0.05: 83.3% vs 84.4% (n=545), pewność ≥0.08: 84.3% vs 84.5% (n=530), pewność ≥0.10: 85.6% vs 85.8% (n=515), pewność ≥0.15: 87.1% vs 87.3% (n=488)
- **exp|logit|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 54.4%): pewność ≥0.00: 66.9% vs 54.4% (n=1316), pewność ≥0.03: 68.4% vs 54.6% (n=1204), pewność ≥0.05: 69.2% vs 54.9% (n=1144), pewność ≥0.08: 70.6% vs 55.3% (n=1030), pewność ≥0.10: 71.6% vs 56.1% (n=954), pewność ≥0.15: 73.9% vs 57.5% (n=778)
- **exp|gbm|same cechy** — duży zasięg sesji (powyżej mediany tej sesji) (punkt odniesienia: 54.4%): pewność ≥0.00: 67.3% vs 54.4% (n=1316), pewność ≥0.03: 68.8% vs 54.1% (n=1180), pewność ≥0.05: 69.8% vs 54.3% (n=1106), pewność ≥0.08: 71.5% vs 54.9% (n=1004), pewność ≥0.10: 72.1% vs 54.9% (n=936), pewność ≥0.15: 74.3% vs 57.9% (n=750)
- **brk_hi|logit|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.4%): pewność ≥0.00: 72.6% vs 52.4% (n=813), pewność ≥0.03: 74.7% vs 52.6% (n=764), pewność ≥0.05: 75.6% vs 53.1% (n=731), pewność ≥0.08: 77.6% vs 53.2% (n=669), pewność ≥0.10: 78.5% vs 53.9% (n=631), pewność ≥0.15: 81.2% vs 54.5% (n=536)
- **brk_hi|gbm|same cechy** — sesja wybije high poprzedniej sesji (punkt odniesienia: 52.4%): pewność ≥0.00: 73.6% vs 52.4% (n=813), pewność ≥0.03: 75.0% vs 52.6% (n=768), pewność ≥0.05: 76.6% vs 53.0% (n=730), pewność ≥0.08: 78.2% vs 53.2% (n=673), pewność ≥0.10: 79.3% vs 53.0% (n=639), pewność ≥0.15: 81.3% vs 54.0% (n=572)
- **brk_lo|logit|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.8%): pewność ≥0.00: 72.7% vs 60.8% (n=813), pewność ≥0.03: 74.2% vs 61.8% (n=762), pewność ≥0.05: 74.7% vs 62.4% (n=726), pewność ≥0.08: 75.8% vs 62.7% (n=679), pewność ≥0.10: 76.2% vs 63.3% (n=640), pewność ≥0.15: 79.5% vs 65.2% (n=546)
- **brk_lo|gbm|same cechy** — sesja wybije low poprzedniej sesji (punkt odniesienia: 60.8%): pewność ≥0.00: 74.2% vs 60.8% (n=813), pewność ≥0.03: 74.7% vs 61.4% (n=785), pewność ≥0.05: 75.2% vs 61.3% (n=759), pewność ≥0.08: 76.3% vs 61.8% (n=714), pewność ≥0.10: 77.0% vs 61.7% (n=684), pewność ≥0.15: 77.8% vs 61.8% (n=613)
- **średni wynik grania z biasem (punkty NQ na sesję, bez kosztów)**: pewność ≥0.00: +4.3 pkt (wygrana śr. 87.8, strata śr. -94.7, n=1388), pewność ≥0.05: +6.4 pkt (wygrana śr. 90.7, strata śr. -91.2, n=967), pewność ≥0.10: +5.3 pkt (wygrana śr. 87.5, strata śr. -95.3, n=614), pewność ≥0.15: +3.5 pkt (wygrana śr. 83.5, strata śr. -104.6, n=348)
- **obecny silnik**: pewność ≥0.00: 50.9% (n=2138), pewność ≥0.03: 51.7% (n=1560), pewność ≥0.05: 52.9% (n=1221), pewność ≥0.08: 52.5% (n=800), pewność ≥0.10: 52.4% (n=578), pewność ≥0.15: 56.4% (n=220)
