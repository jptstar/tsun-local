# TSUN Local

Volg je zonneproductie in Home Assistant. TSUN Local leest de meetwaarden van je micro-omvormer via je lokale netwerk.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Compatibiliteit

| Protocol | Getest in Home Assistant | Alleen hardwarediagnose |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

Het uitlezen van de 02B0-registers is bevestigd. De werking van deze modellen in Home Assistant moet nog worden bevestigd. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (vermoedelijk model).

## Metingen en alarmen

Bekijk vermogen en energie aan de AC-zijde en per PV-ingang, actieve alarmnamen en de verbindingsstatus. Diagnostiek voor firmware en netbeveiliging verschilt per protocol en staat standaard uit. [Entiteiten](https://jptstar.github.io/tsun-local/entities.html)

**[Installeren met HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Herstart Home Assistant en voeg TSUN Local toe via Instellingen → Apparaten & diensten.

## Een ander model testen

Schakel de integratie voor de te testen logger uit, voer de alleen-lezen diagnose uit op Windows of met Python en schakel de integratie weer in. Je kunt het geanonimiseerde rapport met jouw toestemming delen. [Omvormer testen](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Onafhankelijk gemeenschapsproject van Jean-Philippe TESTART en medewerkers. [Project](https://jptstar.github.io/tsun-local/) · [Bijdragers en hardwaretesters](https://jptstar.github.io/tsun-local/contributors.html)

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
