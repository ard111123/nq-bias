# Badanie edge NQ — 2026-12-23T06:54 UTC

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

- **up|logit|same cechy**: pewność ≥0.00: 52.8% (n=1394), pewność ≥0.03: 53.1% (n=1103), pewność ≥0.05: 53.9% (n=945), pewność ≥0.08: 54.3% (n=711), pewność ≥0.10: 54.5% (n=565), pewność ≥0.15: 54.7% (n=296)
- **up|logit|z silnikiem**: pewność ≥0.00: 51.9% (n=1394), pewność ≥0.03: 53.5% (n=1118), pewność ≥0.05: 53.1% (n=938), pewność ≥0.08: 53.9% (n=701), pewność ≥0.10: 53.9% (n=575), pewność ≥0.15: 52.6% (n=306)
- **up|gbm|same cechy**: pewność ≥0.00: 50.9% (n=1394), pewność ≥0.03: 50.4% (n=1082), pewność ≥0.05: 50.5% (n=861), pewność ≥0.08: 51.8% (n=556), pewność ≥0.10: 52.7% (n=412), pewność ≥0.15: 51.1% (n=178)
- **up|gbm|z silnikiem**: pewność ≥0.00: 49.1% (n=1394), pewność ≥0.03: 49.3% (n=1062), pewność ≥0.05: 50.1% (n=867), pewność ≥0.08: 49.5% (n=586), pewność ≥0.10: 49.4% (n=427), pewność ≥0.15: 49.1% (n=161)
- **first|logit|same cechy** (punkt odniesienia — bliższa strona: 82.8%): pewność ≥0.00: 81.9% vs 82.8% (n=576), pewność ≥0.03: 83.6% vs 83.8% (n=543), pewność ≥0.05: 84.3% vs 84.9% (n=529), pewność ≥0.08: 85.8% vs 86.0% (n=507), pewność ≥0.10: 86.6% vs 86.4% (n=492), pewność ≥0.15: 88.7% vs 88.7% (n=452)
- **first|gbm|same cechy** (punkt odniesienia — bliższa strona: 82.8%): pewność ≥0.00: 81.1% vs 82.8% (n=576), pewność ≥0.03: 82.1% vs 83.2% (n=558), pewność ≥0.05: 83.4% vs 84.0% (n=542), pewność ≥0.08: 84.8% vs 85.2% (n=527), pewność ≥0.10: 85.5% vs 85.3% (n=510), pewność ≥0.15: 87.3% vs 87.3% (n=480)
- **obecny silnik**: pewność ≥0.00: 51.1% (n=2137), pewność ≥0.03: 51.9% (n=1577), pewność ≥0.05: 52.9% (n=1234), pewność ≥0.08: 52.6% (n=811), pewność ≥0.10: 52.5% (n=583), pewność ≥0.15: 56.6% (n=221)
