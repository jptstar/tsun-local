# TSUN Local

Consulta tu producción solar en Home Assistant. TSUN Local lee las mediciones del microinversor a través de tu red local.

**Home Assistant 2026.3.0+** · TSUN Local <strong>1.6.2</strong>

## Compatibilidad

| Protocolo | Probados en Home Assistant | Solo diagnóstico de hardware |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D | — |

Se ha confirmado la lectura de registros 02B0. Falta confirmar el funcionamiento de estos modelos en Home Assistant. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (modelo probable).

## Mediciones y alarmas

Consulta la potencia y la energía en CA y por entrada FV, los nombres de las alarmas activas y el estado de la conexión. Los diagnósticos de firmware y protección de red dependen del protocolo y están desactivados por defecto. [Lista de entidades](https://jptstar.github.io/tsun-local/entities.html)

**[Instalar con HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration)** · Reinicia Home Assistant y añade TSUN Local en Ajustes → Dispositivos y servicios.

## Probar otro modelo

Desactiva la integración para el registrador que vas a probar, ejecuta el diagnóstico de solo lectura en Windows o con Python y vuelve a activarla. Puedes enviar el informe anonimizado con tu consentimiento. [Probar mi inversor](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Proyecto comunitario independiente de Jean-Philippe TESTART y colaboradores. [Proyecto](https://jptstar.github.io/tsun-local/) · [Colaboradores y pruebas de hardware](https://jptstar.github.io/tsun-local/contributors.html)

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
