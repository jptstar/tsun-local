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
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Install with HACS" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Install%20with%20HACS-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Project website" src="https://img.shields.io/badge/%F0%9F%8C%90%20Project%20website-2ea44f?style=for-the-badge"></a>
</p>

Watch your solar production in Home Assistant, straight from your microinverter over your own network. **TSUN Local 1.6.3**

## ✅ Compatibility

| Protocol | ✅ Tested in Home Assistant | 🧪 Hardware diagnostics only |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

02B0 registers confirmed. Home Assistant operation still needs confirmation for these models. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (probable model).

> ⚠️ **Heads-up:** a recent GEN4 / 1097 logger firmware can close local TCP port 8899. Update your logger with caution. Tuya devices are detected for diagnostics only (no Tuya support).

## 📊 What you get

☀️ AC and per-input PV power and energy · 🚨 readable alarm names · 📡 communication status. Firmware and grid diagnostics are disabled by default. [Entity reference](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Install

Add TSUN Local with the **Install with HACS** button above, restart Home Assistant, then go to **Settings → Devices & services**.

## 🔬 Test another model

Disable the integration for the logger under test, run the read-only Windows or Python diagnostic, then re-enable it. You can share an anonymized report with your consent. [Test your inverter](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Independent community project by Jean-Philippe TESTART and contributors. [Project](https://jptstar.github.io/tsun-local/) · [Contributors and hardware testers](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
