# TSUN Local

Monitoruj produkcję energii słonecznej w Home Assistant. TSUN Local odczytuje pomiary mikroinwertera przez sieć lokalną.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Zgodność

| Protokół | Przetestowane w Home Assistant | Tylko diagnostyka sprzętu |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

Potwierdzono odczyt rejestrów 02B0. Działanie tych modeli w Home Assistant wymaga jeszcze potwierdzenia. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (model prawdopodobny).

## Pomiary i alarmy

Sprawdź moc i energię po stronie AC i dla każdego wejścia PV, nazwy aktywnych alarmów oraz stan połączenia. Diagnostyka oprogramowania sprzętowego i zabezpieczeń sieci zależy od protokołu i jest domyślnie wyłączona. [Lista encji](https://jptstar.github.io/tsun-local/entities.html)

**[Zainstaluj przez HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Uruchom ponownie Home Assistant i dodaj TSUN Local w menu Ustawienia → Urządzenia i usługi.

## Sprawdź inny model

Wyłącz integrację dla badanego rejestratora, uruchom diagnostykę w trybie tylko do odczytu w Windows lub za pomocą Pythona, a następnie ponownie włącz integrację. Możesz wyrazić zgodę na przesłanie zanonimizowanego raportu. [Sprawdź mikroinwerter](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Niezależny projekt społecznościowy rozwijany przez Jean-Philippe’a TESTART i współtwórców. [Projekt](https://jptstar.github.io/tsun-local/) · [Współtwórcy i testerzy sprzętu](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/blob/main/README.md">English</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_FR.md">Français</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_DE.md">Deutsch</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_NL.md">Nederlands</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_IT.md">Italiano</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_ES.md">Español</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_PL.md">Polski</a> ·
  <a href="https://github.com/jptstar/tsun-local/blob/main/docs/README_ZH.md">简体中文</a>
</p>
