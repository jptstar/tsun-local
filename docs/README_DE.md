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
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Add TSUN Local to HACS" src="https://my.home-assistant.io/badges/hacs_repository.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Projektwebsite" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/website-de.svg" height="40"></a>
</p>

Verfolgen Sie Ihre Solarproduktion in Home Assistant, direkt von Ihrem Mikrowechselrichter über Ihr eigenes Netzwerk. **TSUN Local 1.6.3**

## ✅ Kompatibilität

| Protokoll | ✅ Auf echter Hardware validiert | 🧪 Nur Hardware-Diagnose |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2<br>TSOL-MS300<br>TSOL-MS800<br>TSOL-MS2000<br>TSOL-MX450<br>TSOL-MX500 | Sunology GO¹<br>TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4)<br>TSOL-MX3000D<br>TSOL-MX500 | — |

02B0-Register bestätigt. Der Betrieb in Home Assistant muss für diese Modelle noch bestätigt werden. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (ein als „Sunology Go“ eingereichter Bericht: 02B0, 300 W, ein PV-Eingang).

> ⚠️ **Hinweis:** Eine neuere GEN4-/1097-Logger-Firmware kann den lokalen TCP-Port 8899 schließen. Aktualisieren Sie Ihren Logger mit Vorsicht. Tuya-Geräte werden nur für die Diagnose erkannt (keine Tuya-Unterstützung).

## 📊 Was Sie erhalten

☀️ AC- und PV-Eingangsleistung und -energie · 🚨 lesbare Alarmnamen · 📡 Kommunikationsstatus. Firmware- und Netzdiagnosen sind standardmäßig deaktiviert. [Entitätenreferenz](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installation

Fügen Sie TSUN Local über die Schaltfläche **Über den Marketplace installieren** oben hinzu, starten Sie Home Assistant neu und gehen Sie dann zu **Einstellungen → Geräte & Dienste**.

## 🔬 Testen Sie Ihren Mikrowechselrichter

**Ihr Modell fehlt in der Liste? Helfen Sie der Community in 3 Schritten. Nur lesend: Am Wechselrichter wird nichts geändert.**

| 1️⃣ Pausieren | 2️⃣ Starten | 3️⃣ Teilen |
|:---:|:---:|:---:|
| Deaktivieren Sie die Integration für den zu testenden Logger | Starten Sie die Diagnose unter Windows oder mit Python | Aktivieren Sie die Integration wieder und senden Sie den anonymisierten Bericht, wenn Sie zustimmen |

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe"><img alt="Windows" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/windows.svg" height="40"></a>
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/tsun_dump.py"><img alt="Python" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/python.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/test-your-inverter.html"><img alt="Schritt-für-Schritt-Anleitung" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/guide-de.svg" height="40"></a>
</p>

> 🔒 Der Bericht ist anonymisiert und wird nur mit Ihrer Zustimmung gesendet. Jedes bestätigte Modell hilft allen TSUN-Nutzern.

---

Unabhängiges Community-Projekt von Jean-Philippe TESTART und Mitwirkenden. [Projekt](https://jptstar.github.io/tsun-local/) · [Mitwirkende und Hardware-Tester](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
