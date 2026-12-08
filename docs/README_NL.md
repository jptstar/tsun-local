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

<p align="center">
  <img src="https://raw.githubusercontent.com/jptstar/tsun-local/main/custom_components/tsun_local/brand/icon%402x.png" width="140" alt="TSUN Local">
</p>

<h1 align="center">TSUN Local</h1>
<h3 align="center">Uw omvormer. Uw netwerk. Uw gegevens.</h3>
<p align="center"><strong>⚡ Lokaal · 🔒 Alleen-lezen · ☁️ Geen cloud · 🚫 Geen proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Installeren met HACS" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Installeren%20met%20HACS-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Projectwebsite" src="https://img.shields.io/badge/%F0%9F%8C%90%20Projectwebsite-2ea44f?style=for-the-badge"></a>
</p>

Volg uw zonne-opbrengst in Home Assistant, rechtstreeks vanaf uw micro-omvormer via uw eigen netwerk. **TSUN Local 1.6.3**

## ✅ Compatibiliteit

| Protocol | ✅ Getest in Home Assistant | 🧪 Alleen hardwarediagnose |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

02B0-registers bevestigd. Werking in Home Assistant moet voor deze modellen nog worden bevestigd. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (waarschijnlijk model).

> ⚠️ **Let op:** recente GEN4-/1097-loggerfirmware kan de lokale TCP-poort 8899 sluiten. Werk uw logger voorzichtig bij. Tuya-apparaten worden alleen voor diagnose herkend (geen Tuya-ondersteuning).

## 📊 Wat u krijgt

☀️ AC- en PV-ingangsvermogen en -energie · 🚨 leesbare alarmnamen · 📡 communicatiestatus. Firmware- en netdiagnose staan standaard uit. [Entiteitenoverzicht](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installeren

Voeg TSUN Local toe met de knop **Installeren met HACS** hierboven, herstart Home Assistant en ga dan naar **Instellingen → Apparaten & services**.

## 🔬 Een ander model testen

Schakel de integratie uit voor de te testen logger, voer de alleen-lezen Windows- of Python-diagnose uit en schakel de integratie daarna weer in. Met uw toestemming kunt u een geanonimiseerd rapport delen. [Test uw omvormer](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Onafhankelijk communityproject van Jean-Philippe TESTART en bijdragers. [Project](https://jptstar.github.io/tsun-local/) · [Bijdragers en hardwaretesters](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
