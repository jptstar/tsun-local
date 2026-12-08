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
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Add TSUN Local to HACS" src="https://my.home-assistant.io/badges/hacs_repository.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Sito del progetto" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/website-it.svg" height="40"></a>
</p>

Controlla la tua produzione solare in Home Assistant, direttamente dal microinverter attraverso la tua rete. **TSUN Local 1.6.3**

## ✅ Compatibilità

| Protocollo | ✅ Validati su hardware reale | 🧪 Solo diagnostica hardware |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2<br>TSOL-MS300<br>TSOL-MS800<br>TSOL-MS2000<br>TSOL-MX450<br>TSOL-MX500 | Sunology GO¹<br>TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4)<br>TSOL-MX3000D<br>TSOL-MX500 | — |

Registri 02B0 confermati. Il funzionamento in Home Assistant deve ancora essere confermato per questi modelli. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (un rapporto inviato come «Sunology Go»: 02B0, 300 W, un ingresso PV).

> ⚠️ **Attenzione:** un firmware recente del logger GEN4 / 1097 può chiudere la porta TCP locale 8899. Aggiorna il logger con cautela. I dispositivi Tuya vengono rilevati solo per la diagnostica (nessun supporto Tuya).

## 📊 Cosa ottieni

☀️ Potenza ed energia AC e per ingresso PV · 🚨 nomi degli allarmi leggibili · 📡 stato della comunicazione. Le diagnostiche di firmware e rete sono disattivate per impostazione predefinita. [Riferimento entità](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Installazione

Aggiungi TSUN Local con il pulsante **Installa tramite il Marketplace** qui sopra, riavvia Home Assistant, poi vai in **Impostazioni → Dispositivi e servizi**.

## 🔬 Testa il tuo microinverter

**Il tuo modello non è nell’elenco? Aiuta la community in 3 passaggi. Sola lettura: nulla viene modificato sull’inverter.**

| 1️⃣ Pausa | 2️⃣ Esegui | 3️⃣ Condividi |
|:---:|:---:|:---:|
| Disattiva l’integrazione per il logger da testare | Esegui la diagnostica su Windows o con Python | Riattiva l’integrazione e, se acconsenti, invia il rapporto anonimizzato |

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe"><img alt="Windows" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/windows.svg" height="40"></a>
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/tsun_dump.py"><img alt="Python" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/python.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/test-your-inverter.html"><img alt="Guida passo passo" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/guide-it.svg" height="40"></a>
</p>

> 🔒 Rapporto anonimizzato, inviato solo con il tuo consenso. Ogni modello confermato aiuta tutti gli utenti TSUN.

---

Progetto comunitario indipendente di Jean-Philippe TESTART e dei collaboratori. [Progetto](https://jptstar.github.io/tsun-local/) · [Collaboratori e tester hardware](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
