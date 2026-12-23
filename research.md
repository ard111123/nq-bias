# Badanie edge NQ — 2026-12-23T06:36 UTC

2290 sesji, 2024-08-05 → 2026-12-23. Test poza próbką od 2026-04-06.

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

- **up|logit|same cechy**: pewność ≥0.00: 53.2% (n=1388), pewność ≥0.03: 53.8% (n=1105), pewność ≥0.05: 54.5% (n=931), pewność ≥0.08: 55.1% (n=721), pewność ≥0.10: 54.5% (n=572), pewność ≥0.15: 55.0% (n=300)
- **up|logit|z silnikiem**: pewność ≥0.00: 52.5% (n=1388), pewność ≥0.03: 53.8% (n=1103), pewność ≥0.05: 53.0% (n=934), pewność ≥0.08: 54.8% (n=716), pewność ≥0.10: 53.4% (n=564), pewność ≥0.15: 53.0% (n=315)
- **up|gbm|same cechy**: pewność ≥0.00: 49.7% (n=1388), pewność ≥0.03: 49.9% (n=1055), pewność ≥0.05: 50.1% (n=850), pewność ≥0.08: 50.9% (n=576), pewność ≥0.10: 52.3% (n=411), pewność ≥0.15: 52.8% (n=178)
- **up|gbm|z silnikiem**: pewność ≥0.00: 50.0% (n=1388), pewność ≥0.03: 51.1% (n=1064), pewność ≥0.05: 51.7% (n=861), pewność ≥0.08: 50.6% (n=581), pewność ≥0.10: 51.6% (n=434), pewność ≥0.15: 48.5% (n=169)
- **first|logit|same cechy** (punkt odniesienia — bliższa strona: 82.4%): pewność ≥0.00: 81.2% vs 82.4% (n=580), pewność ≥0.03: 83.0% vs 83.5% (n=552), pewność ≥0.05: 83.9% vs 84.8% (n=533), pewność ≥0.08: 85.2% vs 85.8% (n=513), pewność ≥0.10: 86.3% vs 86.9% (n=496), pewność ≥0.15: 88.7% vs 89.2% (n=453)
- **first|gbm|same cechy** (punkt odniesienia — bliższa strona: 82.4%): pewność ≥0.00: 81.2% vs 82.4% (n=580), pewność ≥0.03: 82.8% vs 83.7% (n=563), pewność ≥0.05: 83.0% vs 84.1% (n=552), pewność ≥0.08: 84.0% vs 84.4% (n=532), pewność ≥0.10: 85.4% vs 85.6% (n=513), pewność ≥0.15: 86.6% vs 86.6% (n=485)
- **obecny silnik**: pewność ≥0.00: 51.0% (n=2138), pewność ≥0.03: 51.8% (n=1578), pewność ≥0.05: 52.8% (n=1234), pewność ≥0.08: 52.5% (n=811), pewność ≥0.10: 52.3% (n=583), pewność ≥0.15: 56.4% (n=220)
