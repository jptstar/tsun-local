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
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Add TSUN Local to HACS" src="https://my.home-assistant.io/badges/hacs_repository.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="Sitio del proyecto" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/website-es.svg" height="40"></a>
</p>

Consulta tu producción solar en Home Assistant, directamente desde tu microinversor a través de tu propia red. **TSUN Local 1.6.3**

## ✅ Compatibilidad

| Protocolo | ✅ Validados en hardware real | 🧪 Solo diagnóstico de hardware |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2<br>TSOL-MS300<br>TSOL-MS800<br>TSOL-MS2000<br>TSOL-MX450<br>TSOL-MX500 | Sunology GO¹<br>TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4)<br>TSOL-MX3000D<br>TSOL-MX500 | — |

Registros 02B0 confirmados. El funcionamiento en Home Assistant aún debe confirmarse para estos modelos. ¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) (un informe enviado como «Sunology Go»: 02B0, 300 W, una entrada PV).

> ⚠️ **Aviso:** un firmware reciente del logger GEN4 / 1097 puede cerrar el puerto TCP local 8899. Actualiza tu logger con precaución. Los dispositivos Tuya se detectan solo para diagnóstico (sin soporte para Tuya).

## 📊 Qué obtienes

☀️ Potencia y energía AC y por entrada PV · 🚨 nombres de alarma legibles · 📡 estado de la comunicación. Los diagnósticos de firmware y de red están desactivados por defecto. [Referencia de entidades](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 Instalación

Añade TSUN Local con el botón **Instalar desde el Marketplace** de arriba, reinicia Home Assistant y ve a **Ajustes → Dispositivos y servicios**.

## 🔬 Prueba tu microinversor

**¿Tu modelo no aparece en la lista? Ayuda a la comunidad en 3 pasos. Solo lectura: no se modifica nada en tu inversor.**

| 1️⃣ Pausar | 2️⃣ Ejecutar | 3️⃣ Compartir |
|:---:|:---:|:---:|
| Desactiva la integración del logger que vas a probar | Ejecuta el diagnóstico en Windows o con Python | Vuelve a activar la integración y, si estás de acuerdo, envía el informe anonimizado |

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe"><img alt="Windows" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/windows.svg" height="40"></a>
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/tsun_dump.py"><img alt="Python" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/python.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/test-your-inverter.html"><img alt="Guía paso a paso" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/guide-es.svg" height="40"></a>
</p>

> 🔒 Informe anonimizado, enviado solo con tu consentimiento. Cada modelo confirmado ayuda a todos los usuarios de TSUN.

---

Proyecto comunitario independiente de Jean-Philippe TESTART y colaboradores. [Proyecto](https://jptstar.github.io/tsun-local/) · [Colaboradores y probadores de hardware](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
