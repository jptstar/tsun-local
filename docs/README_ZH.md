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
<h3 align="center">您的逆变器。您的网络。您的数据。</h3>
<p align="center"><strong>⚡ 本地 · 🔒 只读 · ☁️ 无云 · 🚫 无代理</strong></p>

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases"><img alt="Release" src="https://img.shields.io/github/v/release/jptstar/tsun-local?color=2ea44f"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS" src="https://img.shields.io/badge/HACS-Custom-41BDF5"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2026.3.0%2B-18bcf2?logo=homeassistant&logoColor=white">
  <a href="https://github.com/jptstar/tsun-local"><img alt="Stars" src="https://img.shields.io/github/stars/jptstar/tsun-local?style=flat&logo=github&label=Stars&color=f5b301"></a>
  <a href="LICENSE"><img alt="GPL-3.0-or-later" src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jptstar&repository=tsun-local&category=integration"><img alt="Add TSUN Local to HACS" src="https://my.home-assistant.io/badges/hacs_repository.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/"><img alt="项目网站" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/website-zh.svg" height="40"></a>
</p>

在 Home Assistant 中查看您的太阳能发电情况，数据直接通过您自己的网络从微型逆变器获取。 **TSUN Local 1.6.3**

## ✅ 兼容性

| 协议 | ✅ 已在真实硬件上验证 | 🧪 仅硬件诊断 |
|---|---|---|
| 1511 · TITAN | TSOL-MP3000 | — |
| 02B0 · GEN3 / GEN3 Plus | Sunology PLAY2<br>TSOL-MS300<br>TSOL-MS800<br>TSOL-MS2000<br>TSOL-MX450<br>TSOL-MX500 | Sunology GO¹<br>TSOL-MS800 Balcony |
| 1097 · GEN4 | Sunology PLAY2 (GEN4)<br>TSOL-MX3000D<br>TSOL-MX500 | — |

已确认 02B0 寄存器。这些型号在 Home Assistant 中的运行仍有待确认。¹ [Sunology GO](https://jptstar.github.io/tsun-local/sunology-go-home-assistant.html) （一份以“Sunology Go”名义提交的报告：02B0、300 W、1 路光伏输入）。

> ⚠️ **提示**：较新的 GEN4 / 1097 采集器固件可能会关闭本地 TCP 端口 8899。请谨慎更新采集器。Tuya 设备仅用于诊断检测（不支持 Tuya）。

## 📊 您将获得

☀️ 交流侧及各 PV 输入的功率与电量 · 🚨 可读的告警名称 · 📡 通信状态。固件和电网诊断默认禁用。[实体参考](https://jptstar.github.io/tsun-local/entities.html)

## 🚀 安装

使用上方的 **通过 Marketplace 安装** 按钮添加 TSUN Local，重启 Home Assistant，然后进入 **设置 → 设备与服务**。

## 🔬 测试您的微型逆变器

**列表里没有您的型号？只需 3 步帮助社区。全程只读：不会更改您的逆变器。**

| 1️⃣ 暂停 | 2️⃣ 运行 | 3️⃣ 分享 |
|:---:|:---:|:---:|
| 为要测试的采集器停用集成 | 在 Windows 上或用 Python 运行诊断 | 重新启用集成，并在您同意时发送匿名报告 |

<p align="center">
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe"><img alt="Windows" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/windows.svg" height="40"></a>
  <a href="https://github.com/jptstar/tsun-local/releases/download/diagnostic-latest/tsun_dump.py"><img alt="Python" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/python.svg" height="40"></a>
  <a href="https://jptstar.github.io/tsun-local/test-your-inverter.html"><img alt="分步指南" src="https://raw.githubusercontent.com/jptstar/tsun-local/main/docs/badges/guide-zh.svg" height="40"></a>
</p>

> 🔒 报告已匿名，仅在您同意后发送。每个确认的型号都会帮助所有 TSUN 用户。

---

由 Jean-Philippe TESTART 及贡献者发起的独立社区项目。[项目](https://jptstar.github.io/tsun-local/) · [贡献者与硬件测试者](https://jptstar.github.io/tsun-local/contributors.html)

© 2026 Jean-Philippe TESTART · [GPL-3.0-or-later](https://github.com/jptstar/tsun-local/blob/main/LICENSE)
