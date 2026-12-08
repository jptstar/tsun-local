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
<h3 align="center">Your inverter. Your network. Your data.</h3>
<p align="center"><strong>⚡ Local · 🔒 Read-only · ☁️ No cloud · 🚫 No proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Add TSUN Local to HACS" src="https://my.home-assistant.io/badges/hacs_repository.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Project website" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/website-en.svg" height="40"></a>
</p>

Watch your solar production in Home Assistant, straight from your microinverter over your own network. **TSUN Local 1.6.3**

## ✅ Compatibility

| Protocol | ✅ Validated on real hardware | 🧪 Hardware diagnostics only |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2<br>TSOL-MS300<br>TSOL-MS800<br>TSOL-MS2000<br>TSOL-MX450<br>TSOL-MX500 | Sunology GO¹<br>TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4)<br>TSOL-MX3000D<br>TSOL-MX500 | — |

02B0 registers confirmed. Home Assistant operation still needs confirmation for these models. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (one report submitted as “Sunology Go”: 02B0, 300 W, one PV input).

> ⚠️ **Heads-up:** a recent GEN4 / 1097 logger firmware can close local TCP port 8899. Update your logger with caution. Tuya devices are detected for diagnostics only (no Tuya support).

## 📊 What you get

☀️ AC and per-input PV power and energy · 🚨 readable alarm names · 📡 communication status. Firmware and grid diagnostics are disabled by default. [Entity reference](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Install

Add TSUN Local with the **Install through the Marketplace** button above, restart Home Assistant, then go to **Settings → Devices & services**.

## 🔬 Test your microinverter

**Your model isn’t listed? Help the community in 3 steps. Read-only: nothing is changed on your inverter.**

| 1️⃣ Pause | 2️⃣ Run | 3️⃣ Share |
|:---:|:---:|:---:|
| Disable the integration for the logger under test | Run the diagnostic on Windows or with Python | Re-enable the integration and, if you agree, send the anonymized report |

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe"><img alt="Windows" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/windows.svg" height="40"></a>
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/tsun_dump.py"><img alt="Python" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/python.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/test-your-inverter.html"><img alt="Step-by-step guide" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/guide-en.svg" height="40"></a>
</p>

> 🔒 The report is anonymized and sent only with your consent. Every confirmed model helps all TSUN users.

---

Independent community project by Jean-Philippe TESTART and contributors. [Project](https://jptstar.github.io/tsun-local/) · [Contributors and hardware testers](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
