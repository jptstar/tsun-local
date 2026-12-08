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
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Add TSUN Local to HACS" src="https://my.home-assistant.io/badges/hacs_repository.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Projectwebsite" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/website-nl.svg" height="40"></a>
</p>

Volg uw zonne-opbrengst in Home Assistant, rechtstreeks vanaf uw micro-omvormer via uw eigen netwerk. **TSUN Local 1.6.3**

## ✅ Compatibiliteit

| Protocol | ✅ Gevalideerd op echte hardware | 🧪 Alleen hardwarediagnose |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2<br>TSOL-MS300<br>TSOL-MS800<br>TSOL-MS2000<br>TSOL-MX450<br>TSOL-MX500 | Sunology GO¹<br>TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4)<br>TSOL-MX3000D<br>TSOL-MX500 | — |

02B0-registers bevestigd. Werking in Home Assistant moet voor deze modellen nog worden bevestigd. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (één rapport ingediend als „Sunology Go”: 02B0, 300 W, één PV-ingang).

> ⚠️ **Let op:** recente GEN4-/1097-loggerfirmware kan de lokale TCP-poort 8899 sluiten. Werk uw logger voorzichtig bij. Tuya-apparaten worden alleen voor diagnose herkend (geen Tuya-ondersteuning).

## 📊 Wat u krijgt

☀️ AC- en PV-ingangsvermogen en -energie · 🚨 leesbare alarmnamen · 📡 communicatiestatus. Firmware- en netdiagnose staan standaard uit. [Entiteitenoverzicht](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installeren

Voeg TSUN Local toe met de knop **Installeren via de Marketplace** hierboven, herstart Home Assistant en ga dan naar **Instellingen → Apparaten & services**.

## 🔬 Test uw micro-omvormer

**Staat uw model er niet bij? Help de community in 3 stappen. Alleen-lezen: er wordt niets aan uw omvormer gewijzigd.**

| 1️⃣ Pauzeren | 2️⃣ Uitvoeren | 3️⃣ Delen |
|:---:|:---:|:---:|
| Schakel de integratie uit voor de te testen logger | Voer de diagnose uit onder Windows of met Python | Schakel de integratie weer in en stuur, als u akkoord gaat, het geanonimiseerde rapport |

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe"><img alt="Windows" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/windows.svg" height="40"></a>
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/tsun_dump.py"><img alt="Python" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/python.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/test-your-inverter.html"><img alt="Stap-voor-stap handleiding" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/guide-nl.svg" height="40"></a>
</p>

> 🔒 Rapport geanonimiseerd en alleen verzonden met uw toestemming. Elk bevestigd model helpt alle TSUN-gebruikers.

---

Onafhankelijk communityproject van Jean-Philippe TESTART en bijdragers. [Project](https://jptstar.github.io/tsun-local/) · [Bijdragers en hardwaretesters](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
