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
<h3 align="center">Il tuo inverter. La tua rete. I tuoi dati.</h3>
<p align="center"><strong>⚡ Locale · 🔒 Sola lettura · ☁️ Nessun cloud · 🚫 Nessun proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Installa con HACS" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Installa%20con%20HACS-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Sito del progetto" src="https://img.shields.io/badge/%F0%9F%8C%90%20Sito%20del%20progetto-2ea44f?style=for-the-badge"></a>
</p>

Controlla la tua produzione solare in Home Assistant, direttamente dal microinverter attraverso la tua rete. **TSUN Local 1.6.3**

## ✅ Compatibilità

| Protocollo | ✅ Testati in Home Assistant | 🧪 Solo diagnostica hardware |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

Registri 02B0 confermati. Il funzionamento in Home Assistant deve ancora essere confermato per questi modelli. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (modello probabile).

> ⚠️ **Attenzione:** un firmware recente del logger GEN4 / 1097 può chiudere la porta TCP locale 8899. Aggiorna il logger con cautela. I dispositivi Tuya vengono rilevati solo per la diagnostica (nessun supporto Tuya).

## 📊 Cosa ottieni

☀️ Potenza ed energia AC e per ingresso PV · 🚨 nomi degli allarmi leggibili · 📡 stato della comunicazione. Le diagnostiche di firmware e rete sono disattivate per impostazione predefinita. [Riferimento entità](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installazione

Aggiungi TSUN Local con il pulsante **Installa con HACS** qui sopra, riavvia Home Assistant, poi vai in **Impostazioni → Dispositivi e servizi**.

## 🔬 Testare un altro modello

Disattiva l’integrazione per il logger in prova, esegui la diagnostica in sola lettura per Windows o Python, poi riattivala. Con il tuo consenso puoi condividere un rapporto anonimizzato. [Testa il tuo inverter](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Progetto comunitario indipendente di Jean-Philippe TESTART e dei collaboratori. [Progetto](https://jptstar.github.io/tsun-local/) · [Collaboratori e tester hardware](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
