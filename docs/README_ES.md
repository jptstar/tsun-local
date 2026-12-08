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
<h3 align="center">Tu inversor. Tu red. Tus datos.</h3>
<p align="center"><strong>⚡ Local · 🔒 Solo lectura · ☁️ Sin nube · 🚫 Sin proxy</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Instalar con HACS" src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F%20Instalar%20con%20HACS-41BDF5?style=for-the-badge"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Sitio del proyecto" src="https://img.shields.io/badge/%F0%9F%8C%90%20Sitio%20del%20proyecto-2ea44f?style=for-the-badge"></a>
</p>

Consulta tu producción solar en Home Assistant, directamente desde tu microinversor a través de tu propia red. **TSUN Local 1.6.3**

## ✅ Compatibilidad

| Protocolo | ✅ Probados en Home Assistant | 🧪 Solo diagnóstico de hardware |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2, TSOL-MS800, TSOL-MS2000, TSOL-MX450, TSOL-MX500 | TSOL-MS300, Sunology GO¹, TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500 | — |

Registros 02B0 confirmados. El funcionamiento en Home Assistant aún debe confirmarse para estos modelos. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (modelo probable).

> ⚠️ **Aviso:** un firmware reciente del logger GEN4 / 1097 puede cerrar el puerto TCP local 8899. Actualiza tu logger con precaución. Los dispositivos Tuya se detectan solo para diagnóstico (sin soporte para Tuya).

## 📊 Qué obtienes

☀️ Potencia y energía AC y por entrada PV · 🚨 nombres de alarma legibles · 📡 estado de la comunicación. Los diagnósticos de firmware y de red están desactivados por defecto. [Referencia de entidades](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Instalación

Añade TSUN Local con el botón **Instalar con HACS** de arriba, reinicia Home Assistant y ve a **Ajustes → Dispositivos y servicios**.

## 🔬 Probar otro modelo

Desactiva la integración del logger que vas a probar, ejecuta el diagnóstico de solo lectura para Windows o Python y vuelve a activarla. Con tu consentimiento puedes compartir un informe anonimizado. [Prueba tu inversor](https://jptstar.github.io/tsun-local/test-your-inverter.html)

---

Proyecto comunitario independiente de Jean-Philippe TESTART y colaboradores. [Proyecto](https://jptstar.github.io/tsun-local/) · [Colaboradores y probadores de hardware](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
