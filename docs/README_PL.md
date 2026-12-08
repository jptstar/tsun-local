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
<h3 align="center">Twój falownik. Twoja sieć. Twoje dane.</h3>
<p align="center"><strong>⚡ Lokalnie · 🔒 Tylko odczyt · ☁️ Bez chmury · 🚫 Bez proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Zainstaluj przez HACS" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Zainstaluj%20przez%20HACS-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Strona projektu" src="https://img.shields.io/badge/%F0%9F%8C%90%20Strona%20projektu-2ea44f?style=for-the-badge"></a>
</p>

Obserwuj produkcję energii słonecznej w Home Assistant, bezpośrednio z mikrofalownika przez własną sieć. **TSUN Local 1.6.3**

## ✅ Zgodność

| Protokół | ✅ Przetestowane w Home Assistant | 🧪 Tylko diagnostyka sprzętowa |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

Rejestry 02B0 potwierdzone. Działanie w Home Assistant nadal wymaga potwierdzenia dla tych modeli. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (prawdopodobny model).

> ⚠️ **Uwaga:** nowsze oprogramowanie sprzętowe loggera GEN4 / 1097 może zamykać lokalny port TCP 8899. Aktualizuj logger ostrożnie. Urządzenia Tuya są wykrywane wyłącznie do diagnostyki (bez obsługi Tuya).

## 📊 Co otrzymujesz

☀️ Moc i energia AC oraz na wejście PV · 🚨 czytelne nazwy alarmów · 📡 stan komunikacji. Diagnostyka oprogramowania sprzętowego i sieci jest domyślnie wyłączona. [Lista encji](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Instalacja

Dodaj TSUN Local przyciskiem **Zainstaluj przez HACS** powyżej, uruchom ponownie Home Assistant, a następnie przejdź do **Ustawienia → Urządzenia i usługi**.

## 🔬 Przetestuj inny model

Wyłącz integrację dla testowanego loggera, uruchom diagnostykę tylko do odczytu w systemie Windows lub w Pythonie, a następnie włącz integrację ponownie. Za Twoją zgodą możesz udostępnić zanonimizowany raport. [Przetestuj swój falownik](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Niezależny projekt społeczności autorstwa Jean-Philippe TESTART i współtwórców. [Projekt](https://jptstar.github.io/tsun-local/) · [Współtwórcy i testerzy sprzętu](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
