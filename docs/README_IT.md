# TSUN Local

Monitora la produzione solare in Home Assistant. TSUN Local legge i dati del microinverter attraverso la rete locale.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Compatibilità

| Protocollo | Testati in Home Assistant | Solo diagnostica hardware |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

La lettura dei registri 02B0 è confermata. Il funzionamento di questi modelli in Home Assistant è ancora da verificare. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (modello probabile).

## Misure e allarmi

Consulta potenza ed energia sul lato CA e per ingresso FV, i nomi degli allarmi attivi e lo stato della connessione. La diagnostica del firmware e delle protezioni di rete dipende dal protocollo ed è disabilitata per impostazione predefinita. [Elenco delle entità](https://jptstar.github.io/tsun-local/entities.html)

**[Installa con HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Riavvia Home Assistant e aggiungi TSUN Local in Impostazioni → Dispositivi e servizi.

## Verifica un altro modello

Disabilita l’integrazione per il logger da verificare, esegui la diagnostica in sola lettura su Windows o con Python e riabilita l’integrazione. Puoi inviare il rapporto anonimizzato con il tuo consenso. [Verifica il mio inverter](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Progetto indipendente della comunità di Jean-Philippe TESTART e dei collaboratori. [Progetto](https://jptstar.github.io/tsun-local/) · [Collaboratori e collaudatori](https://jptstar.github.io/tsun-local/contributors.html)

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
