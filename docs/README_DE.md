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
<h3 align="center">Ihr Wechselrichter. Ihr Netzwerk. Ihre Daten.</h3>
<p align="center"><strong>⚡ Lokal · 🔒 Nur lesend · ☁️ Keine Cloud · 🚫 Kein Proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Mit HACS installieren" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Mit%20HACS%20installieren-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Projektwebsite" src="https://img.shields.io/badge/%F0%9F%8C%90%20Projektwebsite-2ea44f?style=for-the-badge"></a>
</p>

Verfolgen Sie Ihre Solarproduktion in Home Assistant, direkt von Ihrem Mikrowechselrichter über Ihr eigenes Netzwerk. **TSUN Local 1.6.3**

## ✅ Kompatibilität

| Protokoll | ✅ In Home Assistant getestet | 🧪 Nur Hardware-Diagnose |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

02B0-Register bestätigt. Der Betrieb in Home Assistant muss für diese Modelle noch bestätigt werden. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (wahrscheinliches Modell).

> ⚠️ **Hinweis:** Eine neuere GEN4-/1097-Logger-Firmware kann den lokalen TCP-Port 8899 schließen. Aktualisieren Sie Ihren Logger mit Vorsicht. Tuya-Geräte werden nur für die Diagnose erkannt (keine Tuya-Unterstützung).

## 📊 Was Sie erhalten

☀️ AC- und PV-Eingangsleistung und -energie · 🚨 lesbare Alarmnamen · 📡 Kommunikationsstatus. Firmware- und Netzdiagnosen sind standardmäßig deaktiviert. [Entitätenreferenz](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installation

Fügen Sie TSUN Local über die Schaltfläche **Mit HACS installieren** oben hinzu, starten Sie Home Assistant neu und gehen Sie dann zu **Einstellungen → Geräte & Dienste**.

## 🔬 Ein anderes Modell testen

Deaktivieren Sie die Integration für den zu testenden Logger, führen Sie die schreibgeschützte Windows- oder Python-Diagnose aus und aktivieren Sie die Integration danach wieder. Mit Ihrer Zustimmung können Sie einen anonymisierten Bericht teilen. [Wechselrichter testen](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Unabhängiges Community-Projekt von Jean-Philippe TESTART und Mitwirkenden. [Projekt](https://jptstar.github.io/tsun-local/) · [Mitwirkende und Hardware-Tester](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
